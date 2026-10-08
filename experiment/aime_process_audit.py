"""Audit AIME batch outputs without feeding reference answers to the solver.

The report combines final-answer accuracy with workflow telemetry from each
``*.events.jsonl`` file.  It is intentionally read-only and can compare old
and new output directories produced by different workflow revisions.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import statistics
from typing import Any, Iterable


REQUEST_LABEL_GROUPS = {
    "reasoner": "reasoner_round_",
    "compute": "compute_",
    "macro": "macro_controller",
    "coverage": "coverage_checker",
    "formatter": "answer_formatter",
}


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    values: list[dict[str, Any]] = []
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError):
        return values
    for line in lines:
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            values.append(value)
    return values


def _answer_key(value: Any) -> str:
    text = "".join(str(value or "").split()).strip("$\\()[]{}")
    if text.lstrip("+-").isdigit():
        try:
            return str(int(text))
        except ValueError:
            pass
    return text.lower()


def _percent(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return round(100.0 * numerator / denominator, 1)


def _distribution(values: Iterable[float]) -> dict[str, float]:
    ordered = sorted(float(value) for value in values)
    if not ordered:
        return {}

    def percentile(fraction: float) -> float:
        index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * fraction)))
        return round(ordered[index], 3)

    return {
        "mean": round(statistics.fmean(ordered), 3),
        "p50": percentile(0.5),
        "p90": percentile(0.9),
        "max": round(ordered[-1], 3),
    }


def _request_group(label: str) -> str:
    for group, prefix in REQUEST_LABEL_GROUPS.items():
        if label.startswith(prefix):
            return group
    return "other"


def load_references(path: Path) -> dict[str, str]:
    references: dict[str, str] = {}
    for record in _read_jsonl(path):
        idx = str(record.get("idx") or "").strip()
        answer = _answer_key(record.get("reference_answer"))
        if idx and answer:
            references[idx] = answer
    return references


def audit_directory(output_dir: Path, references: dict[str, str]) -> dict[str, Any]:
    result_paths = sorted(
        path
        for path in output_dir.glob("*.json")
        if not path.name.endswith(".events.json") and path.name != "summary.json"
    )
    results = [value for path in result_paths if (value := _read_json(path)) is not None]
    result_by_idx = {
        str(result.get("idx") or ""): result
        for result in results
        if str(result.get("idx") or "").strip()
    }

    matched = 0
    correct = 0
    nonempty = 0
    success_status = 0
    elapsed: list[float] = []
    rounds: list[float] = []
    wrong_items: list[dict[str, str]] = []
    for idx, result in result_by_idx.items():
        answer = _answer_key(result.get("final_response"))
        if answer and answer not in {"unknown", "undetermined"}:
            nonempty += 1
        if str(result.get("status") or "").lower() == "success":
            success_status += 1
        if isinstance(result.get("elapsed_seconds"), (int, float)):
            elapsed.append(float(result["elapsed_seconds"]))
        if isinstance(result.get("rounds"), (int, float)):
            rounds.append(float(result["rounds"]))
        reference = references.get(idx)
        if reference is None:
            continue
        matched += 1
        if answer == reference:
            correct += 1
        else:
            wrong_items.append({"idx": idx, "answer": answer, "reference": reference})

    events: list[dict[str, Any]] = []
    item_event_files = [
        path
        for path in output_dir.glob("*.events.jsonl")
        if path.name != "requests.events.jsonl"
    ]
    for path in item_event_files:
        events.extend(_read_jsonl(path))

    event_counts = Counter(str(event.get("event_type") or "") for event in events)
    finish_reasons: Counter[str] = Counter()
    coverage_statuses: Counter[str] = Counter()
    request_failures: Counter[str] = Counter()
    request_elapsed: dict[str, list[float]] = defaultdict(list)
    compute_statuses: Counter[str] = Counter()
    rejected_reasons: Counter[str] = Counter()
    item_finished = set()
    item_started = set()

    for event in events:
        event_type = str(event.get("event_type") or "")
        idx = str(event.get("idx") or "")
        content = event.get("content")
        content = content if isinstance(content, dict) else {}
        if event_type == "item_started":
            item_started.add(idx)
        elif event_type == "item_finished":
            item_finished.add(idx)
        elif event_type == "reasoner_interaction_completed":
            finish_reasons[str(content.get("finish_reason") or "missing")] += 1
        elif event_type == "coverage_check_completed":
            coverage_statuses[str(content.get("coverage_status") or "missing")] += 1
        elif event_type == "request_finished":
            label = str(content.get("request_label") or "")
            value = content.get("attempt_elapsed_seconds", content.get("elapsed_seconds"))
            if isinstance(value, (int, float)):
                request_elapsed[_request_group(label)].append(float(value))
        elif event_type == "request_failed":
            request_failures[str(content.get("error_category") or "unknown")] += 1
        elif event_type == "compute_tool_completed":
            compute_statuses["completed"] += 1
        elif event_type in {"compute_tool_failed", "compute_unresolved"}:
            compute_statuses[event_type] += 1
        elif event_type == "reasoner_tool_request_rejected":
            reason = str(content.get("reason") or content.get("error") or "unknown")
            rejected_reasons[reason] += 1

    tool_requests = event_counts["reasoner_tool_call_requested"]
    tool_completed = event_counts["reasoner_tool_execution_completed"]
    tool_failed = event_counts["reasoner_tool_execution_failed"]
    tool_rejected = event_counts["reasoner_tool_request_rejected"]
    compute_terminal = sum(compute_statuses.values())

    return {
        "output_dir": str(output_dir),
        "expected_items": len(references),
        "result_files": len(results),
        "event_files": len(item_event_files),
        "started_items": len(item_started),
        "finished_items": len(item_finished),
        "completion_rate": _percent(len(results), len(references)),
        "nonempty_submission_rate": _percent(nonempty, len(results)),
        "success_status_rate": _percent(success_status, len(results)),
        "accuracy": _percent(correct, matched),
        "correct": correct,
        "matched": matched,
        "wrong_items": wrong_items,
        "elapsed_seconds": _distribution(elapsed),
        "rounds": _distribution(rounds),
        "reasoner_finish_reasons": dict(finish_reasons),
        "tool": {
            "requests": tool_requests,
            "execution_completed": tool_completed,
            "execution_failed": tool_failed,
            "request_rejected": tool_rejected,
            "request_acceptance_rate": _percent(
                max(0, tool_requests - tool_rejected), tool_requests
            ),
            "execution_completion_rate": _percent(tool_completed, tool_requests),
            "compute_terminal": compute_terminal,
            "compute_statuses": dict(compute_statuses),
            "rejected_reasons": dict(rejected_reasons),
        },
        "macro": {
            "started": event_counts["macro_control_started"],
            "updated": event_counts["macro_control_updated"],
            "failed": event_counts["macro_control_failed"],
            "update_rate": _percent(
                event_counts["macro_control_updated"],
                event_counts["macro_control_started"],
            ),
        },
        "coverage": {
            "started": event_counts["coverage_check_started"],
            "completed": event_counts["coverage_check_completed"],
            "statuses": dict(coverage_statuses),
        },
        "request_failures": dict(request_failures),
        "request_elapsed_seconds": {
            group: _distribution(values) for group, values in sorted(request_elapsed.items())
        },
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference_file", type=Path)
    parser.add_argument("output_dirs", nargs="+", type=Path)
    parser.add_argument("--pretty", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    references = load_references(args.reference_file)
    reports = [audit_directory(path, references) for path in args.output_dirs]
    print(json.dumps(reports, ensure_ascii=False, indent=2 if args.pretty else None))


if __name__ == "__main__":
    main()
