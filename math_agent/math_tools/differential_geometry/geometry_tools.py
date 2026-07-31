"""Differential Geometry tools (????)."""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from ..basic_common.formatter import format_answer
from ..mathematical_analysis.calculus_tools import definite_integral


def curvature_parametric(x_expr: Any, y_expr: Any, parameter: str = "t") -> str | None:
    """Description:
    Compute the curvature of a regular plane curve given by x(t) and y(t).

    Args:
        x_expr: The x-coordinate expression of the parameterized curve.
        y_expr: The y-coordinate expression of the parameterized curve.
        parameter: The parameter variable name used by the expression or parameterization.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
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
    Integrate using line integral scalar.

    Args:
        field: The scalar-field expression evaluated along the parameterized curve.
        parameterization: A JSON array of coordinate expressions defining the curve in the declared parameter.
        parameter: The parameter variable name used by the expression or parameterization.
        lower: The lower endpoint of the interval or integration range.
        upper: The upper endpoint of the interval or integration range.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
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
    Compute curvature and torsion of a parameterized three-dimensional curve, optionally at one parameter value.

    Args:
        x_expr: The x-coordinate expression of the parameterized curve.
        y_expr: The y-coordinate expression of the parameterized curve.
        z_expr: The z-coordinate expression of the parameterized curve.
        parameter: The parameter variable name used by the expression or parameterization.
        eval_point: An optional parameter value at which to evaluate the symbolic curve result.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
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
    Compute the tangent, normal, and binormal vectors of a regular parameterized space curve.

    Args:
        x_expr: The x-coordinate expression of the parameterized curve.
        y_expr: The y-coordinate expression of the parameterized curve.
        z_expr: The z-coordinate expression of the parameterized curve.
        parameter: The parameter variable name used by the expression or parameterization.
        eval_point: An optional parameter value at which to evaluate the symbolic curve result.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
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
    Compute the arc length of a parameterized three-dimensional curve over a parameter interval.

    Args:
        x_expr: The x-coordinate expression of the parameterized curve.
        y_expr: The y-coordinate expression of the parameterized curve.
        z_expr: The z-coordinate expression of the parameterized curve.
        parameter: The parameter variable name used by the expression or parameterization.
        lower: The lower endpoint of the interval or integration range.
        upper: The upper endpoint of the interval or integration range.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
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
    Compute the E, F, and G coefficients of the first fundamental form of a parameterized surface.

    Args:
        x_uv: The x-coordinate expression of the parameterized surface r(u, v).
        y_uv: The y-coordinate expression of the parameterized surface r(u, v).
        z_uv: The z-coordinate expression of the parameterized surface r(u, v).
        u_var: The name of the first surface parameter variable.
        v_var: The name of the second surface parameter variable.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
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
    Compute the L, M, and N coefficients of the second fundamental form of a regular parameterized surface.

    Args:
        x_uv: The x-coordinate expression of the parameterized surface r(u, v).
        y_uv: The y-coordinate expression of the parameterized surface r(u, v).
        z_uv: The z-coordinate expression of the parameterized surface r(u, v).
        u_var: The name of the first surface parameter variable.
        v_var: The name of the second surface parameter variable.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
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
    Compute Gaussian curvature K and mean curvature H of a regular parameterized surface.

    Args:
        x_uv: The x-coordinate expression of the parameterized surface r(u, v).
        y_uv: The y-coordinate expression of the parameterized surface r(u, v).
        z_uv: The z-coordinate expression of the parameterized surface r(u, v).
        u_var: The name of the first surface parameter variable.
        v_var: The name of the second surface parameter variable.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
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
    Compute the nonzero Christoffel symbols of the second kind for a regular parameterized surface.

    Args:
        x_uv: The x-coordinate expression of the parameterized surface r(u, v).
        y_uv: The y-coordinate expression of the parameterized surface r(u, v).
        z_uv: The z-coordinate expression of the parameterized surface r(u, v).
        u_var: The name of the first surface parameter variable.
        v_var: The name of the second surface parameter variable.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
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
