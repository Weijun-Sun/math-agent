"""Functional Analysis tools (????)."""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from ..basic_common.formatter import format_answer


def lp_norm(values: Sequence[Any], p: Any = 2) -> str | None:
    """Description:
    Compute the finite-dimensional Lp norm of a vector for a supplied positive p.

    Args:
        values: A JSON array of numeric or SymPy-compatible symbolic values.
        p: A probability value in [0, 1], or a SymPy-compatible probability expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        p_val = sympy.sympify(p)
        total = sum(abs(sympy.sympify(value)) ** p_val for value in values)
        return format_answer(total ** (1 / p_val))
    except Exception:
        return None

def inner_product(values_a: Sequence[Any], values_b: Sequence[Any]) -> str | None:
    """Description:
    Compute inner product.

    Args:
        values_a: The JSON array representing the first vector.
        values_b: The JSON array representing the second vector, aligned with values_a.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        return format_answer(sum(sympy.conjugate(sympy.sympify(a)) * sympy.sympify(b) for a, b in zip(values_a, values_b)))
    except Exception:
        return None


__all__ = [
    "lp_norm",
    "inner_product",
]
