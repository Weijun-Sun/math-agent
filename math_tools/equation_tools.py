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
        return format_answer(completed)
    except Exception:
        return None


def quadratic_coefficients(expression: Any, variable: str = "x") -> str | None:
    """提取二次式 ax**2+bx+c 的系数 (a,b,c)。"""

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
    """配方法公式：提取公因数后，一次项系数的一半 b/(2a)。"""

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
    """配方法公式：需要加减的平方数 (b/(2a))**2。"""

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
    """二次函数顶点坐标公式：(-b/(2a), c-b**2/(4a))。"""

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
    """二次判别式公式：Delta=b**2-4*a*c。"""

    try:
        a_expr = sympy.sympify(a)
        b_expr = sympy.sympify(b)
        c_expr = sympy.sympify(c)
        return format_answer(sympy.simplify(b_expr**2 - 4 * a_expr * c_expr))
    except Exception:
        return None


def quadratic_discriminant(expression: Any, variable: str = "x") -> str | None:
    """从二次式 ax**2+bx+c 计算判别式。"""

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
    """完全平方公式：(x+a)**2 或 (x-a)**2 的展开。"""

    try:
        x = sympy.Symbol(variable)
        a = sympy.Symbol(parameter)
        s = 1 if int(sign) >= 0 else -1
        return format_answer(sympy.expand((x + s * a) ** 2))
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

