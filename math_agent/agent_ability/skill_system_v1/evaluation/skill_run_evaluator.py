"""Strict paired A/B evaluator for the optional Skill layer.

The report is deliberately fail-closed. Offline routing and Skill-content
checks are necessary but cannot establish that a Skill helped Intern solve a
problem. End-to-end release evidence requires paired real runs, identical
inputs and budgets, complete process traces, and a positive routed gain on
covered rows.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any, Iterable

from experiment.solver_pass1_report import normalize_answer


END_TO_END_THRESHOLDS: dict[str, tuple[str, float]] = {
    "route_contract_validity": ("==", 1.0),
    "route_precision_on_covered_manifest": (">=", 0.85),
    "skill_recall_at_3": (">=", 0.95),
    "none_accuracy": (">=", 0.90),
    "harmful_misrouting_rate": ("<=", 0.05),
    "routed_accuracy_not_below_baseline": (">=", 0.0),
    "covered_routing_gain": (">", 0.0),
    "process_observability_rate": ("==", 1.0),
    "answer_evidence_rate": ("==", 1.0),
}

STRICT_RELEASE_THRESHOLDS: dict[str, tuple[str, float]] = {
    "route_top1_accuracy": (">=", 0.80),
    "skill_type_routing_accuracy": (">=", 0.85),
    "none_accuracy": (">=", 0.80),
    "harmful_misrouting_rate": ("<=", 0.10),
    "knowledge_gain": (">=", 0.03),
    "method_gain": (">=", 0.02),
    "hidden_gain": (">", 0.0),
    "skill_harm_rate": ("<=", 0.10),
    "dev_hidden_gap": ("<=", 0.10),
}


def _rows(path: Path) -> dict[int, dict[str, Any]]:
    result: dict[int, dict[str, Any]] = {}
    if path.is_dir():
        paths = sorted(
            item for item in path.glob("*.json") if item.stem.isdigit()
        )
        for item_path in paths:
            row = json.loads(item_path.read_text(encoding="utf-8"))
            if not isinstance(row, dict) or row.get("idx") is None:
                raise ValueError(f"invalid result object at {item_path}")
            idx = int(row["idx"])
            if idx in result:
                raise ValueError(f"duplicate idx={idx} in {path}")
            result[idx] = row
        return result
    with path.open(encoding="utf-8-sig") as handle:
        payload = handle.read()
    try:
        whole = json.loads(payload)
    except json.JSONDecodeError:
        whole = None
    if isinstance(whole, dict) and whole.get("idx") is not None:
        return {int(whole["idx"]): whole}
    for line_number, raw in enumerate(payload.splitlines(), 1):
        if not raw.strip():
            continue
        row = json.loads(raw)
        if not isinstance(row, dict) or row.get("idx") is None:
            raise ValueError(f"invalid result row at {path}:{line_number}")
        idx = int(row["idx"])
        if idx in result:
            raise ValueError(f"duplicate idx={idx} in {path}")
        result[idx] = row
    return result


def _read_jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with path.open(encoding="utf-8-sig") as handle:
        for raw in handle:
            if raw.strip():
                yield json.loads(raw)


def _answer_map(path: Path | None) -> dict[int, str]:
    if path is None:
        return {}
    return {
        int(row["idx"]): str(row.get("answer") or row.get("ground_truth") or "")
        for row in _read_jsonl(path)
        if isinstance(row, dict) and row.get("idx") is not None
    }


def _extract_answer(text: Any) -> str:
    value = str(text or "").strip()
    tagged = list(re.finditer(r"<answer>\s*(.*?)\s*</answer>", value, re.I | re.S))
    if tagged:
        return tagged[-1].group(1).strip()
    boxed = list(re.finditer(r"\\boxed\s*\{([^{}]*)\}", value, re.I | re.S))
    if boxed:
        return boxed[-1].group(1).strip()
    return value


def _numeric_value(text: str) -> float | None:
    """Accept only simple exact numeric equivalents, never arbitrary code."""

    value = normalize_answer(text).replace(",", "")
    latex_fraction = re.fullmatch(
        r"\\(?:d?frac)\{([+-]?\d+(?:\.\d+)?)\}\{([+-]?\d+(?:\.\d+)?)\}",
        value,
    )
    if latex_fraction:
        denominator = float(latex_fraction.group(2))
        return None if denominator == 0 else float(latex_fraction.group(1)) / denominator
    fraction = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)/([+-]?\d+(?:\.\d+)?)", value)
    if fraction:
        denominator = float(fraction.group(2))
        return None if denominator == 0 else float(fraction.group(1)) / denominator
    if re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?", value):
        try:
            parsed = float(value)
        except ValueError:
            return None
        return parsed if math.isfinite(parsed) else None
    return None


def _answer_equivalent(observed: Any, expected: Any) -> bool:
    observed_text = _extract_answer(observed)
    expected_text = _extract_answer(expected)
    if not observed_text or observed_text.upper() in {"UNKNOWN", "NONE", "N/A"}:
        return False
    if normalize_answer(observed_text) == normalize_answer(expected_text):
        return True
    observed_number = _numeric_value(observed_text)
    expected_number = _numeric_value(expected_text)
    return (
        observed_number is not None
        and expected_number is not None
        and math.isclose(observed_number, expected_number, rel_tol=0.0, abs_tol=1e-12)
    )


def _route_errors(route: Any) -> list[str]:
    if not isinstance(route, dict):
        return ["missing_route"]
    errors: list[str] = []
    if route.get("version") != "2.1":
        errors.append("route_version")
    if route.get("decision") not in {"INJECT", "NONE"}:
        errors.append("route_decision")
    if route.get("skill_type") not in {"KNOWLEDGE", "METHOD", "NONE"}:
        errors.append("skill_type")
    if route.get("question_type_category") not in {
        "choice",
        "judgement",
        "fill_blank",
        "complex_determined",
    }:
        errors.append("question_type_category")
    selected = route.get("selected_skill_ids")
    if not isinstance(selected, list) or any(not isinstance(item, str) for item in selected):
        errors.append("selected_skill_ids")
    if route.get("decision") == "NONE":
        if selected:
            errors.append("none_with_selected_skills")
        if route.get("primary_skill") != "NONE":
            errors.append("none_primary_skill")
        if route.get("skill_type") != "NONE":
            errors.append("none_skill_type")
        if route.get("context") != "":
            errors.append("none_with_context")
    if route.get("decision") == "INJECT":
        if not selected:
            errors.append("inject_without_selected_skills")
        if route.get("subject_id") in {None, "", "NONE"}:
            errors.append("inject_without_subject")
        if not str(route.get("context") or "").strip():
            errors.append("inject_without_context")
        if route.get("skill_type") not in {"KNOWLEDGE", "METHOD"}:
            errors.append("inject_skill_type")
    return sorted(set(errors))


def _result_correct(row: dict[str, Any], expected: str | None) -> bool | None:
    if isinstance(row.get("correct"), bool):
        return bool(row["correct"])
    if expected is None:
        return None
    status = str(row.get("status") or "").lower()
    if status not in {"success", "submitted"}:
        return False
    return _answer_equivalent(row.get("final_response"), expected)


def _process_observable(row: dict[str, Any]) -> bool:
    required = (
        "status",
        "rounds",
        "trace",
        "skill_route",
        "macro_state",
        "macro_metrics",
    )
    if not all(field in row for field in required):
        return False
    if not isinstance(row.get("trace"), list) or not row.get("trace"):
        return False
    if not isinstance(row.get("skill_route"), dict):
        return False
    if not isinstance(row.get("macro_state"), dict):
        return False
    if not isinstance(row.get("macro_metrics"), dict):
        return False
    return True


def _answer_evidence(row: dict[str, Any], expected: str | None) -> bool:
    if expected is None:
        return False
    if "correct" in row and not isinstance(row.get("correct"), bool):
        return False
    status = str(row.get("status") or "").lower()
    if status in {"error", "incomplete", "deferred"}:
        return str(row.get("final_response") or "") in {"", "UNKNOWN"}
    return isinstance(row.get("final_response"), str)


def _safe_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _metadata_check(
    metadata_path: Path | None,
    problems_path: Path | None = None,
) -> tuple[bool, list[str], dict[str, Any]]:
    if metadata_path is None or not metadata_path.is_file():
        return False, ["missing_pair_manifest"], {}
    payload = json.loads(metadata_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    if not isinstance(payload, dict):
        return False, ["pair_manifest_not_object"], {}
    required = (
        "input_sha256",
        "baseline",
        "routed",
        "same_input",
        "same_model",
        "same_budgets",
    )
    errors.extend(field for field in required if field not in payload)
    if payload.get("same_input") is not True:
        errors.append("input_not_identical")
    if payload.get("same_model") is not True:
        errors.append("model_not_identical")
    if payload.get("same_budgets") is not True:
        errors.append("budgets_not_identical")
    baseline = payload.get("baseline")
    routed = payload.get("routed")
    if not isinstance(baseline, dict) or baseline.get("skill_routing_enabled") is not False:
        errors.append("baseline_not_disabled")
    if not isinstance(routed, dict) or routed.get("skill_routing_enabled") is not True:
        errors.append("routed_not_enabled")
    if problems_path is not None and problems_path.is_file():
        if payload.get("input_sha256") != _safe_hash(problems_path):
            errors.append("input_hash_mismatch")
    return not errors, sorted(set(errors)), payload


def _gate(value: float | None, operation: str, threshold: float) -> bool:
    if value is None:
        return False
    if operation == "==":
        return value == threshold
    if operation == ">=":
        return value >= threshold
    if operation == ">":
        return value > threshold
    if operation == "<=":
        return value <= threshold
    raise ValueError(operation)


def evaluate(
    manifest_path: Path,
    baseline_path: Path,
    routed_path: Path,
    *,
    answers_path: Path | None = None,
    problems_path: Path | None = None,
    pair_manifest_path: Path | None = None,
) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    baseline = _rows(baseline_path)
    routed = _rows(routed_path)
    answers = _answer_map(answers_path)
    subjects = list(manifest.get("rows") or manifest.get("subjects") or [])
    strict_release_gate = bool(manifest.get("strict_release_gate"))
    covered = [item for item in subjects if item.get("status") == "covered"]
    gaps = [item for item in subjects if item.get("status") != "covered"]
    route_correct = 0
    route_recall = 0
    none_correct = 0
    harmful = 0
    base_correct = 0
    routed_correct = 0
    covered_base_correct = 0
    covered_routed_correct = 0
    paired = 0
    observable = 0
    answer_evidence = 0
    route_subject_correct = 0
    route_type_correct = 0
    typed_rows = 0
    selected_rows = 0
    split_stats: dict[str, dict[str, int]] = {}
    type_stats: dict[str, dict[str, int]] = {}
    records: list[dict[str, Any]] = []
    for item in subjects:
        idx = int(item["idx"])
        base = baseline.get(idx, {})
        result = routed.get(idx, {})
        route = result.get("skill_route")
        route_errors = _route_errors(route)
        selected = set(route.get("selected_skill_ids") or []) if isinstance(route, dict) else set()
        accepted = set(item.get("accepted_skill_ids") or [])
        expected_type = str(item.get("skill_type") or "")
        split = str(item.get("split") or "dev").casefold()
        split_stat = split_stats.setdefault(split, {"count": 0, "baseline": 0, "routed": 0})
        split_stat["count"] += 1
        type_stat = type_stats.setdefault(expected_type, {"count": 0, "baseline": 0, "routed": 0}) if expected_type in {"KNOWLEDGE", "METHOD"} else None
        if type_stat is not None:
            type_stat["count"] += 1
        expected = answers.get(idx) if answers else None
        base_ok = _result_correct(base, expected)
        routed_ok = _result_correct(result, expected)
        is_paired = idx in baseline and idx in routed
        paired += int(is_paired)
        base_correct += int(base_ok is True)
        routed_correct += int(routed_ok is True)
        split_stat["baseline"] += int(base_ok is True)
        split_stat["routed"] += int(routed_ok is True)
        if type_stat is not None:
            type_stat["baseline"] += int(base_ok is True)
            type_stat["routed"] += int(routed_ok is True)
        subject_ok: bool | None = None
        type_ok: bool | None = None
        if item.get("status") == "covered":
            route_ok = bool(accepted.intersection(selected)) and isinstance(route, dict) and route.get("decision") == "INJECT"
            candidate_ids = set(route.get("candidate_skill_ids") or []) if isinstance(route, dict) else set()
            recall_ok = bool(accepted.intersection(candidate_ids))
            route_correct += int(route_ok)
            route_recall += int(recall_ok)
            subject_ok = isinstance(route, dict) and route.get("subject_id") == item.get("subject_id") and route.get("decision") == "INJECT"
            route_subject_correct += int(subject_ok)
            type_ok = not expected_type or (isinstance(route, dict) and route.get("skill_type") == expected_type)
            typed_rows += int(bool(expected_type))
            route_type_correct += int(type_ok and bool(expected_type))
            covered_base_correct += int(base_ok is True)
            covered_routed_correct += int(routed_ok is True)
        else:
            route_ok = isinstance(route, dict) and route.get("decision") == "NONE" and not selected
            recall_ok = True
            none_correct += int(route_ok)
        selected_rows += int(bool(selected))
        harmful += int(base_ok is True and routed_ok is False and bool(selected))
        observed = _process_observable(result) and _process_observable(base)
        observable += int(observed)
        evidence_ok = _answer_evidence(base, expected) and _answer_evidence(result, expected)
        answer_evidence += int(evidence_ok)
        records.append(
            {
                "idx": idx,
                "subject_id": item.get("subject_id"),
                "status": item.get("status"),
                "paired": is_paired,
                "route_ok": route_ok,
                "route_subject_ok": subject_ok,
                "route_type_ok": type_ok if item.get("status") == "covered" else None,
                "split": split,
                "expected_skill_type": expected_type or None,
                "skill_recall_at_3_ok": recall_ok,
                "route_errors": route_errors,
                "baseline_correct": base_ok,
                "routed_correct": routed_ok,
                "baseline_status": base.get("status"),
                "routed_status": result.get("status"),
                "process_observable": observed,
                "answer_evidence": evidence_ok,
                "selected_skill_ids": sorted(selected),
            }
        )

    denominator = len(subjects)
    covered_present = sum(int(int(item["idx"]) in routed) for item in covered)
    gap_present = sum(int(int(item["idx"]) in routed) for item in gaps)
    metadata_ok, metadata_errors, metadata = _metadata_check(
        pair_manifest_path,
        problems_path,
    )
    source_path_expected = Path(str(manifest.get("source_path_expected") or "")) if manifest.get("source_path_expected") else None
    source_path_expected_present = bool(source_path_expected and source_path_expected.is_file())
    answers_path_expected = Path(str(manifest.get("source_answers_expected") or "")) if manifest.get("source_answers_expected") else None
    answers_path_expected_present = bool(answers_path_expected and answers_path_expected.is_file())
    input_completeness = {
        "covered_rows_present": covered_present == len(covered),
        "coverage_gap_rows_present": gap_present == len(gaps),
        "baseline_rows_present": all(int(item["idx"]) in baseline for item in subjects),
        "routed_rows_present": all(int(item["idx"]) in routed for item in subjects),
        "answers_present": bool(answers) and all(int(item["idx"]) in answers for item in subjects),
        "problem_file_present": problems_path is None or problems_path.is_file(),
        "source_path_expected_present": source_path_expected_present if strict_release_gate else True,
        "source_answers_expected_present": answers_path_expected_present if strict_release_gate else True,
    }
    correctness_available = bool(answers) or any("correct" in row for row in baseline.values())
    def _split_gain(split: str) -> float | None:
        stat = split_stats.get(split)
        if not correctness_available or not stat or not stat["count"]:
            return None
        return round((stat["routed"] - stat["baseline"]) / stat["count"], 4)

    def _type_gain(skill_type: str) -> float | None:
        stat = type_stats.get(skill_type)
        if not correctness_available or not stat or not stat["count"]:
            return None
        return round((stat["routed"] - stat["baseline"]) / stat["count"], 4)

    dev_gain = _split_gain("dev")
    hidden_gain = _split_gain("hidden")
    dev_hidden_gap = (
        round(abs(dev_gain - hidden_gain), 4)
        if dev_gain is not None and hidden_gain is not None
        else None
    )
    metrics: dict[str, float | None] = {
        "manifest_count": float(len(subjects)),
        "covered_count": float(len(covered)),
        "coverage_gap_count": float(len(gaps)),
        "paired_count": float(paired),
        "route_contract_validity": round(sum(not record["route_errors"] for record in records) / max(1, denominator), 4),
        "route_precision_on_covered_manifest": round(route_correct / max(1, covered_present), 4),
        "skill_recall_at_3": round(route_recall / max(1, covered_present), 4),
        "route_top1_accuracy": round(route_subject_correct / max(1, covered_present), 4),
        "skill_type_routing_accuracy": round(route_type_correct / max(1, typed_rows), 4) if typed_rows else None,
        "none_accuracy": round(none_correct / max(1, gap_present), 4),
        "harmful_misrouting_rate": round(harmful / max(1, denominator), 4),
        "skill_harm_rate": round(harmful / max(1, selected_rows), 4),
        "baseline_accuracy": round(base_correct / max(1, denominator), 4) if correctness_available else None,
        "routed_accuracy": round(routed_correct / max(1, denominator), 4) if correctness_available else None,
        "covered_baseline_accuracy": round(covered_base_correct / max(1, covered_present), 4) if correctness_available else None,
        "covered_routed_accuracy": round(covered_routed_correct / max(1, covered_present), 4) if correctness_available else None,
        "routed_accuracy_not_below_baseline": round((routed_correct - base_correct) / max(1, denominator), 4) if correctness_available else None,
        "covered_routing_gain": round((covered_routed_correct - covered_base_correct) / max(1, covered_present), 4) if correctness_available else None,
        "knowledge_gain": _type_gain("KNOWLEDGE"),
        "method_gain": _type_gain("METHOD"),
        "hidden_gain": hidden_gain,
        "dev_hidden_gap": dev_hidden_gap,
        "process_observability_rate": round(observable / max(1, denominator), 4),
        "answer_evidence_rate": round(answer_evidence / max(1, denominator), 4) if answers else None,
    }
    threshold_definitions = dict(END_TO_END_THRESHOLDS)
    if strict_release_gate:
        threshold_definitions.update(STRICT_RELEASE_THRESHOLDS)
    threshold_results = {
        name: _gate(metrics.get(name), operation, threshold)
        for name, (operation, threshold) in threshold_definitions.items()
    }
    threshold_results["paired_input_integrity"] = bool(metadata_ok and all(input_completeness.values()) and paired == len(subjects))
    result = {
        **metrics,
        "thresholds": {
            name: {"operation": operation, "value": threshold}
            for name, (operation, threshold) in END_TO_END_THRESHOLDS.items()
        },
        "threshold_results": threshold_results,
        "input_completeness": input_completeness,
        "pair_manifest": {
            "provided": pair_manifest_path is not None,
            "valid": metadata_ok,
            "errors": metadata_errors,
            "input_sha256": metadata.get("input_sha256"),
            "source_path_expected": str(source_path_expected) if source_path_expected else None,
            "source_path_expected_present": source_path_expected_present,
            "source_answers_expected": str(answers_path_expected) if answers_path_expected else None,
            "source_answers_expected_present": answers_path_expected_present,
        },
        "passed_input_integrity": bool(threshold_results["paired_input_integrity"] and metrics["route_contract_validity"] == 1.0),
        "records": records,
        "strict_release_gate": strict_release_gate,
        "split_stats": split_stats,
        "type_stats": type_stats,
        "release_ready": bool(records and all(threshold_results.values()) and all(input_completeness.values())),
        "warning": (
            "End-to-end gain is valid only for paired real Intern runs with identical "
            "model, budgets, question order, and answer-equivalence policy."
        ),
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--routed", type=Path, required=True)
    parser.add_argument("--answers", type=Path)
    parser.add_argument("--problems", type=Path)
    parser.add_argument("--pair-manifest", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = evaluate(
        args.manifest,
        args.baseline,
        args.routed,
        answers_path=args.answers,
        problems_path=args.problems,
        pair_manifest_path=args.pair_manifest,
    )
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    print(payload)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
    return 0 if report["release_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
