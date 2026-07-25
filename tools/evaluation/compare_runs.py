from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from math_agent.verification.answer_check import answers_match
from tools.evaluation.eval_sample import load_jsonl, load_output


def gain_type(base_correct: bool, enhanced_correct: bool) -> str:
    if base_correct and enhanced_correct:
        return "native_solved"
    if (not base_correct) and enhanced_correct:
        return "enhanced_gain"
    if base_correct and (not enhanced_correct):
        return "enhanced_regression"
    return "still_unsolved"


def row_for_item(item: dict[str, Any], base_dir: Path, enhanced_dir: Path) -> dict[str, Any]:
    idx = item["idx"]
    expected = item.get("answer", "")
    base_output = load_output(base_dir, idx)
    enhanced_output = load_output(enhanced_dir, idx)

    base_response = (base_output or {}).get("final_response", "")
    enhanced_response = (enhanced_output or {}).get("final_response", "")

    base_check = answers_match(base_response, expected, options=item.get("options") or item.get("metadata", {}).get("options"))
    enhanced_check = answers_match(enhanced_response, expected, options=item.get("options") or item.get("metadata", {}).get("options"))

    rule_name = ""
    rule_hit = False
    gain_source = ""
    if enhanced_output:
        trace = enhanced_output.get("trace", [])
        for event in trace:
            if event.get("step") == "rule_solver":
                content = event.get("content", {})
                rule_name = str(content.get("rule", ""))
                rule_hit = True
                gain_source = "rule_gain"
                break
        if not gain_source and any(str(event.get("step", "")).startswith("verifier_call_") for event in trace):
            gain_source = "verifier_or_consensus"

    return {
        "idx": idx,
        "subject": item.get("subject", "unknown"),
        "expected": expected,
        "base_final_response": base_response,
        "base_correct": base_check.gold_match,
        "enhanced_final_response": enhanced_response,
        "enhanced_correct": enhanced_check.gold_match,
        "gain_type": gain_type(base_check.gold_match, enhanced_check.gold_match),
        "rule_hit": rule_hit,
        "rule_name": rule_name,
        "gain_source": gain_source,
    }


def build_report(input_file: Path, base_dir: Path, enhanced_dir: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows = [row_for_item(item, base_dir, enhanced_dir) for item in load_jsonl(input_file)]
    counts = Counter(row["gain_type"] for row in rows)
    by_subject: dict[str, Counter] = defaultdict(Counter)
    for row in rows:
        by_subject[row["subject"]][row["gain_type"]] += 1
    summary = {
        "total": len(rows),
        "gain_types": dict(counts),
        "by_subject": {subject: dict(counter) for subject, counter in sorted(by_subject.items())},
    }
    return rows, summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare baseline and enhanced output dirs per problem.")
    parser.add_argument("--input_file", required=True, type=Path)
    parser.add_argument("--base_dir", required=True, type=Path)
    parser.add_argument("--enhanced_dir", required=True, type=Path)
    parser.add_argument("--report_out", required=True, type=Path)
    parser.add_argument("--summary_out", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    rows, summary = build_report(args.input_file, args.base_dir, args.enhanced_dir)
    args.report_out.parent.mkdir(parents=True, exist_ok=True)
    args.report_out.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    if args.summary_out:
        args.summary_out.parent.mkdir(parents=True, exist_ok=True)
        args.summary_out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"report": str(args.report_out), "summary": summary}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

