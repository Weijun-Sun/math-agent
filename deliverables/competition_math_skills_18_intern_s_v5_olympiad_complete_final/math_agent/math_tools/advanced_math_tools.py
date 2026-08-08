"""进阶数学工具：复分析、测度、泛函、拓扑和微分几何辅助工具。"""

from __future__ import annotations

from typing import Any, Callable, Iterable, Sequence

import sympy

from .calculus_tools import definite_integral
from .common.formatter import format_answer
from .common.sympy_backend import simple_residue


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


def space_curve_curvature_torsion(
    x_expr: Any,
    y_expr: Any,
    z_expr: Any,
    parameter: str = "t",
    eval_point: Any = None,
) -> dict[str, str] | None:
    """计算空间曲线 r(t) 的曲率 kappa 与挠率 torsion。"""

    t = sympy.Symbol(parameter)
    try:
        curve = sympy.Matrix(
            [sympy.sympify(x_expr), sympy.sympify(y_expr), sympy.sympify(z_expr)]
        )
        first = sympy.diff(curve, t)
        second = sympy.diff(first, t)
        third = sympy.diff(second, t)
        cross = first.cross(second)
        cross_norm = sympy.sqrt(cross.dot(cross))
        speed = sympy.sqrt(first.dot(first))
        kappa = sympy.simplify(cross_norm / speed**3)
        torsion = sympy.simplify(cross.dot(third) / cross_norm**2)
        if eval_point is not None:
            point = sympy.sympify(eval_point)
            kappa = sympy.simplify(kappa.subs(t, point))
            torsion = sympy.simplify(torsion.subs(t, point))
        return {"kappa": format_answer(kappa), "torsion": format_answer(torsion)}
    except Exception:
        return None


def space_curve_frenet_frame(
    x_expr: Any,
    y_expr: Any,
    z_expr: Any,
    parameter: str = "t",
    eval_point: Any = None,
) -> dict[str, str] | None:
    """计算空间曲线 r(t) 的 Frenet 标架 T、N、B。"""

    t = sympy.Symbol(parameter)
    try:
        curve = sympy.Matrix(
            [sympy.sympify(x_expr), sympy.sympify(y_expr), sympy.sympify(z_expr)]
        )
        first = sympy.diff(curve, t)
        second = sympy.diff(first, t)
        speed = sympy.sqrt(first.dot(first))
        cross = first.cross(second)
        cross_norm = sympy.sqrt(cross.dot(cross))
        if cross_norm == 0 or speed == 0:
            return None
        tangent = sympy.simplify(first / speed)
        binormal = sympy.simplify(cross / cross_norm)
        normal = sympy.simplify(binormal.cross(tangent))
        if eval_point is not None:
            point = sympy.sympify(eval_point)
            tangent = tangent.subs(t, point)
            normal = normal.subs(t, point)
            binormal = binormal.subs(t, point)
        return {
            "T": format_answer(tangent),
            "N": format_answer(normal),
            "B": format_answer(binormal),
        }
    except Exception:
        return None


def space_curve_arc_length(
    x_expr: Any,
    y_expr: Any,
    z_expr: Any,
    parameter: str = "t",
    lower: Any = 0,
    upper: Any = 1,
) -> str | None:
    """计算空间曲线 r(t) 在给定区间上的弧长。"""

    t = sympy.Symbol(parameter)
    try:
        derivative = sympy.Matrix(
            [
                sympy.diff(sympy.sympify(x_expr), t),
                sympy.diff(sympy.sympify(y_expr), t),
                sympy.diff(sympy.sympify(z_expr), t),
            ]
        )
        speed = sympy.sqrt(derivative.dot(derivative))
        length = sympy.integrate(
            speed,
            (t, sympy.sympify(lower), sympy.sympify(upper)),
        )
        return format_answer(length)
    except Exception:
        return None


def _surface_derivatives(
    x_uv: Any,
    y_uv: Any,
    z_uv: Any,
    u_var: str,
    v_var: str,
) -> tuple[sympy.Matrix, sympy.Matrix, sympy.Matrix, sympy.Matrix, sympy.Matrix]:
    u = sympy.Symbol(u_var)
    v = sympy.Symbol(v_var)
    components = [sympy.sympify(x_uv), sympy.sympify(y_uv), sympy.sympify(z_uv)]
    ru = sympy.Matrix([sympy.diff(component, u) for component in components])
    rv = sympy.Matrix([sympy.diff(component, v) for component in components])
    ruu = sympy.Matrix([sympy.diff(component, u, 2) for component in components])
    ruv = sympy.Matrix([sympy.diff(component, u, v) for component in components])
    rvv = sympy.Matrix([sympy.diff(component, v, 2) for component in components])
    return ru, rv, ruu, ruv, rvv


