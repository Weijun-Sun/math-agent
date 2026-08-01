"""Deterministic symbolic tools for elementary Differential Geometry operations."""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from ..basic_common.formatter import format_answer
from ..mathematical_analysis.calculus_tools import definite_integral


def curvature_parametric(x_expr: Any, y_expr: Any, parameter: str = "t") -> str | None:
    """Description:
    Use this tool when the scalar curvature of the plane curve r(t)=(x(t), y(t)) is required. The tool evaluates kappa=abs(x'(t)*y''(t)-y'(t)*x''(t))/(x'(t)**2+y'(t)**2)**(3/2) symbolically. Do not manually differentiate or simplify the curvature before calling this tool. The function does not independently prove regularity or check that the speed is nonzero on a domain.

    Args:
        x_expr: The x(t) coordinate formula in SymPy-compatible syntax; it must use the symbol named by parameter.
        y_expr: The y(t) coordinate formula in SymPy-compatible syntax; it must use the symbol named by parameter.
        parameter: The single parameter symbol used in both coordinate formulas; defaults to "t".

    Returns:
        The symbolic curvature as a normalized string, or None when an expression cannot be parsed. Conditions: x_expr and y_expr must be parseable in the same parameter, and the intended curve segment must have nonzero speed.
    """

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
    """Description:
    Use this tool when the scalar line integral integral_a^b field(r(t))*||r'(t)|| dt is required for an explicit planar or spatial parameterized curve. The first, second, and third coordinates are substituted for x, y, and z in field, respectively. Do not manually substitute the curve or compute its speed before calling this tool.

    Args:
        field: A scalar-field formula in SymPy-compatible syntax using x, y, and optionally z.
        parameterization: An ordered JSON array [x(t), y(t)] or [x(t), y(t), z(t)] of coordinate formulas in the declared parameter.
        parameter: The single parameter symbol used in field substitutions and all coordinate formulas.
        lower: The lower integration endpoint as a number or SymPy-compatible expression.
        upper: The upper integration endpoint as a number or SymPy-compatible expression.

    Returns:
        The exact scalar line integral as a normalized string, or None when the field, curve, or bounds cannot be parsed. Conditions: field and every coordinate must be parseable, parameterization must be ordered by coordinate, and lower and upper must define the intended parameter interval.
    """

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
    """Description:
    Use this tool when curvature and torsion of the space curve r(t)=(x(t), y(t), z(t)) are required. It returns kappa=||r'(t) cross r''(t)||/||r'(t)||**3 and tau=((r'(t) cross r''(t)) dot r'''(t))/||r'(t) cross r''(t)||**2. Do not manually differentiate, take cross products, or simplify these quantities before calling this tool.

    Args:
        x_expr: The x(t) coordinate formula in SymPy-compatible syntax using parameter.
        y_expr: The y(t) coordinate formula in SymPy-compatible syntax using parameter.
        z_expr: The z(t) coordinate formula in SymPy-compatible syntax using parameter.
        parameter: The single parameter symbol used in all three coordinate formulas; defaults to "t".
        eval_point: Optional number or SymPy-compatible parameter value at which both results are substituted; omit for symbolic results.

    Returns:
        An object with string fields kappa and torsion, or None when an input cannot be parsed. Conditions: the curve must have nonzero speed and nonzero ||r' cross r''|| wherever curvature and torsion are interpreted.
    """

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
    """Description:
    Use this tool when the Frenet frame of the space curve r(t)=(x(t), y(t), z(t)) is required. It returns T=r'/||r'||, B=(r' cross r'')/||r' cross r''||, and N=B cross T. Do not manually normalize derivatives or cross products before calling this tool.

    Args:
        x_expr: The x(t) coordinate formula in SymPy-compatible syntax using parameter.
        y_expr: The y(t) coordinate formula in SymPy-compatible syntax using parameter.
        z_expr: The z(t) coordinate formula in SymPy-compatible syntax using parameter.
        parameter: The single parameter symbol used in all three coordinate formulas; defaults to "t".
        eval_point: Optional number or SymPy-compatible parameter value at which T, N, and B are substituted; omit for symbolic vectors.

    Returns:
        An object with string fields T, N, and B containing column-matrix vectors, or None when an input cannot be parsed or the curve is non-regular. Conditions: ||r'|| and ||r' cross r''|| must be nonzero on the intended evaluation set.
    """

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
    """Description:
    Use this tool when the arc length integral integral_a^b ||r'(t)|| dt of a space curve r(t)=(x(t), y(t), z(t)) is required. Do not manually differentiate the coordinates or integrate the speed before calling this tool.

    Args:
        x_expr: The x(t) coordinate formula in SymPy-compatible syntax using parameter.
        y_expr: The y(t) coordinate formula in SymPy-compatible syntax using parameter.
        z_expr: The z(t) coordinate formula in SymPy-compatible syntax using parameter.
        parameter: The single parameter symbol used in all three coordinate formulas; defaults to "t".
        lower: The lower integration endpoint; defaults to 0.
        upper: The upper integration endpoint; defaults to 1.

    Returns:
        The exact arc length as a normalized symbolic string, or None when a coordinate or endpoint cannot be parsed. Conditions: all coordinates and endpoints must be parseable and the intended curve must have a defined speed on the interval.
    """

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
    """Description:
    Use this tool when the first fundamental form coefficients of r(u,v)=(x(u,v), y(u,v), z(u,v)) are required. It computes E=r_u dot r_u, F=r_u dot r_v, and G=r_v dot r_v. Do not manually differentiate the surface or form these dot products before calling this tool.

    Args:
        x_uv: The x(u,v) coordinate formula in SymPy-compatible syntax using u_var and v_var.
        y_uv: The y(u,v) coordinate formula in SymPy-compatible syntax using u_var and v_var.
        z_uv: The z(u,v) coordinate formula in SymPy-compatible syntax using u_var and v_var.
        u_var: The first surface parameter symbol; defaults to "u".
        v_var: The second surface parameter symbol; defaults to "v".

    Returns:
        An object with string fields E, F, and G, or None when an expression cannot be parsed. Conditions: all three coordinate formulas must use the declared parameter symbols consistently.
    """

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
    """Description:
    Use this tool when the second fundamental form coefficients of r(u,v)=(x(u,v), y(u,v), z(u,v)) are required. It uses the oriented unit normal n=(r_u cross r_v)/||r_u cross r_v|| and computes L=r_uu dot n, M=r_uv dot n, and N=r_vv dot n. Do not manually differentiate the surface or choose a different normal orientation before calling this tool.

    Args:
        x_uv: The x(u,v) coordinate formula in SymPy-compatible syntax using u_var and v_var.
        y_uv: The y(u,v) coordinate formula in SymPy-compatible syntax using u_var and v_var.
        z_uv: The z(u,v) coordinate formula in SymPy-compatible syntax using u_var and v_var.
        u_var: The first surface parameter symbol; defaults to "u".
        v_var: The second surface parameter symbol; defaults to "v".

    Returns:
        An object with string fields L, M, and N, or None when an expression cannot be parsed or r_u cross r_v is identically zero. Conditions: the surface must be regular on the intended domain, and the returned signs use the normal r_u cross r_v.
    """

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
    """Description:
    Use this tool when Gaussian curvature K and mean curvature H of r(u,v)=(x(u,v), y(u,v), z(u,v)) are required. It computes K=(L*N-M**2)/(E*G-F**2) and H=(E*N+G*L-2*F*M)/(2*(E*G-F**2)) using the normal r_u cross r_v. Do not manually form the fundamental forms or curvature formulas before calling this tool.

    Args:
        x_uv: The x(u,v) coordinate formula in SymPy-compatible syntax using u_var and v_var.
        y_uv: The y(u,v) coordinate formula in SymPy-compatible syntax using u_var and v_var.
        z_uv: The z(u,v) coordinate formula in SymPy-compatible syntax using u_var and v_var.
        u_var: The first surface parameter symbol; defaults to "u".
        v_var: The second surface parameter symbol; defaults to "v".

    Returns:
        An object with string fields K and H, or None when an expression cannot be parsed or the surface metric is degenerate. Conditions: r_u cross r_v and E*G-F**2 must be nonzero on the intended domain; H follows the normal r_u cross r_v.
    """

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
    """Description:
    Use this tool when the nonzero Christoffel symbols of the second kind for the induced metric of r(u,v)=(x(u,v), y(u,v), z(u,v)) are required. It computes Gamma^k_ij from the metric g_ij=r_i dot r_j and returns only symbolically nonzero entries. Do not manually differentiate the metric or invert it before calling this tool.

    Args:
        x_uv: The x(u,v) coordinate formula in SymPy-compatible syntax using u_var and v_var.
        y_uv: The y(u,v) coordinate formula in SymPy-compatible syntax using u_var and v_var.
        z_uv: The z(u,v) coordinate formula in SymPy-compatible syntax using u_var and v_var.
        u_var: The first surface parameter symbol; defaults to "u".
        v_var: The second surface parameter symbol; defaults to "v".

    Returns:
        An object mapping keys such as Gamma^1_11 to normalized symbolic strings; only nonzero entries are included. Returns None when an expression cannot be parsed or the metric is not invertible. Conditions: the coordinate formulas must define a nondegenerate induced metric on the intended domain.
    """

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
    "curvature_parametric",
    "line_integral_scalar",
    "stokes_boundary_note",
    "space_curve_curvature_torsion",
    "space_curve_frenet_frame",
    "space_curve_arc_length",
    "surface_first_fundamental_form",
    "surface_second_fundamental_form",
    "surface_gauss_mean_curvature",
    "surface_christoffel_symbols",
]
