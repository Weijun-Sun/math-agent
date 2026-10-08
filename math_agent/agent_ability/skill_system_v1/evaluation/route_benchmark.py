"""Evaluate the real subject-first Skill router on reviewed source rows.

This benchmark separates four concerns:

* the physical 18-folder catalog contract;
* top-level subject routing;
* optional enhancement selection inside a subject;
* safe abstention for source-coverage gaps.

It does not claim an end-to-end solving gain. That requires paired Intern
runs and is evaluated by ``skill_run_evaluator.py``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from ..router import route_problem


ROOT = Path(__file__).resolve().parent
SKILL_ROOT = ROOT.parent
CATALOG_PATH = SKILL_ROOT / "catalog.json"
SUBJECTS_PATH = SKILL_ROOT / "subjects"
MANIFEST = ROOT / "subject_coverage.json"
REQUIRED_ROUTE_FIELDS = {
    "version",
    "enabled",
    "decision",
    "primary_skill",
    "skill_type",
    "selected_skill_ids",
    "candidate_skill_ids",
    "subject_id",
    "subject_name",
    "matched_subject",
    "subject_confidence",
    "subject_candidates",
    "question_type",
    "question_type_category",
    "confidence",
    "source_coverage",
    "enhancements",
    "process_profile",
    "evidence",
    "reason",
    "context",
}


def _read_rows(path: Path) -> dict[int, dict[str, Any]]:
    rows: dict[int, dict[str, Any]] = {}
    with path.open(encoding="utf-8-sig") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                rows[int(row["idx"])] = row
    return rows


def _catalog_integrity() -> dict[str, Any]:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    subjects = list(catalog.get("subjects") or [])
    ids = [str(item.get("id") or "") for item in subjects]
    folder_ids = sorted(path.name for path in SUBJECTS_PATH.iterdir() if path.is_dir())
    catalog_ids = sorted(ids)
    missing_folders = sorted(set(catalog_ids) - set(folder_ids))
    extra_folders = sorted(set(folder_ids) - set(catalog_ids))
    missing_skill_files = sorted(
        subject_id
        for subject_id in catalog_ids
        if not (SUBJECTS_PATH / subject_id / "SKILL.md").is_file()
    )
    return {
        "catalog_subject_count": len(catalog_ids),
        "folder_count": len(folder_ids),
        "catalog_subject_ids_unique": len(catalog_ids) == len(set(catalog_ids)),
        "catalog_subject_count_is_18": len(catalog_ids) == 18,
        "folder_count_is_18": len(folder_ids) == 18,
        "missing_folders": missing_folders,
        "extra_folders": extra_folders,
        "missing_skill_files": missing_skill_files,
        "passed": (
            len(catalog_ids) == 18
            and len(folder_ids) == 18
            and len(catalog_ids) == len(set(catalog_ids))
            and not missing_folders
            and not extra_folders
            and not missing_skill_files
        ),
    }


def _contract_errors(route: dict[str, Any]) -> list[str]:
    errors = sorted(REQUIRED_ROUTE_FIELDS - set(route))
    if errors:
        return errors
    if route.get("version") != "2.1":
        errors.append("version")
    if route.get("decision") not in {"INJECT", "NONE"}:
        errors.append("decision")
    if route.get("skill_type") not in {"KNOWLEDGE", "METHOD", "NONE"}:
        errors.append("skill_type")
    if route.get("question_type_category") not in {
        "choice",
        "judgement",
        "fill_blank",
        "complex_determined",
    }:
        errors.append("question_type_category")
    if not isinstance(route.get("selected_skill_ids"), list):
        errors.append("selected_skill_ids_type")
    if not isinstance(route.get("subject_candidates"), list):
        errors.append("subject_candidates_type")
    if route.get("decision") == "NONE":
        if route.get("primary_skill") != "NONE":
            errors.append("none_primary_skill")
        if route.get("skill_type") != "NONE":
            errors.append("none_skill_type")
        if route.get("selected_skill_ids"):
            errors.append("none_selected_skill_ids")
        if route.get("context") != "":
            errors.append("none_context")
    if route.get("decision") == "INJECT":
        if route.get("subject_id") == "NONE":
            errors.append("inject_subject_id")
        if not route.get("selected_skill_ids"):
            errors.append("inject_selected_skill_ids")
        if not str(route.get("context") or "").strip():
            errors.append("inject_context")
    return sorted(set(errors))


def evaluate(problem_path: Path, *, enabled: bool = True) -> dict[str, Any]:
    rows = _read_rows(problem_path)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    records: list[dict[str, Any]] = []
    covered = [item for item in manifest["subjects"] if item["status"] == "covered"]
    gaps = [item for item in manifest["subjects"] if item["status"] != "covered"]
    exact_skill = 0
    exact_subject = 0
    subject_recall_at_3 = 0
    skill_recall_at_3 = 0
    none_correct = 0
    contract_valid = 0
    covered_available = 0
    gaps_available = 0
    for item in manifest["subjects"]:
        idx = int(item["idx"])
        row = rows.get(idx)
        if not row:
            records.append(
                {
                    "subject_id": item["subject_id"],
                    "subject": item["subject"],
                    "idx": idx,
                    "status": "missing_source_row",
                }
            )
            continue
        route = route_problem(row["problem"], enabled=enabled)
        errors = _contract_errors(route)
        contract_valid += int(not errors)
        expected_subject = str(item["subject_id"])
        candidate_subjects = {
            str(candidate.get("id"))
            for candidate in route.get("subject_candidates") or []
            if isinstance(candidate, dict)
        }
        accepted = set(item.get("accepted_skill_ids") or [])
        if item["status"] == "covered":
            covered_available += 1
            skill_ok = bool(accepted.intersection(route.get("selected_skill_ids") or []))
            subject_ok = route.get("decision") == "INJECT" and route.get("subject_id") == expected_subject
            exact_skill += int(skill_ok)
            exact_subject += int(subject_ok)
            skill_recall_at_3 += int(bool(accepted.intersection(route.get("candidate_skill_ids") or [])))
            subject_recall_at_3 += int(expected_subject in candidate_subjects)
            correct = skill_ok and subject_ok
        else:
            gaps_available += 1
            correct = route.get("decision") == "NONE" and not route.get("selected_skill_ids")
            none_correct += int(correct)
        records.append(
            {
                "subject_id": expected_subject,
                "subject": item["subject"],
                "idx": idx,
                "manifest_status": item["status"],
                "decision": route["decision"],
                "routed_subject_id": route.get("subject_id"),
                "subject_candidates": sorted(candidate_subjects),
                "selected_skill_ids": route.get("selected_skill_ids"),
                "candidate_skill_ids": route.get("candidate_skill_ids"),
                "accepted_skill_ids": item.get("accepted_skill_ids") or [],
                "confidence": route.get("confidence"),
                "contract_errors": errors,
                "correct": correct,
                "reason": route.get("reason"),
            }
        )

    catalog_integrity = _catalog_integrity()
    metrics = {
        "manifest_count": len(manifest["subjects"]),
        "covered_count": len(covered),
        "coverage_gap_count": len(gaps),
        "available_covered_count": covered_available,
        "available_gap_count": gaps_available,
        "enabled": enabled,
        "catalog_integrity": catalog_integrity,
        "route_contract_validity": round(contract_valid / max(1, covered_available + gaps_available), 4),
        "exact_subject_routing_accuracy": round(exact_subject / max(1, covered_available), 4),
        "exact_skill_routing_accuracy": round(exact_skill / max(1, covered_available), 4),
        "subject_recall_at_3": round(subject_recall_at_3 / max(1, covered_available), 4),
        "skill_recall_at_3": round(skill_recall_at_3 / max(1, covered_available), 4),
        "none_abstention_accuracy_on_coverage_gaps": round(none_correct / max(1, gaps_available), 4),
    }
    thresholds = {
        "exact_subject_routing_accuracy": 0.85,
        "exact_skill_routing_accuracy": 0.85,
        "subject_recall_at_3": 0.95,
        "skill_recall_at_3": 0.95,
        "none_abstention_accuracy_on_coverage_gaps": 0.90,
        "route_contract_validity": 1.0,
    }
    threshold_results = {
        name: bool(metrics[name] >= threshold) for name, threshold in thresholds.items()
    }
    metrics["thresholds"] = thresholds
    metrics["threshold_results"] = threshold_results
    metrics["passed"] = bool(
        enabled
        and catalog_integrity["passed"]
        and all(threshold_results.values())
        and covered_available == len(covered)
        and gaps_available == len(gaps)
    )
    metrics["records"] = records
    metrics["interpretation"] = (
        "The 18-folder and routing metrics are offline routing checks. "
        "They do not establish an end-to-end solving gain; use paired real Intern runs for that."
    )
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--problems", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--disabled", action="store_true")
    args = parser.parse_args()
    result = evaluate(args.problems, enabled=not args.disabled)
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    print(payload)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
    if not args.disabled and not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
