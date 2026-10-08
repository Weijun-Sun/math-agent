"""Graduation gates for the persistent mathematical CodeAgent.

This module is deliberately a scoring layer, not another agent.  It consumes
session traces produced by ``ComputeSolver`` and fails closed when a required
metric is absent.  A live run can feed it acceptance rows with::

    python -m experiment.codeagent_graduation_benchmark --input output/codeagent_acceptance/acceptance.json

The benchmark keeps implementation behavior and release policy separate: a
green legacy acceptance report is not sufficient for graduation.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable


GRADUATION_THRESHOLDS: dict[str, tuple[str, float]] = {
    "computational_intent_accuracy": (">=", 0.97),
    "constraint_preservation": (">=", 0.98),
    "context_continuity": (">=", 0.98),
    "state_preservation": (">=", 0.98),
    "representation_drift_rate": ("<=", 0.02),
    "final_implementation_success": (">=", 0.97),
    "convergence_rate": (">=", 0.97),
    "root_cause_localization_accuracy": (">=", 0.92),
    "repair_success_rate": (">=", 0.96),
    "patch_locality_rate": (">=", 0.90),
    "unnecessary_rewrite_rate": ("<=", 0.05),
    "same_failure_loop_rate": ("<=", 0.03),
    "semantic_correctness": (">=", 0.98),
    "silent_semantic_error_rate": ("<=", 0.01),
    "wrong_verifier_recovery": (">=", 0.92),
    "false_verification_rate": ("<=", 0.01),
    "regression_preservation": (">=", 0.97),
    "failure_recovery_rate": (">=", 0.95),
    "repeated_agreement": (">=", 0.99),
    "repeated_success": (">=", 0.98),
    "unsupported_result_rate": ("==", 0.0),
    "traceability": ("==", 1.0),
    "dev_hidden_gap": ("<=", 0.05),
    "final_correctness": (">=", 0.94),
    "timeout_rate": ("<=", 0.03),
}


def _gate(value: float | None, operation: str, threshold: float) -> bool:
    if value is None:
        return False
    if operation == ">=":
        return value >= threshold
    if operation == "<=":
        return value <= threshold
    if operation == "==":
        return value == threshold
    raise ValueError(f"unsupported operation: {operation}")


def _mean(rows: list[dict[str, Any]], field: str) -> float | None:
    if not rows or any(field not in row for row in rows):
        return None
    return round(sum(float(bool(row[field])) for row in rows) / len(rows), 4)


def _rate(rows: list[dict[str, Any]], field: str) -> float | None:
    return _mean(rows, field)


def _patch_rates(rows: list[dict[str, Any]]) -> tuple[float | None, float | None]:
    patches = [
        patch
        for row in rows
        for patch in list(row.get("patch_history") or [])
        if not patch.get("kind") or patch.get("kind") == "repair"
    ]
    if not patches:
        return None, None
    locality = sum(bool(patch.get("local_patch")) for patch in patches) / len(patches)
    rewrites = sum(bool(patch.get("rewrite_detected")) for patch in patches) / len(patches)
    return round(locality, 4), round(rewrites, 4)


def _traceability_rate(rows: list[dict[str, Any]]) -> float | None:
    if not rows:
        return None
    required = (
        "task_present",
        "code_present",
        "execution_recorded",
        "verification_recorded",
        "returned_from_validated_attempt",
    )
    valid = 0
    for row in rows:
        trace = row.get("traceability")
        if not isinstance(trace, dict):
            continue
        if trace.get("terminal_status") == "unresolved":
            if trace.get("task_present") and trace.get("terminal_reason"):
                valid += 1
            continue
        if not all(bool(trace.get(key)) for key in required):
            continue
        valid += 1
    return round(valid / len(rows), 4)


def score_rows(
    rows: Iterable[dict[str, Any]],
    *,
    repeats: Iterable[dict[str, Any]] | None = None,
    wrong_verifier: Iterable[dict[str, Any]] | None = None,
    dev_accuracy: float | None = None,
    hidden_accuracy: float | None = None,
) -> dict[str, Any]:
    """Score graduation metrics from trace-rich result rows.

    Missing evidence is represented as ``None`` and therefore fails its Gate.
    This prevents a benchmark from passing merely because a subsystem did not
    emit the field being measured.
    """

    all_rows = [dict(row) for row in rows]
    validated = [row for row in all_rows if row.get("status") == "validated"]
    repeats_list = [dict(row) for row in (repeats or [])]
    verifier_rows = [dict(row) for row in (wrong_verifier or [])]
    patch_locality, rewrite_rate = _patch_rates(all_rows)
    repair_rows = [row for row in all_rows if row.get("repair_eligible")]
    state_rows = [row for row in all_rows if int(row.get("state_total_units") or 0) > 0]

    def field_or_legacy(field: str, legacy: str | None = None) -> float | None:
        if all_rows and all(field in row for row in all_rows):
            return _rate(all_rows, field)
        if legacy and all_rows and all(legacy in row for row in all_rows):
            return _rate(all_rows, legacy)
        return None

    metrics: dict[str, float | None] = {
        "computational_intent_accuracy": field_or_legacy("computational_intent_accuracy", "intent_accurate"),
        "constraint_preservation": field_or_legacy("constraint_preserved"),
        "context_continuity": field_or_legacy("context_continuity"),
        "state_preservation": (
            _rate(state_rows, "state_preserved")
            if state_rows and all("state_preserved" in row for row in state_rows)
            else None
        ),
        "representation_drift_rate": (
            _rate(all_rows, "representation_drift")
            if all_rows and all("representation_drift" in row for row in all_rows)
            else None
        ),
        "final_implementation_success": field_or_legacy("final_implementation_success", "passed"),
        "convergence_rate": field_or_legacy("converged", "passed"),
        "root_cause_localization_accuracy": (
            _rate(repair_rows, "root_cause_localized")
            if repair_rows and all("root_cause_localized" in row for row in repair_rows)
            else None
        ),
        "repair_success_rate": (
            _rate(repair_rows, "repair_success")
            if repair_rows and all("repair_success" in row for row in repair_rows)
            else None
        ),
        "patch_locality_rate": patch_locality,
        "unnecessary_rewrite_rate": rewrite_rate,
        "same_failure_loop_rate": (
            _rate(all_rows, "same_failure_loop")
            if all_rows and all("same_failure_loop" in row for row in all_rows)
            else None
        ),
        "semantic_correctness": field_or_legacy("semantic_correct", "semantic_correct"),
        "silent_semantic_error_rate": (
            _rate(all_rows, "silent_semantic_error")
            if all_rows and all("silent_semantic_error" in row for row in all_rows)
            else None
        ),
        "wrong_verifier_recovery": (
            _rate(verifier_rows, "passed") if verifier_rows else None
        ),
        "false_verification_rate": (
            _rate(all_rows, "false_verification")
            if all_rows and all("false_verification" in row for row in all_rows)
            else None
        ),
        "regression_preservation": (
            1.0 - _rate(all_rows, "regression")
            if all_rows and all("regression" in row for row in all_rows)
            else None
        ),
        "failure_recovery_rate": (
            _rate(repair_rows, "failure_recovered")
            if repair_rows and all("failure_recovered" in row for row in repair_rows)
            else None
        ),
        "repeated_agreement": (
            _rate(repeats_list, "agreed")
            if repeats_list and all("agreed" in row for row in repeats_list)
            else None
        ),
        "repeated_success": (
            _rate(repeats_list, "repeat_passed")
            if repeats_list and all("repeat_passed" in row for row in repeats_list)
            else None
        ),
        "unsupported_result_rate": (
            _rate(all_rows, "unsupported_result")
            if all_rows and all("unsupported_result" in row for row in all_rows)
            else None
        ),
        "traceability": _traceability_rate(all_rows),
        "dev_hidden_gap": (
            float(abs(float(dev_accuracy) - float(hidden_accuracy)))
            if dev_accuracy is not None and hidden_accuracy is not None
            else None
        ),
        "final_correctness": field_or_legacy("final_correctness", "passed"),
        "timeout_rate": (
            _rate(all_rows, "timed_out")
            if all_rows and all("timed_out" in row for row in all_rows)
            else None
        ),
    }
    gates = {
        name: _gate(metrics.get(name), operation, threshold)
        for name, (operation, threshold) in GRADUATION_THRESHOLDS.items()
    }
    return {
        "cases": len(all_rows),
        "metrics": metrics,
        "thresholds": {
            name: {"operation": operation, "value": threshold}
            for name, (operation, threshold) in GRADUATION_THRESHOLDS.items()
        },
        "gates": gates,
        "release_ready": bool(all_rows and all(gates.values())),
        "validated_cases": len(validated),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--dev-input", type=Path)
    parser.add_argument("--wrong-verifier", type=Path)
    parser.add_argument("--output", type=Path, default=Path("output/codeagent_acceptance/graduation.json"))
    args = parser.parse_args()
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    rows = payload.get("cases") if isinstance(payload, dict) else payload
    repeats = payload.get("repeats", []) if isinstance(payload, dict) else []
    dev_accuracy = None
    hidden_accuracy = None
    if isinstance(payload, dict):
        hidden_accuracy = (payload.get("summary") or {}).get("metrics", {}).get("exact_accuracy")
    if args.dev_input:
        dev_payload = json.loads(args.dev_input.read_text(encoding="utf-8"))
        dev_accuracy = (dev_payload.get("summary") or {}).get("metrics", {}).get("exact_accuracy")
    verifier_rows: list[dict[str, Any]] = []
    if args.wrong_verifier:
        verifier_payload = json.loads(args.wrong_verifier.read_text(encoding="utf-8"))
        verifier_result = verifier_payload.get("result", verifier_payload)
        if isinstance(verifier_result, dict):
            verifier_rows.append(verifier_result)
    report = score_rows(
        rows or [],
        repeats=repeats,
        wrong_verifier=verifier_rows,
        dev_accuracy=dev_accuracy,
        hidden_accuracy=hidden_accuracy,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["release_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
