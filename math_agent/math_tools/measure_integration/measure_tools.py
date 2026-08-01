"""Deterministic tools for finite sigma-algebras and interval measures."""

from __future__ import annotations

from typing import Any, Iterable, Sequence

import sympy

from ..basic_common.formatter import format_answer


def is_sigma_algebra(universe: Iterable[Any], subsets: Iterable[frozenset[Any]]) -> bool:
    """Description:
    Use when checking whether an explicitly listed finite family of subsets is a sigma-algebra on a finite universe. For a finite universe, it is sufficient to check the empty set, the universe, complements, and pairwise unions. Do not use this tool for infinite families or for measurable-function or Lebesgue-integration questions.

    Args:
        universe: A finite iterable listing every element of the universal set. Elements must be hashable because set membership and complements are checked.
        subsets: A finite iterable of subset iterables. Each subset must contain only elements from universe; arrays received through a native Tool Call are converted to immutable sets before checking.

    Returns:
        The boolean value True if the listed family is a sigma-algebra on universe, otherwise False.
    """

    omega = frozenset(universe)
    try:
        family = {frozenset(item) for item in subsets}
    except (TypeError, ValueError):
        return False
    if any(not item.issubset(omega) for item in family):
        return False
    if frozenset() not in family or omega not in family:
        return False
    for item in list(family):
        if omega - item not in family:
            return False
    for a in list(family):
        for b in list(family):
            if a | b not in family:
                return False
    return True

def lebesgue_measure_interval(intervals: Sequence[tuple[Any, Any]]) -> str | None:
    """Description:
    Use when the total Lebesgue measure of an explicitly listed finite collection of pairwise-disjoint bounded intervals is required. Endpoints are interpreted as finite real or SymPy-compatible expressions, and endpoint inclusion does not affect the measure. Do not use for overlapping intervals, unbounded intervals, or a union whose overlapping parts must be merged first.

    Args:
        intervals: A finite sequence of two-element pairs [lower, upper]. Each lower and upper endpoint must be a parseable finite expression with lower <= upper; the intervals must be pairwise disjoint except possibly at endpoints.

    Returns:
        The exact total measure sum(upper - lower) as a normalized symbolic string, or None when an interval is malformed, unbounded, reversed, overlapping, or unparseable.
    """

    try:
        parsed = []
        for interval in intervals:
            if len(interval) != 2:
                return None
            lower, upper = (sympy.sympify(value) for value in interval)
            if lower.is_finite is not True or upper.is_finite is not True:
                return None
            ordering = sympy.ask(sympy.Q.le(lower, upper))
            if ordering is not True:
                return None
            parsed.append((lower, upper))
        for index, (lower, upper) in enumerate(parsed):
            for other_lower, other_upper in parsed[index + 1:]:
                separated = sympy.ask(sympy.Q.le(upper, other_lower)) or sympy.ask(
                    sympy.Q.le(other_upper, lower)
                )
                if separated is not True:
                    return None
        total = sum(upper - lower for lower, upper in parsed)
        return format_answer(sympy.simplify(total))
    except Exception:
        return None


__all__ = [
    "is_sigma_algebra",
    "lebesgue_measure_interval",
]
