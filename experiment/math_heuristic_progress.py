"""Read-only progress summary without grading ambiguous symbolic answers."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiment.build_math_heuristic_corpus_report import read_jsonl
from experiment.math_heuristic_answer_eval import simple_grade


def progress(output_dir: Path, input_path: Path) -> dict:
    rows = read_jsonl(input_path)
    gold = {str(row["idx"]): row["ground_truth"] for row in rows}
    annotations = json.loads((ROOT / "experiment/math_heuristic_annotations.json").read_text(encoding="utf-8"))
    labels = {str(row["idx"]): set(row["methods"]) for row in annotations["problems"]}
    records = []
    for idx in gold:
        path = output_dir / f"{idx}.json"
        if path.exists():
            item = json.loads(path.read_text(encoding="utf-8"))
            correct, status = simple_grade(gold[idx], item.get("final_response", ""))
            records.append({"idx": idx, "correct": correct, "grade": status,
                            "answer": str(item.get("final_response", ""))[:160], "elapsed": item.get("elapsed_seconds")})
    events = []
    path = output_dir / "requests.events.jsonl"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    starts = {str(event["idx"]): event["timestamp"] for event in events if event["event_type"] == "item_started"}
    events = [event for event in events if event["timestamp"] >= starts.get(str(event["idx"]), 0)]
    initial = {}
    for event in events:
        if event["event_type"] == "math_heuristic_routed" and event["content"].get("round") == 2:
            initial[str(event["idx"])] = event["content"]
    route_right = sum(bool(route.get("selected")) and all(item["name"] in labels[idx] for item in route["selected"])
                      for idx, route in initial.items())
    categories = Counter(event["content"].get("error_category", "") for event in events if event["event_type"] == "request_failed")
    return {"completed": len(records), "total": len(rows),
            "confirmed_correct": sum(row["correct"] is True for row in records),
            "confirmed_wrong": sum(row["correct"] is False for row in records),
            "requires_symbolic_or_manual_grading": sum(row["correct"] is None for row in records),
            "initial_routes_observed": len(initial), "initial_routes_matching_annotations": route_right,
            "request_failures": dict(categories),
            "native_compute_calls": sum(
                event["event_type"] == "reasoner_tool_call_requested"
                and not str(event["content"].get("call_id", "")).startswith("recovered_compute_call_")
                for event in events
            ),
            "content_recovered_compute_calls": sum(
                event["event_type"] == "reasoner_tool_call_requested"
                and str(event["content"].get("call_id", "")).startswith("recovered_compute_call_")
                for event in events
            ),
            "latest_completed": records[-6:]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("E:/挑战杯实验/problems_new.jsonl"))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(progress(args.output_dir, args.input), ensure_ascii=False, indent=2))
