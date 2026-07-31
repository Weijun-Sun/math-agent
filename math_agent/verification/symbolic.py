from __future__ import annotations

from math_agent.math_tools.basic_common.sympy_backend import sympy_equivalent


def verify_symbolic(pred: str, gold: str) -> bool | None:
    return sympy_equivalent(pred, gold)

