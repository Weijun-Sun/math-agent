"""Deterministic symbolic tools for ordinary differential equations and Laplace transforms."""

from __future__ import annotations

import sympy
import re

from ..basic_common.formatter import format_answer


def solve_ode_equation(equation: str, function_name: str = "y", variable: str = "x") -> str | None:
    """Description:
    Use when one ordinary differential equation needs a symbolic general solution and can be written as a zero-equality SymPy expression. The wrapper translates the supported first-derivative shorthand, for example y' - y, before calling SymPy. Do not use for a partial differential equation, a system of ODEs, an initial-value problem, or a boundary-value problem; this function does not apply initial or boundary conditions. Do not pass natural-language equations, an equality containing '=', or unsupported higher-derivative apostrophe notation.

    Args:
        equation: One ODE represented by a zero-equality expression in the wrapper's SymPy-compatible text syntax, such as y' - y. Use the function name and independent variable selected by function_name and variable. Do not include a natural-language equality sign or unsupported derivative notation.
        function_name: The dependent function name without arguments, for example y. The wrapper creates the unknown function function_name(variable) and rewrites the supported first-derivative shorthand for this name.
        variable: The independent-variable symbol with respect to which derivatives are taken, for example x. It must match the symbol used in equation.

    Returns:
        A normalized symbolic string containing SymPy's general solution, or None when the equation cannot be parsed or SymPy cannot solve it.
    """

    x = sympy.Symbol(variable)
    y = sympy.Function(function_name)
    try:
        parsed_equation = equation.replace(
            f"{function_name}'",
            f"Derivative({function_name}({variable}), {variable})",
        )
        parsed_equation = re.sub(
            rf"(?<![A-Za-z0-9_]){re.escape(function_name)}(?!\s*\()",
            f"{function_name}({variable})",
            parsed_equation,
        )
        expr = sympy.sympify(parsed_equation)
        return format_answer(sympy.dsolve(expr, y(x)))
    except Exception:
        return None

def solve_constant_coefficient_ode(coefficients: list[int | float], rhs: int | float = 0, function_name: str = "y", variable: str = "x") -> str | None:
    """Description:
    Use when solving one linear ordinary differential equation with numeric constant coefficients and a constant right-hand side. For coefficients [a_n,...,a_0], the constructed equation is a_n*y^(n)+...+a_1*y'+a_0*y=rhs, with coefficients read in descending derivative order. Do not use for variable coefficients, a nonconstant forcing term, a system of equations, or initial/boundary conditions; this function returns a general solution only. The intended input has at least two coefficients and a nonzero leading coefficient; the wrapper does not reject a degenerate leading coefficient.

    Args:
        coefficients: A list of numeric constants [a_n,...,a_0] in descending derivative order. The list length is n+1; a_n multiplies the nth derivative and a_0 multiplies y(variable). The intended representation of an nth-order ODE has at least two entries and a_n != 0. A zero leading entry is accepted by the wrapper but represents a degenerate lower-order equation.
        rhs: The constant numeric right-hand side of the constructed equation. It defaults to 0 and must not be a function of variable.
        function_name: The dependent function name without arguments, for example y. The constructed unknown is function_name(variable).
        variable: The independent-variable symbol used for the constructed derivatives, for example x.

    Returns:
        A normalized symbolic string containing the general solution of the constructed ODE, or None when the coefficients or equation cannot be processed.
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
    Use when the unilateral symbolic Laplace transform L{f(variable)} is required. The transform is taken from the source variable to the target transform variable with SymPy's no-conditions mode. Do not use this tool for an inverse transform or for a transform whose convergence conditions must be returned explicitly.

    Args:
        expression: The source function f(variable) in SymPy-compatible syntax, for example exp(-t) or t**2. Use explicit operators and the same symbol name supplied in variable.
        variable: The source-domain symbol with respect to which the unilateral Laplace transform is taken, normally t. It must match the symbol used in expression.
        target: The transform-domain symbol in which the Laplace image is expressed, normally s.

    Returns:
        A normalized symbolic string for the Laplace transform with convergence conditions omitted, or None when the expression cannot be parsed or transformed.
    """

    t = sympy.Symbol(variable)
    s = sympy.Symbol(target)
    try:
        return format_answer(sympy.laplace_transform(sympy.sympify(expression), t, s, noconds=True))
    except Exception:
        return None

def inverse_laplace_transform_expr(expression: str, variable: str = "s", target: str = "t") -> str | None:
    """Description:
    Use when the inverse unilateral Laplace transform of a transform-domain expression is required. The input is interpreted in the source transform variable and the result is expressed in the target time variable. Do not use for a forward Laplace transform or when distributional/convergence conditions must be reported separately.

    Args:
        expression: The transform-domain expression F(variable) in SymPy-compatible syntax, for example 1/(s+1) when variable is s. Use explicit operators and the same symbol name supplied in variable.
        variable: The source transform-domain symbol in expression, normally s. It must match the transform variable used in expression.
        target: The target time-domain symbol in which the inverse transform is expressed, normally t.

    Returns:
        A normalized symbolic string for the inverse Laplace transform, or None when the expression cannot be parsed or inverted.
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
