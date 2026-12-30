"""Second bilingual experiment: new development, sealed final, no training.

Development shares deterministic RPC artifacts (not a latency benchmark).
Final runs each frozen engine in a separate process, without the RPC cache.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys
import time

from scripts.compare_multilingual_rag import evaluate
from src.rag.ingest import load_chunks, sha256_file
from src.rag.manufacturing import DEFAULT_INDEX, ManufacturingDocuments, flat
from src.rag.multilingual import DenseIndex, EncoderClient, MultilingualDocuments
from src.rag.round2 import Round2Documents

ROOT = Path(__file__).resolve().parents[1]


def verify_round2(config_path, questions_path, seal_path):
    seal = json.loads(seal_path.read_text(encoding="utf-8"))
    if sha256_file(questions_path) != seal["sealed_artifact"]["sha256"]:
        raise ValueError("Round2 final judgments have changed.")
    for path in (config_path, seal_path):
        relative = path.resolve().relative_to(ROOT).as_posix()
        committed = subprocess.check_output(["git", "show", "HEAD:" + relative], cwd=ROOT)
        if committed != path.read_bytes():
            raise ValueError("Commit the exact frozen configuration and seal first.")
    paths = ["src/rag", "scripts/compare_rag_round2.py"]
    if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", *paths], cwd=ROOT).returncode:
        raise ValueError("Retrieval/evaluator source changes must be committed before final.")
    if subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "--", *paths], cwd=ROOT).strip():
        raise ValueError("Untracked retrieval source prevents final evaluation.")


class MemoRPC:
    """Development-only replay. No timing from this class is serving latency."""
    def __init__(self, client):
        self.client, self.cache, self.hits, self.misses = client, {}, 0, 0
    def __getattr__(self, name):
        return getattr(self.client, name)
    def request(self, value):
        key = hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        if key not in self.cache:
            self.cache[key] = self.client.request(value)
            self.misses += 1
        else:
            self.hits += 1
        return self.cache[key]


class Recorded:
    def __init__(self, engine):
        self.engine, self.responses = engine, {}
    def __getattr__(self, name):
        return getattr(self.engine, name)
    def query(self, question):
        self.engine.last_trace = {}
        answer = self.engine.query(question)
        self.responses[question] = answer, getattr(self.engine, "last_trace", {})
        return answer


def ndcg(pages, expected, grades, k):
    """Distinct pages within K passage slots; ideal uses declared page grades."""
    distinct = list(dict.fromkeys(pages[:k]))
    dcg = sum((2 ** grades.get(page, 0) - 1) / math.log2(i + 2) for i, page in enumerate(distinct))
    ideal = sum((2 ** grade - 1) / math.log2(i + 2) for i, grade in enumerate(sorted((grades[p] for p in expected), reverse=True)[:k]))
    return dcg / ideal if ideal else None


def measure(engine, questions, chunks, client, replay=False):
    recorded = Recorded(engine)
    output = evaluate(recorded, questions, chunks, client, repeats=1)
    lookup = {r["chunk_id"]: r for r in chunks}
    paths = {r["title"]: r["path"] for r in engine.sources}
    full = questions["answerable"] + questions["unsupported"]
    for row, question in zip(output["questions"], full):
        answer, trace = recorded.responses[question["question"]]
        row["trace"] = trace
        judged = question.get("chunk_relevance", {})
        expected = {(doc, p) for doc, pages in question.get("pages", {}).items() for p in pages}
        grades = {p: 1 for p in expected}
        for key, grade in judged.items():
            source = lookup[key]
            p = paths[source["title"]], source["page"]
            grades[p] = max(grades.get(p, 0), grade)
        pages = [(e["document"], e["page"]) for e in row["evidence"]]
        for k in (1, 3, 5):
            row[f"ndcg_at_{k}"] = ndcg(pages, expected, grades, k) if expected else None
        for evidence, actual in zip(row["evidence"], answer["evidence"]):
            evidence["snippet"] = actual["snippet"]
            evidence["preannotated_chunk_grade"] = judged.get(evidence["chunk_id"])
            quotes = [flat(q["quote"]) for q in question.get("support_quotes", []) if q["chunk_id"] == evidence["chunk_id"]]
            excerpt = flat(actual["snippet"].strip("…"))
            evidence["contains_preannotated_support_quote"] = any(q in excerpt for q in quotes)
    known = [r for r in output["questions"] if r["answerable"]]
    negative = [r for r in output["questions"] if not r["answerable"]]
    for k in (1, 3, 5):
        output["metrics"][f"ndcg_at_{k}"] = statistics.mean(r[f"ndcg_at_{k}"] for r in known)
    accepted_negatives = sum(not r["correct_refusal"] for r in negative)
    output["refusals"].update(false_acceptances=accepted_negatives,
                              false_acceptance_rate=accepted_negatives / len(negative) if negative else None,
                              false_refusal_rate=output["refusals"]["false_refusals"] / len(known))
    ev = [e for r in output["questions"] for e in r["evidence"]]
    output["citations"].update(preannotated_support_quotes_visible=sum(e["contains_preannotated_support_quote"] for e in ev),
                               unjudged_chunks=sum(e["preannotated_chunk_grade"] is None for e in ev),
                               relevance_annotation="AI_INTERNAL_INCOMPLETE_NOT_EXPERT",
                               semantic_support="Requires blinded snippet assessment; quote overlap is not semantic proof.")
    output["performance"]["serving_latency_valid"] = not replay
    if replay:
        output["performance"]["note"] = "DEVELOPMENT RPC REPLAY: wall times are not serving latency; final uses isolated fresh processes."
    return output


def load_engine(name, specification, shared, baseline, dense):
    if specification["kind"] == "lexical":
        return baseline
    if specification["kind"] == "legacy":
        config = json.loads((ROOT / specification["config"]).read_text(encoding="utf-8"))
        return MultilingualDocuments(baseline, dense, config)
    return Round2Documents(baseline, dense, dict(shared, **specification))


def run_engines(config, questions, selected=None, replay=False):
    baseline = ManufacturingDocuments()
    chunks, manifest = load_chunks(DEFAULT_INDEX)
    shared = config["shared"]
    if sha256_file(ROOT / shared["index"] / "manifest.json") != shared["index_manifest_sha256"]:
        raise ValueError("Index identity changed.")
    engines = config["engines"] if selected is None else {selected: config["engines"][selected]}
    needs_worker = any(s["kind"] != "lexical" and s.get("strategy") != "bm25" for s in engines.values())
    raw = EncoderClient() if needs_worker else None
    client = MemoRPC(raw) if replay and raw else raw
    dense = DenseIndex(ROOT / shared["index"], chunks, manifest["chunks_sha256"], client) if client else None
    results = {}
    try:
        for name, specification in engines.items():
            engine = load_engine(name, specification, shared, baseline, dense)
            results[name] = {lang: measure(engine, rows, chunks, None if specification["kind"] == "lexical" else client, replay)
                             for lang, rows in questions.items()}
        if replay:
            # One derived gate per variant, entirely from NEW development negatives.
            derived = {}
            for name in ("context", "context_prf"):
                if name not in results:
                    continue
                scores = [r["trace"].get("gate_score") for lang in results[name].values() for r in lang["questions"]
                          if not r["answerable"] and r["trace"].get("gate_score") is not None]
                gate = max(scores) + .1 if scores else 0
                specification = dict(engines[name], minimum_rerank_score=gate)
                engine = load_engine(name, specification, shared, baseline, dense)
                key = name + "_calibrated"
                results[key] = {lang: measure(engine, rows, chunks, client, True) for lang, rows in questions.items()}
                derived[key] = specification
            return {"results": results, "derived_specifications": derived,
                    "rpc_artifacts": {"hits": client.hits, "executed": client.misses}, "runtime": raw.runtime}
        return {"results": results, "runtime": raw.runtime if raw else None}
    finally:
        if raw:
            raw.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--questions", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seal", type=Path)
    parser.add_argument("--engine")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Do not overwrite evidence.")
    if args.seal:
        verify_round2(args.config, args.questions, args.seal)
        changed = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "scripts/compare_rag_round2.py"], cwd=ROOT).returncode
        if changed:
            raise ValueError("Commit the evaluator before opening final judgments.")
    config = json.loads(args.config.read_text(encoding="utf-8"))
    if args.seal and config.get("status") != "FROZEN_FOR_ROUND2_FINAL":
        raise ValueError("Final configuration is not frozen.")
    questions = json.loads(args.questions.read_text(encoding="utf-8"))["sets"]
    start = time.perf_counter()
    if args.seal and not args.engine:
        # Each engine owns only its own worker: no shared model/cache/peak RSS.
        folder = args.output.parent / (args.output.stem + "_engines")
        folder.mkdir(parents=True, exist_ok=False)
        results = {}
        for name in config["engines"]:
            path = folder / (name + ".json")
            command = [sys.executable, "-m", "scripts.compare_rag_round2", "--config", str(args.config), "--questions", str(args.questions),
                       "--output", str(path), "--seal", str(args.seal), "--engine", name]
            subprocess.run(command, cwd=ROOT, check=True)
            results.update(json.loads(path.read_text(encoding="utf-8"))["results"])
        measured = {"results": results, "process_isolation": True, "rpc_cache": False}
    else:
        measured = run_engines(config, questions, args.engine, replay=not bool(args.seal))
    output = {"schema": "rag-round2-evaluation-v1", "created_utc": datetime.now(timezone.utc).isoformat(),
              "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "partition": "SEALED_AI_INTERNAL_FINAL" if args.seal else "NEW_DEVELOPMENT_RPC_REPLAY",
              "config_sha256": sha256_file(args.config), "questions_sha256": sha256_file(args.questions),
              "duration_s": time.perf_counter() - start, "limits": "AI internal paired judgments, incomplete, not expert or human independent.", **measured}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(output, stream, indent=2, ensure_ascii=False)
    print(json.dumps({name: {lang: {"hit5": value["metrics"]["hit_at_5"], "false_acceptances": value["refusals"]["false_acceptances"]}
                                  for lang, value in rows.items()} for name, rows in output["results"].items()}), flush=True)


if __name__ == "__main__":
    main()
