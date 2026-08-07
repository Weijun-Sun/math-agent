"""Low-cost deterministic checks for candidate mathematical results."""

from __future__ import annotations

from functools import lru_cache
import re
from typing import Any


def run_candidate_hard_checks(
    *,
    problem: str,
    artifact_contents: list[str],
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    checks: list[str] = []
    if _is_distinct_coordinate_triple_problem(problem):
        checks.append("distinct_coordinate_triple_small_n_enumeration")
        for content in artifact_contents:
            issues.extend(_check_distinct_coordinate_formula(content))
    return {
        "valid": not issues,
        "checks": checks,
        "issues": issues,
    }


def _is_distinct_coordinate_triple_problem(problem: str) -> bool:
    text = str(problem or "").casefold()
    compact = re.sub(r"\s+", "", text)
    coordinate_sum = re.search(
        r"a_?\{?i\}?\+b_?\{?i\}?\+c_?\{?i\}?=n",
        compact,
    )
    distinct_coordinates = all(
        re.search(
            rf"{coordinate}_?\{{?i\}}?(?:\\neq|!=|\u2260){coordinate}_?\{{?j\}}?",
            compact,
        )
        for coordinate in ("a", "b", "c")
    )
    return bool(
        "n(n)" in compact
        and "triple" in text
        and coordinate_sum
        and distinct_coordinates
    )


def _check_distinct_coordinate_formula(content: str) -> list[dict[str, Any]]:
    normalized = _normalize_formula_text(content)
    issues: list[dict[str, Any]] = []
    for relation, coefficient, offset, divisor, outside, expression in _claimed_floor_formulas(normalized):
        for n in range(2, 7):
            claimed = (coefficient * n + offset) // divisor + outside
            exact, witness = _max_distinct_coordinate_triples(n)
            contradicted = (
                exact != claimed
                if relation == "="
                else exact > claimed
                if relation in {"<=", "≤"}
                else exact < claimed
            )
            if not contradicted:
                continue
            issues.append(
                {
                    "type": "deterministic_counterexample",
                    "reason_type": "wrong_claim",
                    "severity": "blocking",
                    "evidence_strength": "deterministic",
                    "message": (
                        f"Small-case enumeration contradicts N(n) {relation} {expression}: "
                        f"for n={n}, the claim gives {claimed}, but the exact maximum is {exact}."
                    ),
                    "counterexample": f"n={n}, exact_family={witness}",
                    "check": "distinct_coordinate_triple_small_n_enumeration",
                }
            )
            break
    return issues


def _normalize_formula_text(value: str) -> str:
    text = str(value or "")
    text = text.replace("\\left", "").replace("\\right", "")
    text = re.sub(r"\\d?frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", text)
    text = text.replace("\\lfloor", "⌊").replace("\\rfloor", "⌋")
    text = text.replace("\\leq", "≤").replace("\\le", "≤")
    text = text.replace(" ", "").replace("*", "")
    return text


def _claimed_floor_formulas(value: str) -> list[tuple[str, int, int, int, int, str]]:
    pattern = re.compile(
        r"N\(n\)(≤|<=|=|≥|>=)"
        r"(?:⌊|floor\()\(?\(?([0-9]*)n([+-][0-9]+)?\)?/\(?([0-9]+)\)?\)?(?:⌋)?"
        r"([+-][0-9]+)?",
        re.IGNORECASE,
    )
    results: list[tuple[str, int, int, int, int, str]] = []
    for match in pattern.finditer(value):
        relation = match.group(1)
        if relation == ">=":
            relation = "≥"
        coefficient = int(match.group(2) or 1)
        offset = int(match.group(3) or 0)
        divisor = int(match.group(4))
        outside = int(match.group(5) or 0)
        expression = (
            f"floor(({coefficient}n{offset:+d})/{divisor})"
            f"{outside:+d}"
        )
        results.append((relation, coefficient, offset, divisor, outside, expression))
    return results


@lru_cache(maxsize=16)
def _max_distinct_coordinate_triples(n: int) -> tuple[int, tuple[tuple[int, int, int], ...]]:
    choices = {
        a: [(a, b, n - a - b) for b in range(n - a + 1)]
        for a in range(n + 1)
    }

    @lru_cache(maxsize=None)
    def search(a: int, used_b: int, used_c: int) -> tuple[int, tuple[tuple[int, int, int], ...]]:
        if a > n:
            return 0, ()
        best_count, best_family = search(a + 1, used_b, used_c)
        for triple in choices[a]:
            _, b, c = triple
            b_bit = 1 << b
            c_bit = 1 << c
            if used_b & b_bit or used_c & c_bit:
                continue
            count, family = search(a + 1, used_b | b_bit, used_c | c_bit)
            if count + 1 > best_count:
                best_count = count + 1
                best_family = (triple, *family)
        return best_count, best_family

    return search(0, 0, 0)


__all__ = ["run_candidate_hard_checks"]
