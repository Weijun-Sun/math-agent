"""Ordinary Differential Equations tools (?????)."""

from __future__ import annotations

import sympy

from ..basic_common.formatter import format_answer


def solve_ode_equation(equation: str, function_name: str = "y", variable: str = "x") -> str | None:
    """Description:
    Solve ode equation.

    Args:
        equation: An equation or zero-equality expression in SymPy-compatible text syntax.
        function_name: The dependent function name, without arguments, for example y.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    x = sympy.Symbol(variable)
    y = sympy.Function(function_name)
    try:
        expr = sympy.sympify(equation.replace(f"{function_name}'", f"Derivative({function_name}({variable}), {variable})"))
        return format_answer(sympy.dsolve(expr, y(x)))
    except Exception:
        return None

def solve_constant_coefficient_ode(coefficients: list[int | float], rhs: int | float = 0, function_name: str = "y", variable: str = "x") -> str | None:
    """Description:
    Solve a linear ordinary differential equation with constant coefficients and a constant right-hand side.

    Args:
        coefficients: A JSON array [a_n, ..., a_0] of constant coefficients in descending derivative order.
        rhs: The constant right-hand side of the differential equation.
        function_name: The dependent function name, without arguments, for example y.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    x = sympy.Symbol(variable)
    y = sympy.Function(function_name)
    try:
        order = len(coefficients) - 1
        lhs = sum(sympy.sympify(coef) * (sympy.diff(y(x), x, order - idx) if order - idx else y(x)) for idx, coef in enumerate(coefficients))
        return format_answer(sympy.dsolve(sympy.Eq(lhs, rhs), y(x)))
    except Exception:
        return None

def laplace_transform_expr(expression: str, variable: str = "t", target: str = "s") -> str | None:
    """Description:
    Compute the symbolic Laplace transform from the source variable to the target variable.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        target: The target transform variable or output symbol name.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    t = sympy.Symbol(variable)
    s = sympy.Symbol(target)
    try:
        return format_answer(sympy.laplace_transform(sympy.sympify(expression), t, s, noconds=True))
    except Exception:
        return None

def inverse_laplace_transform_expr(expression: str, variable: str = "s", target: str = "t") -> str | None:
    """Description:
    Compute the symbolic inverse Laplace transform from the source variable to the target variable.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        target: The target transform variable or output symbol name.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    s = sympy.Symbol(variable)
    t = sympy.Symbol(target)
    try:
        return format_answer(sympy.inverse_laplace_transform(sympy.sympify(expression), s, t))
    except Exception:
        return None


__all__ = [
    "solve_ode_equation",
    "solve_constant_coefficient_ode",
    "laplace_transform_expr",
    "inverse_laplace_transform_expr",
]
