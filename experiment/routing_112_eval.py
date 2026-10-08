"""Audit ComputeAgent routing against all 112 problem structures.

This file deliberately contains no answer key.  The strict labels describe
whether a full finite computational obligation is still materially unresolved;
they are used only for routing metrics, not injected into model messages.
"""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
import sys
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from math_agent.agent_ability.reason_skill.router.router import SkillRouter  # noqa: E402


PROBLEM_PATH = PROJECT_ROOT.parents[1] / "problems_new.jsonl"

# These are intentionally conservative.  A positive label means the complete
# finite computation is itself a material unresolved obligation, not merely
# that code could be useful or that the final answer is numeric.
STRICT_COMPUTE_CASES: dict[int, str] = {
    0: "exact Hamiltonian-path count on a finite cylinder graph",
    18: "exact bounded digit count with a divisibility condition",
    23: "finite optimal-play state recursion on a length-2020 strip",
    32: "finite winning-state search for the least N above 400",
    59: "exact finite permutation-process count after four rounds",
    60: "exact coefficients from a finite polynomial recurrence through n=15",
    80: "finite recursive search for the largest distinct-digit object",
    84: "finite digit-sum search for the first valid integer",
    95: "mechanical Lempel-Ziv parsing and exact bit-string construction",
}

# The labels are structural test fixtures, not routes and not answer records.
# Keeping the families explicit makes it possible to check that the benchmark
# covers the distinct computational obligations represented in the corpus.
COMPUTE_FAMILY_COVERAGE: dict[str, int] = {
    "finite_graph_path_count": 0,
    "digit_dp": 18,
    "finite_game_dp": 23,
    "finite_winning_state_search": 32,
    "permutation_process_count": 59,
    "polynomial_recurrence": 60,
    "distinct_digit_recursive_search": 80,
    "digit_sum_window_search": 84,
    "mechanical_encoding": 95,
}

# The audit is deliberately conservative.  ``required`` means that the
# unresolved target is a material finite computation; ``not_required`` means
# a proof, definition, structural derivation, or short hand calculation is
# the better first action.  There is no answer key in either category.
ROUTING_CLASSES = {
    "required": "The next material obligation is a finite executable computation.",
    "not_required": "The next material obligation is proof, structure, or direct knowledge.",
}

# Negative controls cover proof, invariant, geometry, and knowledge-point
# families.  They are not "easy" labels; they assert only that a code call is
# not a required first action for the unresolved mathematical obligation.
STRICT_NON_COMPUTE_CASES: dict[int, str] = {
    1: "extremal inequality proof",
    6: "functional-equation classification proof",
    25: "large tiling invariant/construction proof; full search infeasible",
    42: "adversarial strategy and extremal proof",
    62: "direct geometry derivation",
    73: "unbounded Diophantine parameterization proof",
    86: "field-theory structure calculation",
    88: "real-analysis concept distinction",
    89: "standard normal approximation from supplied table",
    103: "time-series component distinction",
    107: "regression-method distinction",
    108: "heteroscedasticity concept distinction",
}


def load_problems() -> dict[int, str]:
    problems: dict[int, str] = {}
    with PROBLEM_PATH.open("r", encoding="utf-8-sig") as handle:
        for line in handle:
            if line.strip():
                item = json.loads(line)
                problems[int(item["idx"])] = str(item["problem"])
    if set(problems) != set(range(112)):
        raise RuntimeError(f"expected idx 0..111, got {len(problems)} items")
    return problems


def build_manifest(problems: dict[int, str]) -> list[dict[str, Any]]:
    router = SkillRouter()
    manifest: list[dict[str, Any]] = []
    for idx in range(112):
        routed = router.route(problems[idx], top_k=3, use_intern=False)
        strict = idx in STRICT_COMPUTE_CASES
        reason = (STRICT_COMPUTE_CASES if strict else STRICT_NON_COMPUTE_CASES).get(
            idx,
            "proof/derivation or direct knowledge task; code is optional, not required",
        )
        manifest.append(
            {
                "idx": idx,
                "compute_required": strict,
                "routing_class": "required" if strict else "not_required",
                "routing_class_definition": ROUTING_CLASSES[
                    "required" if strict else "not_required"
                ],
                "decision_basis": reason,
                "compute_family": next(
                    (
                        family
                        for family, family_idx in COMPUTE_FAMILY_COVERAGE.items()
                        if family_idx == idx
                    ),
                    "",
                ),
                "skill_candidates": routed["candidates"],
                "skill_mode": routed["mode"],
                "knowledge_area": router.by_name[routed["primary"]]["knowledge_area"],
                "method_family": router.by_name[routed["primary"]]["method_family"],
            }
        )
    return manifest


def main() -> int:
    problems = load_problems()
    manifest = build_manifest(problems)
    output = PROJECT_ROOT / "output" / "routing-112-audit-20260925"
    output.mkdir(parents=True, exist_ok=True)
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    area_counts: dict[str, int] = {}
    method_counts: dict[str, int] = {}
    for item in manifest:
        area_counts[item["knowledge_area"]] = area_counts.get(item["knowledge_area"], 0) + 1
        method_counts[item["method_family"]] = method_counts.get(item["method_family"], 0) + 1
    summary = {
        "problem_count": len(manifest),
        "strict_compute_count": sum(item["compute_required"] for item in manifest),
        "strict_compute_indices": sorted(STRICT_COMPUTE_CASES),
        "compute_family_coverage": {
            family: {
                "idx": idx,
                "present_in_strict_cases": idx in STRICT_COMPUTE_CASES,
                "problem_loaded": idx in problems,
            }
            for family, idx in COMPUTE_FAMILY_COVERAGE.items()
        },
        "knowledge_area_counts": area_counts,
        "method_family_counts": method_counts,
        "answer_fields_loaded": False,
        "answer_key_sent_to_model": False,
    }
    (output / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
