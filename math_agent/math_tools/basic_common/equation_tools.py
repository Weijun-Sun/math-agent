"""方程与代数基础工具：方程、不等式、方程组和有理函数变形。"""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from .formatter import format_answer
from .expression_tools import parse_expression


def _symbols(names: Sequence[str]) -> list[sympy.Symbol]:
    return [sympy.Symbol(name) for name in names]


def solve_equation(problem: str, variable: str = "x") -> str | None:
    """Description:
    Solve one equation or expression equal to zero for one variable. Use only for a single-variable equation; do not pass a full word problem or a system.

    Args:
        problem: One equation, or an expression interpreted as equal to zero, in SymPy or supported LaTeX syntax.
        variable: The exact symbol name whose solution set is requested.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    symbol = sympy.Symbol(variable)
    try:
        return format_answer(sympy.solve(expr, symbol))
    except Exception:
        return None


def solve_equation_expr(left: Any, right: Any = 0, variable: str = "x") -> str | None:
    """Description:
    Solve a single equation left = right.

    Args:
        left: The left-hand-side expression of the equation left = right.
        right: The right-hand-side expression of the same equation, in SymPy-compatible syntax; defaults to 0.
        variable: The exact symbol whose solution set is requested.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        equation = sympy.Eq(sympy.sympify(left), sympy.sympify(right))
        return format_answer(sympy.solve(equation, symbol))
    except Exception:
        return None


def solve_system(equations: Sequence[Any], variables: Sequence[str]) -> str | None:
    """Description:
    Solve a simultaneous symbolic system for the listed variables. Use when multiple equations must be solved together, not for a single equation.

    Args:
        equations: A non-empty sequence of equations. Each item must be an expression interpreted as zero, or a parseable left-hand/right-hand equation representation.
        variables: A non-empty sequence of exact variable names whose simultaneous solutions are requested.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        symbols = _symbols(variables)
        exprs = [sympy.sympify(eq) for eq in equations]
        return format_answer(sympy.solve(exprs, symbols, dict=True))
    except Exception:
        return None


def solve_linear_system(coefficients: Sequence[Sequence[Any]], constants: Sequence[Any]) -> str | None:
    """Description:
    Solve a linear system A*x=b using Gauss-Jordan elimination.

    Args:
        coefficients: A rectangular non-empty coefficient matrix A in A*x=b, for example [[1, 2], [3, 4]]. Its column count must match the number of unknowns.
        constants: A non-empty sequence of right-hand-side constants. Its length must equal the number of matrix rows.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        matrix = sympy.Matrix(coefficients)
        vector = sympy.Matrix(constants)
        return format_answer(matrix.gauss_jordan_solve(vector)[0])
    except Exception:
        return None


def solve_inequality(inequality: Any, variable: str = "x") -> str | None:
    """Description:
    Solve one real one-variable inequality and return its solution set. Use for relational expressions such as x**2-1 > 0, not for a system of inequalities.

    Args:
        inequality: One parseable relational expression containing exactly one real variable.
        variable: The exact symbol name whose real solution set is requested.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        expr = sympy.sympify(inequality)
        return str(sympy.solve_univariate_inequality(expr, symbol))
    except Exception:
        return None


def solve_polynomial_roots(problem: str, variable: str = "x") -> str | None:
    """Description:
    Compute all algebraic roots, including multiplicities, of one univariate polynomial.

    Args:
        problem: One polynomial expression in the declared variable, written in SymPy or supported LaTeX syntax.
        variable: The exact polynomial variable; coefficients may remain symbolic.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    symbol = sympy.Symbol(variable)
    try:
        poly = sympy.Poly(expr, symbol)
        return format_answer(poly.all_roots())
    except Exception:
        return None


def polynomial_division(dividend: Any, divisor: Any, variable: str = "x") -> str | None:
    """Description:
    Divide one polynomial by another and return both quotient and remainder.

    Args:
        dividend: The polynomial expression to be divided, written in SymPy-compatible syntax.
        divisor: The nonzero polynomial divisor, written in SymPy-compatible syntax.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        quotient, remainder = sympy.div(sympy.sympify(dividend), sympy.sympify(divisor), domain=sympy.QQ)
        return f"quotient: {format_answer(quotient)}, remainder: {format_answer(remainder)}"
    except Exception:
        try:
            quotient, remainder = sympy.div(sympy.sympify(dividend), sympy.sympify(divisor), symbol)
            return f"quotient: {format_answer(quotient)}, remainder: {format_answer(remainder)}"
        except Exception:
            return None


def complete_square(expression: Any, variable: str = "x") -> str | None:
    """Description:
    Complete the square for a quadratic expression.

    Args:
        expression: One quadratic polynomial in SymPy-compatible syntax, with a nonzero coefficient of variable**2.
        variable: The exact symbol with respect to which the quadratic is completed.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        expr = sympy.expand(sympy.sympify(expression))
        poly = sympy.Poly(expr, symbol)
        if poly.degree() != 2:
            return None
        a, b, c = poly.all_coeffs()
        completed = a * (symbol + b / (2 * a)) ** 2 + c - b**2 / (4 * a)
        return format_answer(completed)
    except Exception:
        return None


