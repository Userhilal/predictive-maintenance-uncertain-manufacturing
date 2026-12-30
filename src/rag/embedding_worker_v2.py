"""Version2 weight-only INT8 non-generative encoders, isolated from the frozen prediction runtime.

Line-delimited JSON on stdin/stdout; no documents or questions are logged.
Run only in the already installed vision_env. No network, pickle or remote code.
"""
import argparse
import json
import os
import sys

for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY"):
    os.environ[key] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--rerank-dir")
    args = parser.parse_args()
    import torch
    import gc
    import transformers
    import psutil
    from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer
    if "onednn" not in torch.backends.quantized.supported_engines:
        raise RuntimeError("The pinned INT8 backend onednn is not available.")
    torch.backends.quantized.engine = "onednn"
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    from torch.ao.quantization import quantize_dynamic, default_dynamic_qconfig, float_qparams_weight_only_qconfig
    encoders = {}

    def load(kind):
        if kind not in encoders:
            path = args.model_dir if kind == "embedding" else args.rerank_dir
            if not path:
                raise ValueError("Reranker is not configured.")
            tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True, trust_remote_code=False)
            cls = AutoModel if kind == "embedding" else AutoModelForSequenceClassification
            model = cls.from_pretrained(path, local_files_only=True, trust_remote_code=False, use_safetensors=True)
            model.eval()
            # Detach small residual FP32 parameters from the large safetensors mmap.
            # Otherwise LayerNorm views can retain the entire original weight file.
            for module in model.modules():
                for name, parameter in list(module._parameters.items()):
                    if parameter is not None:
                        module._parameters[name] = torch.nn.Parameter(parameter.detach().clone(), requires_grad=False)
            model = quantize_dynamic(model, {torch.nn.Linear: default_dynamic_qconfig,
                                             torch.nn.Embedding: float_qparams_weight_only_qconfig}, inplace=True)
            gc.collect()
            encoders[kind] = tokenizer, model
        return encoders[kind]

    def encode(texts, kind):
        tokenizer, model = load("embedding")
        prefix = tokenizer.encode("query: " if kind == "query" else "passage: ", add_special_tokens=False)
        capacity = 512 - tokenizer.num_special_tokens_to_add() - len(prefix)
        windows, owners = [], []
        for owner, text in enumerate(texts):
            tokens = tokenizer.encode(text, add_special_tokens=False)
            for offset in range(0, max(1, len(tokens)), capacity - 64):
                ids = tokenizer.build_inputs_with_special_tokens(prefix + tokens[offset:offset + capacity])
                windows.append({"input_ids": ids, "attention_mask": [1] * len(ids)})
                owners.append(owner)
                if offset + capacity >= len(tokens):
                    break
        vectors = []
        with torch.inference_mode():
            for start in range(0, len(windows), 16):
                batch = tokenizer.pad(windows[start:start + 16], padding=True, return_tensors="pt")
                output = model(**batch).last_hidden_state
                masked = output.masked_fill(~batch["attention_mask"][..., None].bool(), 0)
                pooled = masked.sum(1) / batch["attention_mask"].sum(1)[..., None]
                vectors.extend(torch.nn.functional.normalize(pooled, p=2, dim=1).tolist())
        return {"vectors": vectors, "owners": owners}

    def rerank(question, passages):
        tokenizer, model = load("rerank")
        values = []
        with torch.inference_mode():
            for start in range(0, len(passages), 8):
                batch = tokenizer([question] * len(passages[start:start + 8]), passages[start:start + 8],
                                  padding=True, truncation="only_second", max_length=512, return_tensors="pt")
                values.extend(model(**batch).logits.view(-1).tolist())
        return {"scores": values}

    def reply(value):
        memory = psutil.Process().memory_info()
        value["worker_rss_bytes"] = memory.rss
        value["worker_peak_rss_bytes"] = getattr(memory, "peak_wset", memory.rss)
        print(json.dumps(value, allow_nan=False), flush=True)

    reply({"ready": True, "torch": torch.__version__, "transformers": transformers.__version__,
           "threads": 2, "offline": True, "generative": False,
           "quantization": "weight-only-int8-linear-embedding", "quantized_backend": torch.backends.quantized.engine})
    for line in sys.stdin:
        try:
            if len(line) > 4_000_000:
                raise ValueError("Request exceeds the encoder limit.")
            request = json.loads(line)
            if request.get("op") == "encode":
                texts = request["texts"]
                if not isinstance(texts, list) or not 1 <= len(texts) <= 1000 or any(not isinstance(t, str) or len(t) > 20000 for t in texts):
                    raise ValueError("Invalid encoder input.")
                if request.get("kind") not in ("query", "passage"):
                    raise ValueError("Invalid E5 prefix.")
                reply(encode(texts, request["kind"]))
            elif request.get("op") == "rerank":
                if not isinstance(request.get("question"), str) or len(request["question"]) > 600 or not 1 <= len(request["passages"]) <= 50:
                    raise ValueError("Invalid reranking input.")
                reply(rerank(request["question"], request["passages"]))
            else:
                raise ValueError("Unknown encoder operation.")
        except Exception as exc:
            # Never include input text, local paths or provider credentials in replies.
            reply({"error": type(exc).__name__})


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    main()
