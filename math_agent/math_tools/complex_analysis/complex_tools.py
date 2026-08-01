"""Deterministic symbolic tools for elementary Complex Analysis operations."""

from __future__ import annotations

from typing import Any

import sympy

from ..basic_common.formatter import format_answer


def complex_modulus(value: Any) -> str | None:
    """Description:
    Use this tool whenever the exact modulus |z| of one explicit complex number or symbolic expression is required. Do not manually expand real and imaginary parts, compute a square root, or calculate the modulus before calling this tool. Treat the returned normalized symbolic string as the authoritative modulus for the supplied expression.

    Args:
        value: One complex number or SymPy-compatible expression, such as "3 + 4*I" or "x + I*y"; use I for the imaginary unit and explicit * and ** operators.

    Returns:
        The exact modulus as a normalized symbolic string, or None when value cannot be parsed.
    """

    try:
        return format_answer(sympy.Abs(sympy.sympify(value)))
    except Exception:
        return None

def complex_argument(value: Any) -> str | None:
    """Description:
    Use this tool whenever the principal argument Arg(z) of one explicit complex number or symbolic expression is required. Do not manually choose a quadrant, evaluate atan2, or infer a branch before calling this tool. Treat the returned normalized symbolic string as the authoritative principal argument; this tool does not return every multivalued argument.

    Args:
        value: One complex number or SymPy-compatible expression, such as "-1 + sqrt(3)*I"; use I for the imaginary unit and explicit operators.

    Returns:
        The principal argument as a normalized symbolic string, or None when value cannot be parsed.
    """

    try:
        return format_answer(sympy.arg(sympy.sympify(value)))
    except Exception:
        return None

def complex_conjugate(value: Any) -> str | None:
    """Description:
    Use this tool whenever the exact complex conjugate of one explicit number or symbolic expression is required. Do not manually change signs of imaginary terms or simplify the conjugate before calling this tool. Treat the returned normalized symbolic string as authoritative; symbols without real-valued assumptions may remain inside conjugate(...).

    Args:
        value: One complex number or SymPy-compatible expression, such as "2 - 5*I" or "z**2 + I"; use I for the imaginary unit.

    Returns:
        The exact conjugate as a normalized symbolic string, or None when value cannot be parsed.
    """

    try:
        return format_answer(sympy.conjugate(sympy.sympify(value)))
    except Exception:
        return None

def cauchy_riemann_check(u_expr: Any, v_expr: Any, variables: tuple[str, str] = ("x", "y")) -> dict[str, str | bool] | None:
    """Description:
    Use this tool whenever the two Cauchy-Riemann residuals for f=u+I*v must be checked symbolically from explicit component formulas. Do not manually differentiate the components or claim analyticity from inspection before calling this tool. Treat the returned residuals as authoritative for the supplied formulas. satisfied=true means both residuals simplify to zero; it does not prove differentiability or analyticity on a domain.

    Args:
        u_expr: The real-component formula u(x,y) in SymPy-compatible syntax, using the names supplied in variables.
        v_expr: The imaginary-component formula v(x,y) in SymPy-compatible syntax, using the names supplied in variables.
        variables: Exactly two variable-name strings in [x_variable, y_variable] order; defaults to ["x", "y"].

    Returns:
        An object with satisfied, u_x_minus_v_y, and u_y_plus_v_x, or None when the expressions or variable names cannot be processed.
    """

    try:
        if not isinstance(variables, (list, tuple)) or len(variables) != 2:
            return None
        if not all(isinstance(var, str) and var for var in variables):
            return None
        x, y = [sympy.Symbol(var) for var in variables]
        u = sympy.sympify(u_expr)
        v = sympy.sympify(v_expr)
        first = sympy.simplify(sympy.diff(u, x) - sympy.diff(v, y))
        second = sympy.simplify(sympy.diff(u, y) + sympy.diff(v, x))
        return {"satisfied": first == 0 and second == 0, "u_x_minus_v_y": str(first), "u_y_plus_v_x": str(second)}
    except Exception:
        return None

def residue_at(expression: Any, pole: Any, variable: str = "z") -> str | None:
    """Description:
    Use this tool whenever the exact residue of an explicit meromorphic expression at a stated finite isolated point is required. Do not manually form a Laurent series, limit, or derivative formula before calling this tool. Treat the returned normalized symbolic string as the authoritative coefficient of (variable-pole)**(-1) for the supplied expression.

    Args:
        expression: The meromorphic function in SymPy-compatible syntax, for example "1/((z-2)*(z-3)**2)"; use explicit * and ** operators.
        pole: The finite point at which to extract the residue, supplied as a number or SymPy-compatible expression such as "2" or "I".
        variable: The single symbol used by expression and treated as the complex variable; defaults to "z".

    Returns:
        The exact residue as a normalized symbolic string, or None when the expression, pole, or variable cannot be processed.
    """

    z = sympy.Symbol(variable)
    try:
        return format_answer(sympy.residue(sympy.sympify(expression), z, sympy.sympify(pole)))
    except Exception:
        return None

def mobius_transform(z_value: Any, a: Any, b: Any, c: Any, d: Any) -> str | None:
    """Description:
    Use this tool whenever the value of the specified fractional-linear expression (a*z+b)/(c*z+d) is required at one explicit complex input. Do not manually substitute, simplify the fraction, or evaluate it before calling this tool. Treat the returned normalized symbolic string as authoritative for the supplied coefficients. This function evaluates the displayed quotient and does not independently validate whether the coefficients define a genuine Mobius map or whether the denominator is nonzero.

    Args:
        z_value: The complex number or SymPy-compatible expression substituted for z; use I for the imaginary unit.
        a: Coefficient a in the numerator term a*z+b, supplied as a number or SymPy-compatible expression.
        b: Coefficient b in the numerator term a*z+b, supplied as a number or SymPy-compatible expression.
        c: Coefficient c in the denominator term c*z+d, supplied as a number or SymPy-compatible expression.
        d: Coefficient d in the denominator term c*z+d, supplied as a number or SymPy-compatible expression.

    Returns:
        The evaluated fractional-linear expression as a normalized symbolic string, or None when an input cannot be parsed or the quotient cannot be evaluated.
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
