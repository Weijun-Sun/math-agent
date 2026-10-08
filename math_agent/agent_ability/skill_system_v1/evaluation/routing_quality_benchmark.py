"""Evaluate Skill routing on positive, negative, ambiguous, and metadata controls.

The cases are routed by ``route_problem`` itself. No case receives a direct
Skill assignment, and no answer is included in the fixture.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from ..router import route_problem


ROOT = Path(__file__).resolve().parent
CASES_PATH = ROOT / "routing_cases.json"


def _evaluate_case(case: dict[str, Any]) -> dict[str, Any]:
    route = route_problem(
        str(case.get("text") or ""),
        case.get("metadata") if isinstance(case.get("metadata"), dict) else None,
    )
    expected_decision = str(case.get("expected_decision") or "NONE")
    expected_subject = str(case.get("expected_subject") or "NONE")
    accepted = set(case.get("accepted_skill_ids") or [])
    selected = set(route.get("selected_skill_ids") or [])
    subject_candidates = {
        str(item.get("id"))
        for item in route.get("subject_candidates") or []
        if isinstance(item, dict)
    }
    decision_ok = route.get("decision") == expected_decision
    subject_ok = (
        expected_decision == "NONE"
        and route.get("subject_id") == "NONE"
        or expected_decision == "INJECT"
        and route.get("subject_id") == expected_subject
    )
    skill_ok = expected_decision == "NONE" or bool(accepted.intersection(selected))
    recall_ok = expected_decision == "NONE" or expected_subject in subject_candidates
    return {
        "id": case.get("id"),
        "expected_decision": expected_decision,
        "expected_subject": expected_subject,
        "decision": route.get("decision"),
        "routed_subject": route.get("subject_id"),
        "selected_skill_ids": route.get("selected_skill_ids") or [],
        "subject_candidates": sorted(subject_candidates),
        "confidence": route.get("confidence"),
        "decision_ok": decision_ok,
        "subject_ok": subject_ok,
        "skill_ok": skill_ok,
        "recall_at_3_ok": recall_ok,
        "harmful_false_positive": expected_decision == "NONE" and bool(selected),
        "reason": route.get("reason"),
    }


def evaluate(cases_path: Path = CASES_PATH) -> dict[str, Any]:
    fixture = json.loads(cases_path.read_text(encoding="utf-8"))
    cases = list(fixture.get("cases") or [])
    metadata_cases = list(fixture.get("metadata_cases") or [])
    records = [_evaluate_case(case) for case in cases]
    metadata_records = [_evaluate_case(case) for case in metadata_cases]
    positives = [item for item in records if item["expected_decision"] == "INJECT"]
    none_cases = [item for item in records if item["expected_decision"] == "NONE"]
    metrics = {
        "case_count": len(records),
        "positive_count": len(positives),
        "none_count": len(none_cases),
        "none_fraction": round(len(none_cases) / max(1, len(records)), 4),
        "decision_accuracy": round(
            sum(item["decision_ok"] for item in records) / max(1, len(records)), 4
        ),
        "exact_subject_routing_accuracy": round(
            sum(item["subject_ok"] for item in positives) / max(1, len(positives)), 4
        ),
        "exact_skill_routing_accuracy": round(
            sum(item["skill_ok"] for item in positives) / max(1, len(positives)), 4
        ),
        "subject_recall_at_3": round(
            sum(item["recall_at_3_ok"] for item in positives) / max(1, len(positives)), 4
        ),
        "none_abstention_accuracy": round(
            sum(item["decision_ok"] and not item["selected_skill_ids"] for item in none_cases)
            / max(1, len(none_cases)),
            4,
        ),
        "harmful_misrouting_rate": round(
            sum(item["harmful_false_positive"] for item in records) / max(1, len(records)),
            4,
        ),
        "metadata_route_accuracy": round(
            sum(item["decision_ok"] and item["subject_ok"] for item in metadata_records)
            / max(1, len(metadata_records)),
            4,
        ),
    }
    thresholds = {
        "decision_accuracy": 0.85,
        "exact_subject_routing_accuracy": 0.85,
        "exact_skill_routing_accuracy": 0.85,
        "subject_recall_at_3": 0.95,
        "none_abstention_accuracy": 0.90,
        "harmful_misrouting_rate_max": 0.05,
        "metadata_route_accuracy": 0.90,
    }
    threshold_results = {
        "decision_accuracy": metrics["decision_accuracy"] >= thresholds["decision_accuracy"],
        "exact_subject_routing_accuracy": metrics["exact_subject_routing_accuracy"] >= thresholds["exact_subject_routing_accuracy"],
        "exact_skill_routing_accuracy": metrics["exact_skill_routing_accuracy"] >= thresholds["exact_skill_routing_accuracy"],
        "subject_recall_at_3": metrics["subject_recall_at_3"] >= thresholds["subject_recall_at_3"],
        "none_abstention_accuracy": metrics["none_abstention_accuracy"] >= thresholds["none_abstention_accuracy"],
        "harmful_misrouting_rate": metrics["harmful_misrouting_rate"] <= thresholds["harmful_misrouting_rate_max"],
        "metadata_route_accuracy": metrics["metadata_route_accuracy"] >= thresholds["metadata_route_accuracy"],
    }
    return {
        **metrics,
        "thresholds": thresholds,
        "threshold_results": threshold_results,
        "passed": all(threshold_results.values()),
        "records": records,
        "metadata_records": metadata_records,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, default=CASES_PATH)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = evaluate(args.cases)
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    print(payload)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
