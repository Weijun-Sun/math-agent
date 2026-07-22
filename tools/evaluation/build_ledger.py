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

from agent_core import router_taxonomy
from agent_core.answer_check import answers_match
from tools.evaluation.eval_sample import load_jsonl, load_output


#生成逐题账本和错题分析报告。
def trace_events(output: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not output:
        return []
    trace = output.get("trace", [])
    return trace if isinstance(trace, list) else []


def trace_content(trace: list[dict[str, Any]], step: str) -> dict[str, Any]:
    for event in trace:
        if event.get("step") == step and isinstance(event.get("content"), dict):
            return event["content"]
    return {}


def trace_contents_prefix(trace: list[dict[str, Any]], prefix: str) -> list[dict[str, Any]]:
    values = []
    for event in trace:
        if str(event.get("step", "")).startswith(prefix) and isinstance(event.get("content"), dict):
            values.append(event["content"])
    return values


def infer_failure_type(row: dict[str, Any]) -> str:
    if row["status"] == "missing":
        return "missing_output"
    if row["status"] == "error":
        return "runtime_error"
    if row["status"] == "correct":
        return ""
    if row.get("rule_hit"):
        return "rule_error"
    # Compare route subject against the expected subject only after normalising
    # both sides to canonical English ids. Comparing a raw Chinese gold label
    # (e.g. "复分析") directly with an English route id (e.g.
    # "complex_analysis") used to flag ~every row as a mismatch.
    route_subject = row.get("route_subject")
    if route_subject:
        route_norm = router_taxonomy.normalize_problem_type(route_subject)
        expected_norm = router_taxonomy.normalize_problem_type(row.get("route_subject_expected") or "")
        if route_norm != expected_norm:
            return "route_or_subject_mismatch"
    if row.get("match_type") == "none" or row.get("failure_type"):
        return row.get("failure_type") or "answer_mismatch"
    return "model_or_verify_error"


def build_row(item: dict[str, Any], output_dir: Path) -> dict[str, Any]:
    idx = item["idx"]
    expected = item.get("answer", "")
    subject = item.get("subject", "unknown")
    # Normalise the gold subject to a canonical English route id (e.g. "复分析"
    # -> "complex_analysis") so it can be compared against route_subject. The
    # raw Chinese label is retained in the "subject" field for human review.
    route_subject_expected = router_taxonomy.normalize_problem_type(subject)
    output = load_output(output_dir, idx)

    base = {
        "idx": idx,
        "subject": subject,
        "source": item.get("source", ""),
        "expected": expected,
        "output_status": "",
        "final_response": "",
        "extracted": "",
        "normalized_prediction": "",
        "normalized_gold": "",
        "match_type": "",
        "failure_type": "",
        "status": "",
        "route_subject": "",
        "route_subject_expected": route_subject_expected,
        "route_difficulty": "",
        "candidate_count": 0,
        "verifier_enabled": False,
        "rule_hit": False,
        "rule_name": "",
        "selected_confidence": "",
        "selected_consensus": "",
        "selected_verifier": "",
        "parsed_problem_type": "",
        "route_subroutes": "",
        "verifier_issue_count": 0,
        "state_attempt_count": 0,
        "state_error_count": 0,
    }

    if output is None:
        base["status"] = "missing"
        base["failure_type"] = infer_failure_type(base)
        return base

    base["output_status"] = output.get("status", "")
    if output.get("status") == "error":
        base["status"] = "error"
        base["error_type"] = output.get("error", {}).get("type", "")
        base["error_message"] = output.get("error", {}).get("message", "")
        base["failure_type"] = infer_failure_type(base)
        return base

    final_response = output.get("final_response", "")
    check = answers_match(final_response, expected, options=item.get("options") or item.get("metadata", {}).get("options"))
    base.update(
        {
            "final_response": final_response,
            "extracted": check.extracted_answer,
            "normalized_prediction": check.normalized_prediction,
            "normalized_gold": check.normalized_gold,
            "match_type": check.match_type,
            "status": "correct" if check.gold_match else "wrong",
        }
    )

    trace = trace_events(output)
    route = trace_content(trace, "meta_route")
    parsed = trace_content(trace, "extract_agent")
    rule = trace_content(trace, "rule_solver")
    selected = trace_content(trace, "select_final_response")
    finalize = trace_content(trace, "finalize")
    policy_calls = trace_contents_prefix(trace, "policy_call_")
    verifier_calls = trace_contents_prefix(trace, "verifier_call_")
    state_summary = finalize.get("state_summary", {}) if isinstance(finalize.get("state_summary"), dict) else {}
    subroutes = route.get("subroutes", [])
    subroute_names = [
        str(item.get("method", ""))
        for item in subroutes
        if isinstance(item, dict) and item.get("method")
    ]
    problem_type = parsed.get("problem_type", [])
    if isinstance(problem_type, list):
        problem_type_text = ",".join(str(item) for item in problem_type)
    else:
        problem_type_text = str(problem_type)

    base.update(
        {
            "route_subject": route.get("subject", ""),
            "route_difficulty": route.get("difficulty", ""),
            "candidate_count": route.get("candidate_count", len(policy_calls)),
            "verifier_enabled": route.get("verifier_enabled", False),
            "rule_hit": bool(rule),
            "rule_name": rule.get("rule", ""),
            "selected_confidence": selected.get("confidence_score", ""),
            "selected_consensus": selected.get("consensus_score", ""),
            "selected_verifier": selected.get("verifier_score", ""),
            "parsed_problem_type": problem_type_text,
            "route_subroutes": ",".join(subroute_names),
            "verifier_issue_count": sum(len(call.get("issues", [])) for call in verifier_calls),
            "state_attempt_count": state_summary.get("attempt_count", 0),
            "state_error_count": state_summary.get("error_count", 0),
        }
    )
    base["failure_type"] = infer_failure_type(base)
    return base


def build_ledger(input_file: Path, output_dir: Path) -> list[dict[str, Any]]:
    return [build_row(item, output_dir) for item in load_jsonl(input_file)]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    counts = Counter(row["status"] for row in rows)
    by_subject: dict[str, Counter] = defaultdict(Counter)
    failures = Counter(row["failure_type"] for row in rows if row.get("failure_type"))
    rules = Counter(row["rule_name"] for row in rows if row.get("rule_name"))
    for row in rows:
        by_subject[row["subject"]][row["status"]] += 1
    return {
        "total": len(rows),
        "counts": dict(counts),
        "accuracy": counts.get("correct", 0) / len(rows) if rows else 0.0,
        "by_subject": {subject: dict(counter) for subject, counter in sorted(by_subject.items())},
        "failure_types": dict(failures),
        "rule_hits": dict(rules),
    }


def write_markdown(path: Path, rows: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Error Analysis",
        "",
        "## Summary",
        "",
        f"- Total: {summary['total']}",
        f"- Accuracy: {summary['accuracy']:.2%}",
        f"- Counts: `{json.dumps(summary['counts'], ensure_ascii=False)}`",
        "",
        "## By Subject",
        "",
        "| Subject | Correct | Wrong | Missing | Error |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for subject, counts in summary["by_subject"].items():
        lines.append(
            f"| {subject} | {counts.get('correct', 0)} | {counts.get('wrong', 0)} | "
            f"{counts.get('missing', 0)} | {counts.get('error', 0)} |"
        )

    lines.extend(["", "## Failure Types", ""])
    if summary["failure_types"]:
        for failure_type, count in sorted(summary["failure_types"].items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"- `{failure_type}`: {count}")
    else:
        lines.append("- None")

    lines.extend(
        [
            "",
            "## Wrong / Missing / Error Rows",
            "",
            "| idx | subject | status | expected | final_response | extracted | failure_type | rule | route |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    problem_rows = [row for row in rows if row["status"] != "correct"]
    if not problem_rows:
        lines.append("| - | - | - | - | - | - | - | - | - |")
    else:
        for row in problem_rows:
            lines.append(
                f"| {row['idx']} | {row['subject']} | {row['status']} | {row['expected']} | "
                f"{row['final_response']} | {row['extracted']} | {row['failure_type']} | "
                f"{row['rule_name']} | {row['route_subject']} |"
            )

    lines.extend(["", "## Next Actions", ""])
    if problem_rows:
        for failure_type, _ in sorted(summary["failure_types"].items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"- Create an Issue for `{failure_type}`.")
    else:
        lines.append("- No failing rows in this run. Expand the self-test set or run a harder split.")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a per-problem ledger and markdown error analysis.")
    parser.add_argument("--input_file", required=True, type=Path)
    parser.add_argument("--output_dir", required=True, type=Path)
    parser.add_argument("--ledger_out", required=True, type=Path)
    parser.add_argument("--markdown_out", type=Path)
    parser.add_argument("--summary_out", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    rows = build_ledger(args.input_file, args.output_dir)
    summary = summarize(rows)
    write_jsonl(args.ledger_out, rows)
    if args.summary_out:
        args.summary_out.parent.mkdir(parents=True, exist_ok=True)
        args.summary_out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.markdown_out:
        write_markdown(args.markdown_out, rows, summary)
    print(json.dumps({"ledger": str(args.ledger_out), "summary": summary}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