def surface_first_fundamental_form(
    x_uv: Any,
    y_uv: Any,
    z_uv: Any,
    u_var: str = "u",
    v_var: str = "v",
) -> dict[str, str] | None:
    """计算参数曲面 r(u, v) 的第一基本形式系数 E、F、G。"""

    try:
        ru, rv, _, _, _ = _surface_derivatives(x_uv, y_uv, z_uv, u_var, v_var)
        return {
            "E": format_answer(sympy.simplify(ru.dot(ru))),
            "F": format_answer(sympy.simplify(ru.dot(rv))),
            "G": format_answer(sympy.simplify(rv.dot(rv))),
        }
    except Exception:
        return None


def _surface_forms(
    x_uv: Any,
    y_uv: Any,
    z_uv: Any,
    u_var: str,
    v_var: str,
) -> tuple[sympy.Expr, sympy.Expr, sympy.Expr, sympy.Expr, sympy.Expr, sympy.Expr] | None:
    ru, rv, ruu, ruv, rvv = _surface_derivatives(x_uv, y_uv, z_uv, u_var, v_var)
    cross = ru.cross(rv)
    cross_norm = sympy.sqrt(cross.dot(cross))
    if cross_norm == 0:
        return None
    normal = sympy.simplify(cross / cross_norm)
    return (
        sympy.simplify(ru.dot(ru)),
        sympy.simplify(ru.dot(rv)),
        sympy.simplify(rv.dot(rv)),
        sympy.simplify(ruu.dot(normal)),
        sympy.simplify(ruv.dot(normal)),
        sympy.simplify(rvv.dot(normal)),
    )


def surface_second_fundamental_form(
    x_uv: Any,
    y_uv: Any,
    z_uv: Any,
    u_var: str = "u",
    v_var: str = "v",
) -> dict[str, str] | None:
    """计算参数曲面 r(u, v) 的第二基本形式系数 L、M、N。"""

    try:
        forms = _surface_forms(x_uv, y_uv, z_uv, u_var, v_var)
        if forms is None:
            return None
        _, _, _, second_l, second_m, second_n = forms
        return {
            "L": format_answer(second_l),
            "M": format_answer(second_m),
            "N": format_answer(second_n),
        }
    except Exception:
        return None


def surface_gauss_mean_curvature(
    x_uv: Any,
    y_uv: Any,
    z_uv: Any,
    u_var: str = "u",
    v_var: str = "v",
) -> dict[str, str] | None:
    """计算参数曲面的 Gauss 曲率 K 和平均曲率 H。"""

    try:
        forms = _surface_forms(x_uv, y_uv, z_uv, u_var, v_var)
        if forms is None:
            return None
        first_e, first_f, first_g, second_l, second_m, second_n = forms
        denominator = sympy.simplify(first_e * first_g - first_f**2)
        if denominator == 0:
            return None
        gauss = sympy.simplify((second_l * second_n - second_m**2) / denominator)
        mean = sympy.simplify(
            (first_e * second_n + first_g * second_l - 2 * first_f * second_m)
            / (2 * denominator)
        )
        return {"K": format_answer(gauss), "H": format_answer(mean)}
    except Exception:
        return None


def surface_christoffel_symbols(
    x_uv: Any,
    y_uv: Any,
    z_uv: Any,
    u_var: str = "u",
    v_var: str = "v",
) -> dict[str, str] | None:
    """计算参数曲面的第二类 Christoffel 符号。"""

    u = sympy.Symbol(u_var)
    v = sympy.Symbol(v_var)
    try:
        ru, rv, _, _, _ = _surface_derivatives(x_uv, y_uv, z_uv, u_var, v_var)
        metric = sympy.Matrix([[ru.dot(ru), ru.dot(rv)], [ru.dot(rv), rv.dot(rv)]])
        metric_inverse = metric.inv()
        coordinates = (u, v)

        def metric_derivative(i: int, j: int, coordinate: int) -> sympy.Expr:
            return sympy.diff(metric[i, j], coordinates[coordinate])

        result: dict[str, str] = {}
        for upper in range(2):
            for first in range(2):
                for second in range(2):
                    value = sympy.simplify(
                        sum(
                            metric_inverse[upper, lower]
                            * (
                                metric_derivative(second, lower, first)
                                + metric_derivative(first, lower, second)
                                - metric_derivative(first, second, lower)
                            )
                            for lower in range(2)
                        )
                        / 2
                    )
                    if value != 0:
                        result[f"Gamma^{upper + 1}_{first + 1}{second + 1}"] = format_answer(value)
        return result
    except Exception:
        return None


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
    "space_curve_curvature_torsion",
    "space_curve_frenet_frame",
    "space_curve_arc_length",
    "surface_first_fundamental_form",
    "surface_second_fundamental_form",
    "surface_gauss_mean_curvature",
    "surface_christoffel_symbols",
]

