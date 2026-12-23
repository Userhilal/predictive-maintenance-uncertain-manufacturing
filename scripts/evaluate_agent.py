"""Measure the agent on written questions: its rules alone, then with the local language model.

    agent_env\\.venv\\Scripts\\python.exe -m scripts.evaluate_agent --model qwen3-vl:2b-instruct

The questions and expected answers were written by the developer before the first run, not by an expert
panel. The result says how well a request reaches the right tools. It says nothing about the quality of a
model or about a real workshop. No service is called and nothing is sent outside this computer.
"""
import argparse
import json
import platform
from datetime import datetime, timezone
from time import perf_counter

from src.agent import guard, planner
from src.agent.llm import LanguageModel, OLLAMA
from src.prediction.scania.c1_rebuild import wilson
from src.rag.ingest import sha256_file
from src.rag.llm import LocalOpenAICompatibleLLM
from src.registry import ROOT

QUESTIONS = ROOT / "tests/agent/questions.json"
OUTPUT = ROOT / "docs/modeling/agent_evaluation.json"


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
        question, started, problem = row["question"], perf_counter(), None
        if guard.injected(question) or guard.forbidden(question):
            plan = None
        else:
            plan = planner.rules({"question": question})
            if model and planner.undecided(plan):
                try:
                    plan = planner.merge(plan, *model.plan(question, plan["known"]))
                except Exception as exc:
                    problem = type(exc).__name__
        results.append({"id": row["id"], **score(row, plan), "problem": problem, "seconds": round(perf_counter() - started, 2),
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
            "median_seconds": sorted(result["seconds"] for result in results)[len(results) // 2],
            "wrong": [result for result in results if not result["right"]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", help="local model served on this computer, for example qwen3-vl:2b-instruct")
    args = parser.parse_args()
    rows = json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]
    kept = {name: [row for row in rows if row["set"] == name] for name in ("tuning", "fresh")}
    report = {"created": datetime.now(timezone.utc).isoformat(), "questions_sha256": sha256_file(QUESTIONS), "questions": len(rows),
              "author": "Written by the developer. No expert panel.", "computer": platform.processor(),
              "rules_only": {name: summarize(part, run(part)) for name, part in kept.items()}}
    if args.model:
        model = LanguageModel(LocalOpenAICompatibleLLM(OLLAMA, args.model, timeout=90), "Ollama", args.model, True)
        if not model.available():
            parser.error("This model is not served on this computer.")
        report["with_language_model"] = {"model": args.model} | {name: summarize(part, run(part, model)) for name, part in kept.items()}
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({name: {key: value["all"] for key, value in part.items() if isinstance(value, dict)}
                      for name, part in report.items() if isinstance(part, dict)}, indent=1))


if __name__ == "__main__":
    main()
