"""Paired, explicit development or sealed-final retrieval experiment. No training.

All outputs are new files. Final execution requires a committed configuration
and a hash-matching seal. No question text is printed to the terminal.
"""
import argparse
import ctypes
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import subprocess
import time

import numpy as np

from src.rag.ingest import load_chunks, sha256_file
from src.rag.manufacturing import DEFAULT_INDEX, ManufacturingDocuments, flat
from src.rag.multilingual import DenseIndex, EncoderClient, MultilingualDocuments

ROOT = Path(__file__).resolve().parents[1]


def rss():
    if hasattr(ctypes, "windll"):
        class Counters(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong)] + [(k, ctypes.c_size_t) for k in
                ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                 "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
        value = Counters()
        value.cb = ctypes.sizeof(value)
        ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        operation = ctypes.windll.psapi.GetProcessMemoryInfo
        operation.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
        if operation(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(value), value.cb):
            return value.WorkingSetSize
    return None


def metrics(evidence, expected, known, faithful):
    pages = [(row["document"], row["page"]) for row in evidence]
    ranks = [i for i, page in enumerate(pages, 1) if page in expected]
    values = {}
    for k in (1, 3, 5):
        relevant = sum(page in expected for page in pages[:k])
        values[f"hit_at_{k}"] = bool(expected & set(pages[:k])) if expected else None
        values[f"recall_at_{k}"] = len(expected & set(pages[:k])) / len(expected) if expected else None
        values[f"precision_at_{k}"] = relevant / k if expected else None
    values.update(mrr_at_5=1 / ranks[0] if ranks else 0, returned=len(pages),
                  returned_page_precision=sum(p in expected for p in pages) / len(pages) if pages and expected else None,
                  citation_exact=sum(faithful), citation_checked=len(faithful),
                  correct_refusal=(not pages) if not known else None,
                  false_refusal=(not pages) if known else None)
    return values


def evaluate(engine, questions, chunks, client, repeats=2):
    lookup = {r["chunk_id"]: r for r in chunks}
    paths = {r["title"]: r["path"] for r in engine.sources}
    rows, times, memories = [], [], []
    for known, entries in ((True, questions["answerable"]), (False, questions["unsupported"])):
        for question in entries:
            expected = {(doc, page) for doc, pages in question.get("pages", {}).items() for page in pages}
            results = []
            for _ in range(repeats):
                start = time.perf_counter()
                result = engine.query(question["question"])
                times.append((time.perf_counter() - start) * 1000)
                results.append(result)
                memories.append({"parent_rss_bytes": rss(), **(client.last_memory if client else {})})
            if any(r != results[0] for r in results[1:]):
                raise ValueError("Non-deterministic repeated retrieval.")
            result = results[0]
            if result.get("retrieval", {}).get("degraded"):
                raise ValueError("Candidate degraded: comparison cannot masquerade as dense inference.")
            evidence, faithful = [], []
            for row in result["evidence"][:5]:
                source = lookup.get(row["chunk_id"])
                quote = row["snippet"].strip("…")
                faithful.append(bool(source and quote and quote in flat(source["text"])
                                     and source["page"] == row["page"] and source["title"] == row["title"]))
                evidence.append({"chunk_id": row["chunk_id"], "document": paths[row["title"]], "page": row["page"],
                                 "page_relevant": (paths[row["title"]], row["page"]) in expected,
                                 "score": row.get("relevance_score")})
            rows.append({"id": question["id"], "answerable": known, "status": result["status"],
                         "evidence": evidence, **metrics(evidence, expected, known, faithful)})
    known_rows = [r for r in rows if r["answerable"]]
    unsupported = [r for r in rows if not r["answerable"]]
    average = lambda key: statistics.mean(r[key] for r in known_rows)
    total = sum(r["citation_checked"] for r in rows)
    worker_memory = max((m.get("worker_rss_bytes", 0) for m in memories), default=0)
    parent_memory = max((m["parent_rss_bytes"] for m in memories if m.get("parent_rss_bytes") is not None), default=None)
    return {"answerable": len(known_rows), "unsupported": len(unsupported),
            "metrics": {key: average(key) for key in ("hit_at_1", "hit_at_3", "hit_at_5", "recall_at_1", "recall_at_3", "recall_at_5",
                                                     "precision_at_1", "precision_at_3", "precision_at_5", "mrr_at_5")},
            "refusals": {"correct": sum(r["correct_refusal"] for r in unsupported), "total": len(unsupported),
                         "false_refusals": sum(r["false_refusal"] for r in known_rows)},
            "citations": {"exact": sum(r["citation_exact"] for r in rows), "checked": total,
                          "faithfulness": sum(r["citation_exact"] for r in rows) / total if total else None,
                          "judged_page_relevant": sum(e["page_relevant"] for r in rows for e in r["evidence"]),
                          "snippet_semantic_relevance": "NOT_HUMAN_ANNOTATED"},
            "performance": {"repeats": repeats, "queries": len(times), "median_ms": statistics.median(times),
                            "first_query_ms": times[0],
                            "p95_ms": float(np.percentile(times, 95)), "maximum_ms": max(times),
                            "parent_rss_bytes": parent_memory, "worker_rss_bytes": worker_memory,
                            "worker_peak_rss_bytes": max((m.get("worker_peak_rss_bytes", 0) for m in memories), default=0),
                            "note": "RSS sampled after query; shared worker cache and first model load affect timings; not a randomized throughput benchmark."},
            "questions": rows}


def verify_final(config_path, questions_path, seal_path):
    seal = json.loads(seal_path.read_text(encoding="utf-8"))
    if sha256_file(questions_path) != seal["sha256"]:
        raise ValueError("Sealed final judgments have changed.")
    for path in (config_path, seal_path):
        relative = path.resolve().relative_to(ROOT).as_posix()
        committed = subprocess.check_output(["git", "show", f"HEAD:{relative}"], cwd=ROOT)
        if committed != path.read_bytes():
            raise ValueError("Final comparison requires a committed, unchanged configuration and seal.")
    if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "src/rag", "scripts/compare_multilingual_rag.py"], cwd=ROOT).returncode:
        raise ValueError("Commit retrieval source changes before final evaluation.")
    return seal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--final-seal", type=Path)
    parser.add_argument("--repeats", type=int, default=2)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output; previous evidence cannot be overwritten.")
    if not 1 <= args.repeats <= 5:
        parser.error("Use one to five repetitions.")
    seal = verify_final(args.config, args.questions, args.final_seal) if args.final_seal else None
    config = json.loads(args.config.read_text(encoding="utf-8"))
    if seal and config.get("status") != "FROZEN_FOR_INTERNAL_FINAL":
        raise ValueError("Freeze and commit the candidate configuration before unsealing final judgments.")
    if sha256_file(ROOT / config["index"] / "manifest.json") != config["index_manifest_sha256"]:
        raise ValueError("The configured index fingerprint changed.")
    questions = json.loads(args.questions.read_text(encoding="utf-8"))["sets"]
    baseline = ManufacturingDocuments()
    chunks, report = load_chunks(DEFAULT_INDEX)
    start = time.perf_counter()
    client = EncoderClient()
    try:
        dense = DenseIndex(ROOT / config["index"], chunks, report["chunks_sha256"], client)
        engines = {"lexical": baseline, **{name: MultilingualDocuments(baseline, dense, dict(config, **candidate))
                                        for name, candidate in config["candidates_to_compare"].items()}}
        output = {"schema": "multilingual-retrieval-comparison-v1", "created_utc": datetime.now(timezone.utc).isoformat(),
                  "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                  "config_sha256": sha256_file(args.config), "questions_sha256": sha256_file(args.questions),
                  "index_manifest_sha256": sha256_file(ROOT / config["index"] / "manifest.json"),
                  "source_chunks_sha256": report["chunks_sha256"],
                  "partition": "SEALED_INTERNAL_FINAL_NOT_EXTERNALLY_ANNOTATED" if seal else "DEVELOPMENT_ONLY",
                  "limitations": "Page judgments are non-exhaustive and not externally human annotated. Paired languages are dependent. Scores are not probabilities.",
                  "worker_startup_ms": (time.perf_counter() - start) * 1000, "runtime": client.runtime,
                  "results": {name: {language: evaluate(engine, rows, chunks, None if name == "lexical" else client, args.repeats)
                                     for language, rows in questions.items()} for name, engine in engines.items()}}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(output, stream, ensure_ascii=False, indent=2)
        for name, result in output["results"].items():
            print(name, json.dumps({lang: {"hit5": block["metrics"]["hit_at_5"], "refusals": block["refusals"],
                                         "median_ms": block["performance"]["median_ms"]} for lang, block in result.items()}))
    finally:
        client.close()


if __name__ == "__main__":
    main()
