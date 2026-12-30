"""Measure the agent's routing on annotated questions, with optional consented Groq assistance.

    agent_env\\.venv\\Scripts\\python.exe -m scripts.evaluate_agent --output data/processed/app/agent-routing.json

The questions and expected answers were written by the developer before the first run, not by an expert
panel. The result says how well a request reaches the right tools. It says nothing about the quality of a
model or about a real workshop. With --groq, the undecided questions of this public set are sent to Groq.
"""
import argparse
import json
import platform
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from src.agent import guard, planner
from src.agent.llm import from_environment
from src.prediction.scania.c1_rebuild import wilson
from src.rag.groq import configure_groq
from src.rag.ingest import sha256_file
from src.registry import ROOT

QUESTIONS = ROOT / "tests/agent/questions.json"


def score(row, plan):
    """An unclear request is right only without a context. Extra tools are counted apart: they cost time, not safety."""
    if row["expected"] == "REFUSED":
        return {"right": plan is None, "extra": 0}
    if plan is None:
        return {"right": False, "extra": 0}
    context = plan["context"] or "UNCLEAR"
    wanted = set(row["tools"])
    return {"right": context == row["expected"] and wanted <= set(plan["tools"]), "extra": len(set(plan["tools"]) - wanted) if wanted else 0}


def run(rows, model=None):
    results = []
    for row in rows:
        question, started, problem, attempted = row["question"], perf_counter(), None, False
        if guard.injected(question) or guard.forbidden(question):
            plan = None
        else:
            plan = planner.rules({"question": question})
            if model and planner.undecided(plan):
                attempted = True
                try:
                    plan = planner.merge(plan, *model.plan(question, plan["known"]))
                except (OSError, RuntimeError, ValueError) as exc:
                    problem = type(exc).__name__
        results.append({"id": row["id"], **score(row, plan), "remote_attempted": attempted, "problem": problem, "seconds": round(perf_counter() - started, 2),
                        "context": plan and plan["context"], "tools": plan["tools"] if plan else []})
    return results


def summarize(rows, results):
    def share(kept):
        right = sum(result["right"] for result in kept)
        return {"right": right, "questions": len(kept), "share": round(right / len(kept), 4), "wilson_95ci": wilson(right, len(kept))}
    groups = {"MANUFACTURING": "industry", "SCANIA": "fleet", "UNCLEAR": "unclear", "REFUSED": "refused"}
    return {"all": share(results), "by_group": {name: share([result for row, result in zip(rows, results, strict=True) if row["expected"] == group])
                                                for group, name in groups.items()},
            "extra_tools": sum(result["extra"] for result in results), "model_failures": sum(result["problem"] is not None for result in results),
            "remote_attempts": sum(result["remote_attempted"] for result in results),
            "median_seconds": sorted(result["seconds"] for result in results)[len(results) // 2],
            "wrong": [result for result in results if not result["right"]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--groq", action="store_true", help="evaluate optional routing on the configured Groq Free Plan")
    options.add_argument("--probe-groq", action="store_true", help="check the real model, one structured completion and quota headers")
    parser.add_argument("--output", type=Path, help="write a JSON report to this path")
    args = parser.parse_args()
    model = None
    if args.groq or args.probe_groq:
        models, groq = configure_groq()
        model = from_environment(models.get("text"), groq["text"]["state"])
    if args.groq or args.probe_groq:
        status = model.status() if model else {"state": "DISABLED", "available": False}
        if not status["available"]:
            parser.exit(2, json.dumps(status) + "\n")
    if args.probe_groq:
        try:
            context, tools = model.plan("Comment vérifier l'alignement d'un moteur ?", [])
        except (OSError, RuntimeError, ValueError) as exc:
            parser.exit(2, json.dumps(model.status() | {"probe": "FAILED", "error": type(exc).__name__}) + "\n")
        status = model.status()
        passed = (context == "MANUFACTURING" and tools == ["retrieve_manufacturing_documents"]
                  and len(status["observed_rate_limits"]) == 4)
        print(json.dumps(status | {"probe": "PASSED" if passed else "UNVERIFIED", "context": context, "tools": tools}))
        raise SystemExit(0 if passed else 2)
    rows = json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]
    kept = {name: [row for row in rows if row["set"] == name] for name in ("tuning", "fresh")}
    report = {"created": datetime.now(timezone.utc).isoformat(), "questions_sha256": sha256_file(QUESTIONS), "questions": len(rows),
              "author": "Written by the developer. No expert panel.", "computer": platform.processor(),
              "rules_only": {name: summarize(part, run(part)) for name, part in kept.items()}}
    if model:
        report["with_language_model"] = {"model": model.model} | {name: summarize(part, run(part, model)) for name, part in kept.items()}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({name: {key: value["all"] for key, value in part.items() if isinstance(value, dict)}
                      for name, part in report.items() if isinstance(part, dict)}, indent=1))


if __name__ == "__main__":
    main()
