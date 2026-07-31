"""Measure Theory and Integration tools (????)."""

from __future__ import annotations

from typing import Any, Iterable, Sequence

import sympy

from ..basic_common.formatter import format_answer


def is_sigma_algebra(universe: Iterable[Any], subsets: Iterable[frozenset[Any]]) -> bool:
    """Description:
    Check whether a finite family of subsets is a sigma-algebra on the supplied universe.

    Args:
        universe: A JSON array containing every element of the finite universal set.
        subsets: A JSON array of subsets, where each subset is represented by a JSON array of elements.

    Returns:
        A Boolean result indicating whether the stated condition holds.
    """

    omega = frozenset(universe)
    family = set(subsets)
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
    Compute the total Lebesgue measure of supplied pairwise-disjoint finite intervals.

    Args:
        intervals: A JSON array of two-element interval arrays [lower, upper].

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        total = sum(sympy.sympify(b) - sympy.sympify(a) for a, b in intervals)
        return format_answer(sympy.simplify(total))
    except Exception:
        return None


__all__ = [
    "is_sigma_algebra",
    "lebesgue_measure_interval",
]
