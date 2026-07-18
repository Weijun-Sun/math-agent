"""通用表达式计算工具：解析、化简、代入、展开、因式分解和数值计算。"""

from __future__ import annotations

from typing import Any

import sympy

from math_tools.common.formatter import format_answer
from math_tools.common.parser import latex_to_sympy


def _safe_format(value: Any) -> str | None:
    try:
        return format_answer(value)
    except Exception:
        return None


def parse_expression(problem: str) -> sympy.Expr | None:
    """从题面或表达式文本中解析一个 SymPy 表达式。"""

    parsed = latex_to_sympy(problem)
    if parsed is not None:
        return parsed
    try:
        return sympy.sympify(problem)
    except Exception:
        return None


def compute_arithmetic(expression: str) -> str | None:
    """计算四则运算、分数、小数、整数和幂运算。"""

    expr = parse_expression(expression)
    if expr is None:
        return None
    return _safe_format(sympy.simplify(expr))


def simplify_expression(problem: str) -> str | None:
    """化简题面中的主要表达式。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    return _safe_format(sympy.simplify(expr))


def simplify_fraction(problem: str) -> str | None:
    """分式化简：约分、通分和合并同类项。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    return _safe_format(sympy.cancel(sympy.together(expr)))


def simplify_radical(problem: str) -> str | None:
    """根式化简与简单有理化。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    return _safe_format(sympy.radsimp(sympy.sqrtdenest(expr)))


def root_to_fractional_power(radicand: Any, degree: int | str = 2) -> str | None:
    """公式：n 次根号 a = a**(1/n)。"""

    try:
        expr = parse_expression(str(radicand)) or sympy.sympify(radicand)
        n = sympy.sympify(degree)
        if n == 0:
            return None
        return f"({format_answer(expr)})**(1/{format_answer(n)})"
    except Exception:
        return None


def reciprocal_root_to_fractional_power(radicand: Any, degree: int | str = 2) -> str | None:
    """公式：1/(n 次根号 a) = a**(-1/n)。"""

    try:
        expr = parse_expression(str(radicand)) or sympy.sympify(radicand)
        n = sympy.sympify(degree)
        if n == 0:
            return None
        return f"({format_answer(expr)})**(-1/{format_answer(n)})"
    except Exception:
        return None


def expand_expression(problem: str) -> str | None:
    """展开题面中的主要表达式。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    return _safe_format(sympy.expand(expr))


def factor_expression(problem: str) -> str | None:
    """因式分解题面中的主要表达式。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    return _safe_format(sympy.factor(expr))


def substitute_and_evaluate(problem: str, substitutions: dict[str, Any]) -> str | None:
    """把变量值代入表达式并计算结果。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    subs = {sympy.Symbol(name): value for name, value in substitutions.items()}
    return _safe_format(sympy.simplify(expr.subs(subs)))


def numeric_evaluate(problem: str, substitutions: dict[str, Any] | None = None, digits: int = 15) -> str | None:
    """数值计算表达式，可选变量代入。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    if substitutions:
        subs = {sympy.Symbol(name): value for name, value in substitutions.items()}
        expr = expr.subs(subs)
    try:
        return str(sympy.N(expr, digits))
    except Exception:
        return None


def absolute_value(problem: str) -> str | None:
    """计算或化简绝对值表达式。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    return _safe_format(sympy.simplify(sympy.Abs(expr)))


def sign_at_value(problem: str, variable: str, value: Any) -> str | None:
    """判断表达式在某个点的正负性。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    symbol = sympy.Symbol(variable)
    try:
        val = sympy.simplify(expr.subs(symbol, value))
        if val.is_positive:
            return "positive"
        if val.is_negative:
            return "negative"
        if val.is_zero:
            return "zero"
        return str(sympy.sign(val))
    except Exception:
        return None


def sign_intervals(problem: str, variable: str = "x") -> str | None:
    """求一元表达式的符号区间，适合简单多项式/有理式。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    symbol = sympy.Symbol(variable)
    try:
        positive = sympy.solve_univariate_inequality(expr > 0, symbol)
        negative = sympy.solve_univariate_inequality(expr < 0, symbol)
        zero = sympy.solve(sympy.Eq(expr, 0), symbol)
        return f"positive: {positive}; negative: {negative}; zero: {zero}"
    except Exception:
        return None


__all__ = [
    "parse_expression",
    "compute_arithmetic",
    "simplify_expression",
    "simplify_fraction",
    "simplify_radical",
    "root_to_fractional_power",
    "reciprocal_root_to_fractional_power",
    "expand_expression",
    "factor_expression",
    "substitute_and_evaluate",
    "numeric_evaluate",
    "absolute_value",
    "sign_at_value",
    "sign_intervals",
]
