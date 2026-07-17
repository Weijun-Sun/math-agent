"""三角、反三角、指数和对数工具。"""

from __future__ import annotations

import sympy

from math_tools.expression_tools import parse_expression
from math_tools.common.formatter import format_answer


def degree_to_radian(degree: int | float | str) -> str:
    """角度转弧度。"""

    return format_answer(sympy.Rational(str(degree)) * sympy.pi / 180)


def radian_to_degree(radian: str) -> str | None:
    """弧度转角度。"""

    expr = parse_expression(radian)
    if expr is None:
        return None
    return format_answer(sympy.simplify(expr * 180 / sympy.pi))


def simplify_trig_exp_log(problem: str) -> str | None:
    """化简三角、指数、对数混合表达式。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    simplified = sympy.trigsimp(sympy.powsimp(sympy.logcombine(expr, force=True), force=True))
    return format_answer(simplified)


def exact_trig_value(problem: str) -> str | None:
    """计算常见角度的三角函数精确值。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.simplify(expr))


def trig_value(function_name: str, angle: str | int | float, *, degree: bool = False) -> str | None:
    """计算 sin/cos/tan/cot/sec/csc 的精确值。"""

    funcs = {
        "sin": sympy.sin,
        "cos": sympy.cos,
        "tan": sympy.tan,
        "cot": sympy.cot,
        "sec": sympy.sec,
        "csc": sympy.csc,
    }
    func = funcs.get(function_name.lower())
    if func is None:
        return None
    arg = sympy.Rational(str(angle)) * sympy.pi / 180 if degree else parse_expression(str(angle))
    if arg is None:
        return None
    return format_answer(sympy.simplify(func(arg)))


def inverse_trig_value(function_name: str, value: str | int | float) -> str | None:
    """计算 arcsin/arccos/arctan/arccot 的主值。"""

    funcs = {
        "arcsin": sympy.asin,
        "arccos": sympy.acos,
        "arctan": sympy.atan,
        "arccot": sympy.acot,
    }
    func = funcs.get(function_name.lower())
    expr = parse_expression(str(value))
    if func is None or expr is None:
        return None
    return format_answer(sympy.simplify(func(expr)))


def expand_log(problem: str) -> str | None:
    """展开对数表达式。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.expand_log(expr, force=True))


def combine_log(problem: str) -> str | None:
    """合并对数表达式。"""

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.logcombine(expr, force=True))


__all__ = [
    "degree_to_radian",
    "radian_to_degree",
    "simplify_trig_exp_log",
    "exact_trig_value",
    "trig_value",
    "inverse_trig_value",
    "expand_log",
    "combine_log",
]
