"""Complex Analysis tools (???)."""

from __future__ import annotations

from typing import Any

import sympy

from ..basic_common.formatter import format_answer


def complex_modulus(value: Any) -> str | None:
    """Description:
    Compute the modulus of a complex number or expression.

    Args:
        value: The numeric or symbolic value used by this operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        return format_answer(sympy.Abs(sympy.sympify(value)))
    except Exception:
        return None

def complex_argument(value: Any) -> str | None:
    """Description:
    Compute the principal argument of a complex number or expression.

    Args:
        value: The numeric or symbolic value used by this operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        return format_answer(sympy.arg(sympy.sympify(value)))
    except Exception:
        return None

def complex_conjugate(value: Any) -> str | None:
    """Description:
    Compute the complex conjugate of a number or symbolic expression.

    Args:
        value: The numeric or symbolic value used by this operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        return format_answer(sympy.conjugate(sympy.sympify(value)))
    except Exception:
        return None

def cauchy_riemann_check(u_expr: Any, v_expr: Any, variables: tuple[str, str] = ("x", "y")) -> dict[str, str | bool] | None:
    """Description:
    Check the Cauchy-Riemann equations for supplied real and imaginary component expressions.

    Args:
        u_expr: A SymPy-compatible symbolic expression used as u expr in cauchy riemann check.
        v_expr: A SymPy-compatible symbolic expression used as v expr in cauchy riemann check.
        variables: A JSON array of variable names in the exact order expected by the operation.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
    """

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
    """Description:
    Compute a complex residue.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        pole: The pole at which the residue is computed, written as a number or a SymPy-compatible expression.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    z = sympy.Symbol(variable)
    try:
        return format_answer(sympy.residue(sympy.sympify(expression), z, sympy.sympify(pole)))
    except Exception:
        return None

def mobius_transform(z_value: Any, a: Any, b: Any, c: Any, d: Any) -> str | None:
    """Description:
    Evaluate the Mobius transformation (a*z + b)/(c*z + d) at a supplied complex value.

    Args:
        z_value: The complex input z at which to evaluate the Mobius transformation.
        a: The coefficient a in the Mobius transform (a*z + b)/(c*z + d).
        b: The coefficient b in the Mobius transform (a*z + b)/(c*z + d).
        c: The coefficient c in the Mobius transform (a*z + b)/(c*z + d).
        d: The coefficient d in the Mobius transform (a*z + b)/(c*z + d).

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        z = sympy.sympify(z_value)
        return format_answer((sympy.sympify(a) * z + sympy.sympify(b)) / (sympy.sympify(c) * z + sympy.sympify(d)))
    except Exception:
        return None


__all__ = [
    "complex_modulus",
    "complex_argument",
    "complex_conjugate",
    "cauchy_riemann_check",
    "residue_at",
    "mobius_transform",
]
