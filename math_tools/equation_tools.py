"""方程与代数基础工具：方程、不等式、方程组和有理函数变形。"""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from math_tools.common.formatter import format_answer
from math_tools.expression_tools import parse_expression


def _symbols(names: Sequence[str]) -> list[sympy.Symbol]:
    return [sympy.Symbol(name) for name in names]


def solve_equation(problem: str, variable: str = "x") -> str | None:
    """求解一元方程或表达式等于零的根。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    symbol = sympy.Symbol(variable)
    try:
        return format_answer(sympy.solve(expr, symbol))
    except Exception:
        return None


def solve_equation_expr(left: Any, right: Any = 0, variable: str = "x") -> str | None:
    """按左边等于右边求解一元方程。"""

    symbol = sympy.Symbol(variable)
    try:
        equation = sympy.Eq(sympy.sympify(left), sympy.sympify(right))
        return format_answer(sympy.solve(equation, symbol))
    except Exception:
        return None


def solve_system(equations: Sequence[Any], variables: Sequence[str]) -> str | None:
    """求解线性或非线性方程组。"""

    try:
        symbols = _symbols(variables)
        exprs = [sympy.sympify(eq) for eq in equations]
        return format_answer(sympy.solve(exprs, symbols, dict=True))
    except Exception:
        return None


def solve_linear_system(coefficients: Sequence[Sequence[Any]], constants: Sequence[Any]) -> str | None:
    """用矩阵方法求解线性方程组 Ax=b。"""

    try:
        matrix = sympy.Matrix(coefficients)
        vector = sympy.Matrix(constants)
        return format_answer(matrix.gauss_jordan_solve(vector)[0])
    except Exception:
        return None


def solve_inequality(inequality: Any, variable: str = "x") -> str | None:
    """求解一元不等式，返回区间解。"""

    symbol = sympy.Symbol(variable)
    try:
        expr = sympy.sympify(inequality)
        return str(sympy.solve_univariate_inequality(expr, symbol))
    except Exception:
        return None


def solve_polynomial_roots(problem: str, variable: str = "x") -> str | None:
    """求多项式根，优先返回精确根。"""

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
    """多项式除法，返回商式和余式。"""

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
    """二次式配方。"""

    symbol = sympy.Symbol(variable)
    try:
        expr = sympy.expand(sympy.sympify(expression))
        poly = sympy.Poly(expr, symbol)
        if poly.degree() != 2:
            return None
        a, b, c = poly.all_coeffs()
        completed = a * (symbol + b / (2 * a)) ** 2 + c - b**2 / (4 * a)
        return format_answer(sympy.expand(completed))
    except Exception:
        return None


def partial_fraction(problem: str, variable: str = "x") -> str | None:
    """做有理函数部分分式分解。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.apart(expr, sympy.Symbol(variable)))


def simplify_rational_function(problem: str) -> str | None:
    """有理函数化简。"""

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
    "partial_fraction",
    "simplify_rational_function",
    "normalize_algebraic_identity",
]
