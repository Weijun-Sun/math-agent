"""进阶数学工具：复分析、测度、泛函、拓扑和微分几何辅助工具。"""

from __future__ import annotations

from typing import Any, Callable, Iterable, Sequence

import sympy

from math_tools.calculus_tools import definite_integral
from math_tools.common.formatter import format_answer
from math_tools.common.sympy_backend import simple_residue


def complex_modulus(value: Any) -> str | None:
    """复数模。"""

    try:
        return format_answer(sympy.Abs(sympy.sympify(value)))
    except Exception:
        return None


def complex_argument(value: Any) -> str | None:
    """复数辐角。"""

    try:
        return format_answer(sympy.arg(sympy.sympify(value)))
    except Exception:
        return None


def complex_conjugate(value: Any) -> str | None:
    """复数共轭。"""

    try:
        return format_answer(sympy.conjugate(sympy.sympify(value)))
    except Exception:
        return None


def cauchy_riemann_check(u_expr: Any, v_expr: Any, variables: tuple[str, str] = ("x", "y")) -> dict[str, str | bool] | None:
    """Cauchy-Riemann 方程检查。"""

    x, y = [sympy.Symbol(var) for var in variables]
    try:
        u = sympy.sympify(u_expr)
        v = sympy.sympify(v_expr)
        first = sympy.simplify(sympy.diff(u, x) - sympy.diff(v, y))
        second = sympy.simplify(sympy.diff(u, y) + sympy.diff(v, x))
        return {"satisfied": first == 0 and second == 0, "u_x_minus_v_y": str(first), "u_y_plus_v_x": str(second)}
    except Exception:
        return None


def residue_at(expression: Any, pole: Any, variable: str = "z") -> str | None:
    """指定点留数。"""

    z = sympy.Symbol(variable)
    try:
        return format_answer(sympy.residue(sympy.sympify(expression), z, sympy.sympify(pole)))
    except Exception:
        return None


def mobius_transform(z_value: Any, a: Any, b: Any, c: Any, d: Any) -> str | None:
    """Möbius 变换 (az+b)/(cz+d)。"""

    try:
        z = sympy.sympify(z_value)
        return format_answer((sympy.sympify(a) * z + sympy.sympify(b)) / (sympy.sympify(c) * z + sympy.sympify(d)))
    except Exception:
        return None


def lp_norm(values: Sequence[Any], p: Any = 2) -> str | None:
    """有限维向量的 Lp 范数。"""

    try:
        p_val = sympy.sympify(p)
        total = sum(abs(sympy.sympify(value)) ** p_val for value in values)
        return format_answer(total ** (1 / p_val))
    except Exception:
        return None


def inner_product(values_a: Sequence[Any], values_b: Sequence[Any]) -> str | None:
    """有限维 Hilbert 空间内积辅助计算。"""

    try:
        return format_answer(sum(sympy.conjugate(sympy.sympify(a)) * sympy.sympify(b) for a, b in zip(values_a, values_b)))
    except Exception:
        return None


def curvature_parametric(x_expr: Any, y_expr: Any, parameter: str = "t") -> str | None:
    """平面参数曲线曲率。"""

    t = sympy.Symbol(parameter)
    try:
        x = sympy.sympify(x_expr)
        y = sympy.sympify(y_expr)
        numerator = abs(sympy.diff(x, t) * sympy.diff(y, t, 2) - sympy.diff(y, t) * sympy.diff(x, t, 2))
        denominator = (sympy.diff(x, t) ** 2 + sympy.diff(y, t) ** 2) ** sympy.Rational(3, 2)
        return format_answer(sympy.simplify(numerator / denominator))
    except Exception:
        return None


def line_integral_scalar(field: Any, parameterization: Sequence[Any], parameter: str, lower: Any, upper: Any) -> str | None:
    """标量场沿参数曲线的线积分。"""

    t = sympy.Symbol(parameter)
    try:
        coords = [sympy.sympify(item) for item in parameterization]
        speed = sympy.sqrt(sum(sympy.diff(coord, t) ** 2 for coord in coords))
        expr = sympy.sympify(field)
        for idx, coord in enumerate(coords):
            expr = expr.subs(sympy.Symbol(chr(ord("x") + idx)), coord)
        return definite_integral(sympy.simplify(expr * speed), parameter, lower, upper)
    except Exception:
        return None


def is_sigma_algebra(universe: Iterable[Any], subsets: Iterable[frozenset[Any]]) -> bool:
    """有限集合上的 σ-代数判断。"""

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
    """有限个不相交区间的 Lebesgue 测度辅助计算。"""

    try:
        total = sum(sympy.sympify(b) - sympy.sympify(a) for a, b in intervals)
        return format_answer(sympy.simplify(total))
    except Exception:
        return None


def stokes_boundary_note() -> str:
    """Stokes 公式使用提示。"""

    return "Stokes: ∫_M dω = ∫_{∂M} ω。工具层先检查边界、方向和微分形式，完整证明交给推理框架。"


__all__ = [
    "simple_residue",
    "complex_modulus",
    "complex_argument",
    "complex_conjugate",
    "cauchy_riemann_check",
    "residue_at",
    "mobius_transform",
    "lp_norm",
    "inner_product",
    "curvature_parametric",
    "line_integral_scalar",
    "is_sigma_algebra",
    "lebesgue_measure_interval",
    "stokes_boundary_note",
]
