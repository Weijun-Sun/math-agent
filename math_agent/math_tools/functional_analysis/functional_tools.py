"""Deterministic tools for finite-dimensional functional-analysis calculations."""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from ..basic_common.formatter import format_answer


def lp_norm(values: Sequence[Any], p: Any = 2) -> str | None:
    """Description:
    Use when the finite-dimensional Lp norm of one explicit coordinate vector is required. The norm is ||x||_p = (sum(abs(x_i)**p))**(1/p). Do not use this tool for an inner product, an operator norm, an infinite-series norm, or a p value below 1.

    Args:
        values: An array of scalar numeric values or SymPy-compatible scalar expressions representing the vector coordinates.
        p: A real numeric value or SymPy-compatible real expression satisfying p >= 1; this is the norm exponent, not a probability.

    Returns:
        A normalized symbolic string for the exact norm, or None when p is not real and at least 1, a coordinate cannot be parsed, or the operation is not applicable.
    """

    try:
        p_val = sympy.sympify(p)
        if p_val.is_real is not True or bool(p_val < 1):
            return None
        total = sum(abs(sympy.sympify(value)) ** p_val for value in values)
        return format_answer(total ** (1 / p_val))
    except Exception:
        return None

def inner_product(values_a: Sequence[Any], values_b: Sequence[Any]) -> str | None:
    """Description:
    Use when the standard conjugate inner product of two explicit finite coordinate vectors is required. The result is <a,b> = sum(conjugate(a_i)*b_i). Do not use this tool for an Lp norm, a bilinear product without conjugation, or vectors of different dimensions.

    Args:
        values_a: An array of scalar numeric values or SymPy-compatible scalar expressions representing the first vector.
        values_b: An array of scalar numeric values or SymPy-compatible scalar expressions representing the second vector; it must have the same length as values_a.

    Returns:
        A normalized symbolic string for sum(conjugate(values_a[i])*values_b[i]), or None when the vectors have different lengths, an entry cannot be parsed, or the operation is not applicable.
    """

    try:
        if len(values_a) != len(values_b):
            return None
        return format_answer(sum(sympy.conjugate(sympy.sympify(a)) * sympy.sympify(b) for a, b in zip(values_a, values_b)))
    except Exception:
        return None


__all__ = [
    "lp_norm",
    "inner_product",
]
