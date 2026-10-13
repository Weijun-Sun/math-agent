"""Read only experiment artifacts; never import this module in the solver."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import statistics


def progress(directory: Path) -> dict:
    events = []
    event_path = directory / "requests.events.jsonl"
    if event_path.exists():
        for line in event_path.read_text(encoding="utf-8").splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
    counts = Counter(e["event_type"] for e in events)
    completed = []
    for path in directory.glob("*.json"):
        if path.stem.isdigit():
            record = json.loads(path.read_text(encoding="utf-8"))
            completed.append({
                "idx": record.get("idx"), "answer": record.get("final_response"),
                "seconds": record.get("elapsed_seconds"), "rounds": record.get("rounds"),
                "mode": record.get("answer_finalization", {}).get("mode"),
            })
    finished = [e["content"].get("response", {}) for e in events if e["event_type"] == "request_finished"]
    last = {}
    for event in events:
        if event["event_type"] not in {"item_heartbeat", "request_slot_wait_started", "request_slot_acquired"}:
            last[str(event["idx"])] = event["event_type"]
    return {
        "arm": directory.name, "completed": len(completed),
        "started": counts["item_started"], "requests": counts["request_started"],
        "request_failed": counts["request_failed"],
        "empty_length": sum(e.get("response_state") == "empty_after_output_limit" for e in finished),
        "response_states": dict(Counter(e.get("response_state") for e in finished)),
        "timeouts": counts["item_timeout"],
        "coverage": dict(Counter(e["content"].get("coverage_status") for e in events
                                 if e["event_type"] == "coverage_check_completed")),
        "last_events": last, "results": completed,
    }


def comparison(root: Path, arms: list[str]) -> dict:
    reports = {}
    for arm in arms:
        path = root / arm / "answer_eval.json"
        if path.exists():
            reports[arm] = json.loads(path.read_text(encoding="utf-8"))
    summary = {}
    for arm, report in reports.items():
        times = sorted(r["elapsed_seconds"] for r in report["records"]
                       if isinstance(r.get("elapsed_seconds"), (int, float)))
        summary[arm] = {
            "completed": report["completed"], "correct": report["correct"],
            "accuracy": report["accuracy"], "unreviewed": report["unreviewed"],
            "mean_seconds": statistics.mean(times) if times else None,
            "median_seconds": statistics.median(times) if times else None,
            "max_seconds": max(times) if times else None,
        }
    pairs = []
    if reports:
        baseline = next(iter(reports))
        base = {str(r["idx"]): r for r in reports[baseline]["records"]}
        for arm, report in reports.items():
            if arm == baseline:
                continue
            wins, losses, common = [], [], 0
            for row in report["records"]:
                before = base.get(str(row["idx"]))
                if not before or before["status"] == "not_run" or row["status"] == "not_run":
                    continue
                common += 1
                if row["correct"] and not before["correct"]:
                    wins.append(row["idx"])
                if before["correct"] and not row["correct"]:
                    losses.append(row["idx"])
            pairs.append({"baseline": baseline, "arm": arm, "paired_completed": common,
                          "wins": wins, "losses": losses, "net": len(wins) - len(losses)})
    report = {"arms": summary, "paired": pairs,
              "limitation": "Same 30 problems support paired engineering evidence, not proof of remote generalization."}
    (root / "comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--arms", nargs="+", default=["baseline", "single_fast", "single_fast_long"])
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--brief", action="store_true")
    args = parser.parse_args()
    if args.compare:
        print(json.dumps(comparison(args.root, args.arms), ensure_ascii=False, indent=2))
    else:
        for arm in args.arms:
            current = progress(args.root / arm)
            if args.brief:
                current = {k: v for k, v in current.items() if k not in {"last_events", "results", "response_states"}}
            print(json.dumps(current, ensure_ascii=False))
