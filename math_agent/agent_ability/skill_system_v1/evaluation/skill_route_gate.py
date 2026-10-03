"""Evaluate Skill routing through the real router on dev and hidden cases.

The fixture contains accepted Skill sets, never an instruction to inject a
particular Skill.  Every record is passed through ``route_problem`` so a
perfect score cannot be obtained by bypassing routing.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from ..router import route_problem


ROOT = Path(__file__).resolve().parent
DEV_CASES = ROOT / "routing_cases.json"
HIDDEN_CASES = ROOT / "routing_hidden_cases.json"
EXPECTED_SOURCE = Path(r"E:\挑战杯实验\problems\_new\.jsonl")


def _load_cases(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    cases = list(payload.get("cases") or [])
    if not cases:
        raise ValueError(f"no cases in {path}")
    return cases


def _expected_skill_type(case: dict[str, Any]) -> str:
    explicit = str(case.get("expected_skill_type") or "").upper()
    if explicit in {"KNOWLEDGE", "METHOD", "NONE"}:
        return explicit
    accepted = [str(item) for item in case.get("accepted_skill_ids") or []]
    if any(item.startswith("method.") for item in accepted):
        return "METHOD"
    if any(item.startswith("knowledge.") for item in accepted):
        return "KNOWLEDGE"
    return "NONE"


def _record(case: dict[str, Any]) -> dict[str, Any]:
    route = route_problem(
        str(case.get("text") or ""),
        case.get("metadata") if isinstance(case.get("metadata"), dict) else None,
    )
    expected_decision = str(case.get("expected_decision") or "NONE")
    expected_subject = str(case.get("expected_subject") or "NONE")
    expected_type = _expected_skill_type(case)
    accepted = set(str(item) for item in case.get("accepted_skill_ids") or [])
    selected = set(str(item) for item in route.get("selected_skill_ids") or [])
    candidate_ids = set(str(item) for item in route.get("candidate_skill_ids") or [])
    candidate_subjects = {
        str(item.get("id"))
        for item in route.get("subject_candidates") or []
        if isinstance(item, dict)
    }
    positive = expected_decision == "INJECT"
    none_ok = expected_decision == "NONE" and route.get("decision") == "NONE" and not selected
    return {
        "id": case.get("id"),
        "family_id": case.get("family_id") or case.get("id"),
        "expected_decision": expected_decision,
        "expected_subject": expected_subject,
        "expected_skill_type": expected_type,
        "decision": route.get("decision"),
        "routed_subject": route.get("subject_id"),
        "routed_skill_type": route.get("skill_type"),
        "selected_skill_ids": sorted(selected),
        "candidate_skill_ids": route.get("candidate_skill_ids") or [],
        "decision_ok": route.get("decision") == expected_decision if positive else none_ok,
        "subject_ok": positive and route.get("subject_id") == expected_subject,
        "skill_ok": positive and bool(accepted.intersection(selected)),
        "skill_recall_at_3_ok": positive and bool(accepted.intersection(candidate_ids)),
        "subject_recall_at_3_ok": positive and expected_subject in candidate_subjects,
        "skill_type_ok": route.get("skill_type") == expected_type,
        "harmful_false_positive": expected_decision == "NONE" and bool(selected),
        "route_reason": route.get("reason"),
    }


def _metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    positives = [item for item in records if item["expected_decision"] == "INJECT"]
    none_cases = [item for item in records if item["expected_decision"] == "NONE"]
    typed = [item for item in positives if item["expected_skill_type"] in {"KNOWLEDGE", "METHOD"}]
    return {
        "case_count": len(records),
        "positive_count": len(positives),
        "none_count": len(none_cases),
        "none_fraction": round(len(none_cases) / max(1, len(records)), 4),
        "decision_accuracy": round(sum(item["decision_ok"] for item in records) / max(1, len(records)), 4),
        "top1_subject_accuracy": round(sum(item["subject_ok"] for item in positives) / max(1, len(positives)), 4),
        "recall_at_3": round(sum(item["skill_recall_at_3_ok"] for item in positives) / max(1, len(positives)), 4),
        "subject_recall_at_3": round(sum(item["subject_recall_at_3_ok"] for item in positives) / max(1, len(positives)), 4),
        "skill_type_accuracy": round(sum(item["skill_type_ok"] for item in typed) / max(1, len(typed)), 4),
        "none_accuracy": round(sum(item["decision_ok"] for item in none_cases) / max(1, len(none_cases)), 4),
        "harmful_misrouting_rate": round(sum(item["harmful_false_positive"] for item in records) / max(1, len(records)), 4),
    }


def evaluate(
    dev_path: Path = DEV_CASES,
    hidden_path: Path = HIDDEN_CASES,
    *,
    expected_source: Path = EXPECTED_SOURCE,
) -> dict[str, Any]:
    dev_records = [_record(case) for case in _load_cases(dev_path)]
    hidden_records = [_record(case) for case in _load_cases(hidden_path)]
    all_records = dev_records + hidden_records
    families = [str(item["family_id"]) for item in all_records]
    duplicate_families = sorted({family for family in families if families.count(family) > 1})
    dev = _metrics(dev_records)
    hidden = _metrics(hidden_records)
    thresholds = {
        "top1_subject_accuracy": 0.80,
        "recall_at_3": 0.90,
        "skill_type_accuracy": 0.85,
        "none_accuracy": 0.80,
        "harmful_misrouting_rate_max": 0.10,
    }

    def passed(metrics: dict[str, Any]) -> dict[str, bool]:
        return {
            "top1_subject_accuracy": metrics["top1_subject_accuracy"] >= thresholds["top1_subject_accuracy"],
            "recall_at_3": metrics["recall_at_3"] >= thresholds["recall_at_3"],
            "skill_type_accuracy": metrics["skill_type_accuracy"] >= thresholds["skill_type_accuracy"],
            "none_accuracy": metrics["none_accuracy"] >= thresholds["none_accuracy"],
            "harmful_misrouting_rate": metrics["harmful_misrouting_rate"] <= thresholds["harmful_misrouting_rate_max"],
        }

    dev_gates = passed(dev)
    hidden_gates = passed(hidden)
    route_metrics_passed = (
        not duplicate_families
        and all(dev_gates.values())
        and all(hidden_gates.values())
    )
    return {
        "dev": dev,
        "hidden": hidden,
        "thresholds": thresholds,
        "dev_threshold_results": dev_gates,
        "hidden_threshold_results": hidden_gates,
        "family_duplicates": duplicate_families,
        "source_path_expected": str(expected_source),
        "source_path_expected_present": expected_source.is_file(),
        "route_metrics_passed": route_metrics_passed,
        "passed": route_metrics_passed and expected_source.is_file(),
        "records": all_records,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dev", type=Path, default=DEV_CASES)
    parser.add_argument("--hidden", type=Path, default=HIDDEN_CASES)
    parser.add_argument("--expected-source", type=Path, default=EXPECTED_SOURCE)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = evaluate(args.dev, args.hidden, expected_source=args.expected_source)
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    print(payload)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
