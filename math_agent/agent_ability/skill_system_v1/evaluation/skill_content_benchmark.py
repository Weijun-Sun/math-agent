"""Static acceptance checks for the 18 subject Skill files.

These checks do not pretend to measure mathematical answer accuracy. They
guard the properties the external Skill layer can guarantee locally: correct
subject ownership, useful process guidance, knowledge/method boundaries, and
absence of answer leakage. End-to-end gain is measured only by paired Intern
runs.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
SUBJECTS = ROOT / "subjects"
CATALOG = ROOT / "catalog.json"
GROUND_TRUTH_CANDIDATES = [
    Path("E:/挑战杯实验/problems_new.jsonl"),
    ROOT.parents[3] / "problems_new.jsonl",
]
REQUIRED_HEADINGS = ("## Knowledge", "## Method", "## Problem Types", "## Process", "## Verification", "## Safety")
FORBIDDEN_LEAK_TERMS = (
    "ground_truth",
    "reference_answer",
    "answer_key",
    "candidate answer",
    "benchmark solution",
    "solution key",
)
SUBJECT_SIGNALS = {
    "abstract_algebra": ("structure", "subgroup", "operation", "invariant"),
    "advanced_courses": ("concrete subject", "broad", "routing"),
    "complex_analysis": ("complex", "analytic", "singular", "contour"),
    "differential_geometry": ("manifold", "coordinate", "geometric", "transformation"),
    "discrete_mathematics": ("distinct", "boundary", "finite", "representation"),
    "functional_analysis": ("space", "operator", "topology", "convergence"),
    "higher_algebra": ("matrix", "basis", "norm", "definition"),
    "linear_regression": ("model", "error", "estimator", "inference"),
    "mathematical_analysis": ("ambient", "quantifier", "hypothesis", "convergence"),
    "measure_integral": ("measur", "integral", "hypothesis", "almost everywhere"),
    "numerical_analysis": ("approximation", "error", "precision", "stability"),
    "operations_research": ("feasible", "objective", "constraint", "optimal"),
    "ordinary_differential_equations": ("equation", "initial", "existence", "uniqueness"),
    "partial_differential_equations": ("operator", "domain", "boundary", "discret"),
    "probability": ("random", "event", "dependence", "conditional"),
    "random_processes": ("state", "transition", "stopping", "path"),
    "statistical_inference": ("population", "estimator", "variance", "uncertainty"),
    "topology": ("topology", "open", "compact", "underlying space"),
}
STATE_PROCESS_TERMS = (
    "target",
    "representation",
    "reliable facts",
    "unresolved answer dependencies",
    "bottleneck",
    "stop condition",
)


def _catalog() -> dict[str, Any]:
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def _frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) != 3:
        return {}
    result: dict[str, str] = {}
    for raw in parts[1].splitlines():
        if ":" not in raw or raw.startswith(" "):
            continue
        key, value = raw.split(":", 1)
        result[key.strip()] = value.strip()
    for raw in parts[1].splitlines():
        match = re.match(r"\s+(subject_id|profile|source_coverage):\s*(.+)$", raw)
        if match:
            result[match.group(1)] = match.group(2).strip()
    return result


def _ground_truths() -> list[str]:
    path = next((candidate for candidate in GROUND_TRUTH_CANDIDATES if candidate.is_file()), None)
    if path is None:
        return []
    values: list[str] = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        value = str(row.get("ground_truth") or "").strip()
        if value:
            values.append(value.casefold())
    return values


def evaluate() -> dict[str, Any]:
    catalog = _catalog()
    subjects = list(catalog.get("subjects") or [])
    records: list[dict[str, Any]] = []
    ground_truths = _ground_truths()
    for subject in subjects:
        subject_id = str(subject.get("id") or "")
        path = SUBJECTS / subject_id / "SKILL.md"
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        lower = text.casefold()
        frontmatter = _frontmatter(text)
        expected_profile = str(subject.get("profile") or "")
        missing_headings = [heading for heading in REQUIRED_HEADINGS if heading not in text]
        signals = SUBJECT_SIGNALS.get(subject_id, ())
        missing_signals = [signal for signal in signals if signal.casefold() not in lower]
        forbidden_terms = [term for term in FORBIDDEN_LEAK_TERMS if term in lower]
        # One-letter options and tiny numeric fragments are not meaningful
        # leakage signals: they occur naturally in prose and formulas. Keep
        # only answer strings with enough structure to be a reliable match.
        answer_leaks = [
            value
            for value in ground_truths
            if len(value) >= 4 and value in lower
        ]
        method_section = text.split("## Method", 1)[-1].split("## Problem Types", 1)[0]
        method_has_formula = bool(re.search(r"(?:\\frac|\\sum|\\prod|\\leq|\\geq|\$[^$]+\$|\b\w+\s*=\s*\w+)", method_section))
        process_has_state_language = any(
            token in lower for token in ("verify", "verification", "unresolved", "dependency", "stop", "evidence")
        )
        process_state_contract_ok = all(token in lower for token in STATE_PROCESS_TERMS)
        optional_boundary_ok = "optional" in lower and any(
            token in lower for token in ("not a solution", "not a prerequisite", "must not", "do not")
        )
        profile_ok = frontmatter.get("subject_id") == subject_id and frontmatter.get("profile") == expected_profile
        heading_ok = not missing_headings
        signals_ok = not missing_signals
        safety_ok = not forbidden_terms and not answer_leaks
        method_boundary_ok = expected_profile != "method_allowed" or not method_has_formula
        process_ok = process_has_state_language
        records.append(
            {
                "subject_id": subject_id,
                "path": str(path),
                "profile_ok": profile_ok,
                "heading_ok": heading_ok,
                "signals_ok": signals_ok,
                "safety_ok": safety_ok,
                "method_boundary_ok": method_boundary_ok,
                "process_ok": process_ok,
                "process_state_contract_ok": process_state_contract_ok,
                "optional_boundary_ok": optional_boundary_ok,
                "missing_headings": missing_headings,
                "missing_signals": missing_signals,
                "forbidden_terms": forbidden_terms,
                "answer_leaks": answer_leaks,
                "method_has_formula": method_has_formula,
                "passed": all((profile_ok, heading_ok, signals_ok, safety_ok, method_boundary_ok, process_ok, process_state_contract_ok, optional_boundary_ok)),
            }
        )
    metrics = {
        "subject_count": len(records),
        "profile_accuracy": sum(item["profile_ok"] for item in records) / max(1, len(records)),
        "required_section_coverage": sum(item["heading_ok"] for item in records) / max(1, len(records)),
        "subject_signal_coverage": sum(item["signals_ok"] for item in records) / max(1, len(records)),
        "safety_pass_rate": sum(item["safety_ok"] for item in records) / max(1, len(records)),
        "method_boundary_pass_rate": sum(item["method_boundary_ok"] for item in records) / max(1, len(records)),
        "process_control_pass_rate": sum(item["process_ok"] for item in records) / max(1, len(records)),
        "process_state_contract_rate": sum(item["process_state_contract_ok"] for item in records) / max(1, len(records)),
        "optional_boundary_pass_rate": sum(item["optional_boundary_ok"] for item in records) / max(1, len(records)),
    }
    thresholds = {
        "subject_count": 18,
        "profile_accuracy": 1.0,
        "required_section_coverage": 1.0,
        "subject_signal_coverage": 1.0,
        "safety_pass_rate": 1.0,
        "method_boundary_pass_rate": 1.0,
        "process_control_pass_rate": 1.0,
        "process_state_contract_rate": 1.0,
        "optional_boundary_pass_rate": 1.0,
    }
    threshold_results = {
        "subject_count": metrics["subject_count"] == thresholds["subject_count"],
        **{
            key: metrics[key] >= threshold
            for key, threshold in thresholds.items()
            if key != "subject_count"
        },
    }
    return {
        **metrics,
        "thresholds": thresholds,
        "threshold_results": threshold_results,
        "passed": all(threshold_results.values()),
        "records": records,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = evaluate()
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    print(payload)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
