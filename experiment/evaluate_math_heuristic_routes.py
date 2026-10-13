"""Score local retrieval against offline applicability annotations."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiment.build_math_heuristic_corpus_report import read_jsonl  # noqa: E402
from math_agent.agent_ability.math_heuristics.router import index  # noqa: E402


def evaluate(rows: list[dict], annotations: dict) -> dict:
    labels = {str(item["idx"]): item for item in annotations["problems"]}
    if {str(item["idx"]) for item in rows} != set(labels):
        raise ValueError("Every problem must have an independent structural annotation.")
    records = []
    for item in rows:
        label = labels[str(item["idx"])]
        route = index().search(item["problem"], limit=1)
        selected = [hit["name"] for hit in route["selected"]]
        acceptable = set(label["methods"])
        correct = bool(selected and set(selected) <= acceptable) if acceptable else not selected
        records.append({"idx": item["idx"], "selected": selected,
                        "acceptable": sorted(acceptable), "correct": correct,
                        "evidence": label["evidence"], "route": route,
                        "issue": label.get("issue", "")})
    positive = [item for item in records if item["acceptable"]]
    matched = [item for item in records if item["selected"]]
    correct = sum(item["correct"] for item in records)
    relevant = sum(item["correct"] for item in matched)
    return {
        "case_count": len(records), "correct_route_count": correct,
        "route_accuracy": correct / len(records) if records else 0,
        "matched_count": len(matched), "precision": relevant / len(matched) if matched else 0,
        "recall": relevant / len(positive) if positive else 0,
        "zero_hit_count": sum(not item["selected"] for item in records),
        "passed_90_percent": bool(records and correct / len(records) >= 0.9
                                  and matched and relevant / len(matched) >= 0.9),
        "scope": "Static problem-statement routing. Separate from dynamic-turn routing and final-answer correctness.",
        "records": records,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("E:/挑战杯实验/problems_new.jsonl"))
    parser.add_argument("--annotations", type=Path, default=ROOT / "experiment/math_heuristic_annotations.json")
    parser.add_argument("--output", type=Path, default=ROOT / "output/math_heuristics_route_eval.json")
    args = parser.parse_args()
    report = evaluate(read_jsonl(args.input), json.loads(args.annotations.read_text(encoding="utf-8")))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "records"}, indent=2))
    print("mismatches:", [(r["idx"], r["selected"]) for r in report["records"] if not r["correct"]])


if __name__ == "__main__":
    main()