def quadratic_coefficients(expression: Any, variable: str = "x") -> str | None:
    """Description:
    Extract the coefficients a, b, and c from a quadratic expression a*x**2 + b*x + c.

    Args:
        expression: One quadratic polynomial in SymPy-compatible syntax.
        variable: The exact polynomial variable; defaults to x.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        symbol = sympy.Symbol(variable)
        poly = sympy.Poly(sympy.expand(sympy.sympify(expression)), symbol)
        if poly.degree() != 2:
            return None
        a, b, c = poly.all_coeffs()
        return f"{format_answer(a)},{format_answer(b)},{format_answer(c)}"
    except Exception:
        return None


def quadratic_half_linear_coefficient(expression: Any, variable: str = "x") -> str | None:
    """Description:
    Compute b/(2*a) from a quadratic expression for completing the square.

    Args:
        expression: One quadratic polynomial a*variable**2+b*variable+c with a nonzero.
        variable: The exact polynomial variable; defaults to x.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        symbol = sympy.Symbol(variable)
        poly = sympy.Poly(sympy.expand(sympy.sympify(expression)), symbol)
        if poly.degree() != 2:
            return None
        a, b, _ = poly.all_coeffs()
        return format_answer(sympy.simplify(b / (2 * a)))
    except Exception:
        return None


def quadratic_square_added(expression: Any, variable: str = "x") -> str | None:
    """Description:
    Compute (b/(2*a))**2 from a quadratic expression for completing the square.

    Args:
        expression: One quadratic polynomial a*variable**2+b*variable+c with a nonzero.
        variable: The exact polynomial variable; defaults to x.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        symbol = sympy.Symbol(variable)
        poly = sympy.Poly(sympy.expand(sympy.sympify(expression)), symbol)
        if poly.degree() != 2:
            return None
        a, b, _ = poly.all_coeffs()
        return format_answer(sympy.simplify((b / (2 * a)) ** 2))
    except Exception:
        return None


def quadratic_vertex(expression: Any, variable: str = "x") -> str | None:
    """Description:
    Compute the vertex coordinates of a one-variable quadratic function.

    Args:
        expression: One quadratic polynomial a*variable**2+b*variable+c with a nonzero.
        variable: The exact polynomial variable; defaults to x.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        symbol = sympy.Symbol(variable)
        poly = sympy.Poly(sympy.expand(sympy.sympify(expression)), symbol)
        if poly.degree() != 2:
            return None
        a, b, c = poly.all_coeffs()
        h = sympy.simplify(-b / (2 * a))
        k = sympy.simplify(c - b**2 / (4 * a))
        return format_answer((h, k))
    except Exception:
        return None


def quadratic_discriminant_from_coefficients(a: Any, b: Any, c: Any) -> str | None:
    """Description:
    Compute the quadratic discriminant b**2 - 4*a*c directly from three coefficients.

    Args:
        a: The nonzero quadratic coefficient a in a*x**2 + b*x + c.
        b: The linear coefficient b in a*x**2 + b*x + c.
        c: The constant coefficient c in a*x**2 + b*x + c.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        a_expr = sympy.sympify(a)
        b_expr = sympy.sympify(b)
        c_expr = sympy.sympify(c)
        return format_answer(sympy.simplify(b_expr**2 - 4 * a_expr * c_expr))
    except Exception:
        return None


def quadratic_discriminant(expression: Any, variable: str = "x") -> str | None:
    """Description:
    Compute b**2 - 4*a*c for one quadratic polynomial in a declared variable.

    Args:
        expression: One quadratic polynomial in SymPy-compatible syntax with nonzero quadratic coefficient.
        variable: The exact polynomial variable.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        symbol = sympy.Symbol(variable)
        poly = sympy.Poly(sympy.expand(sympy.sympify(expression)), symbol)
        if poly.degree() != 2:
            return None
        a, b, c = poly.all_coeffs()
        return quadratic_discriminant_from_coefficients(a, b, c)
    except Exception:
        return None


def perfect_square_expand(sign: int = 1, variable: str = "x", parameter: str = "a") -> str | None:
    """Description:
    Expand either (x + a)**2 or (x - a)**2 according to the sign parameter.

    Args:
        sign: Use 1 or any nonnegative integer for (variable+parameter)**2; use a negative integer for (variable-parameter)**2.
        variable: The symbol used for x; defaults to x.
        parameter: The symbol used for a; defaults to a.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        a = sympy.Symbol(parameter)
        s = 1 if int(sign) >= 0 else -1
        return format_answer(sympy.expand((x + s * a) ** 2))
    except Exception:
        return None

def partial_fraction(problem: str, variable: str = "x") -> str | None:
    """Description:
    Decompose a rational function into partial fractions in the declared variable.

    Args:
        problem: One rational expression in SymPy or supported LaTeX syntax.
        variable: The exact variable used for the decomposition; defaults to x.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.apart(expr, sympy.Symbol(variable)))


def simplify_rational_function(problem: str) -> str | None:
    """Description:
    Put one rational function into a canceled symbolic form by combining numerator and denominator factors. Denominator restrictions are not returned, so retain them from the original problem.

    Args:
        problem: One rational expression in SymPy or supported LaTeX syntax.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.cancel(sympy.together(expr)))


def normalize_algebraic_identity(problem: str) -> str | None:
    """代数恒等变形：展开、整理并化简成标准形式。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.factor(sympy.expand(sympy.simplify(expr))))


__all__ = [
    "solve_equation",
    "solve_equation_expr",
    "solve_system",
    "solve_linear_system",
    "solve_inequality",
    "solve_polynomial_roots",
    "polynomial_division",
    "complete_square",
    "quadratic_coefficients",
    "quadratic_half_linear_coefficient",
    "quadratic_square_added",
    "quadratic_vertex",
    "quadratic_discriminant_from_coefficients",
    "quadratic_discriminant",
    "perfect_square_expand",
    "partial_fraction",
    "simplify_rational_function",
    "normalize_algebraic_identity",
]
