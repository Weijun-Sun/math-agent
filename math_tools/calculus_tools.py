"""微积分工具：极限、求导、积分、Taylor、级数和多元微分。"""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from math_tools.common.formatter import format_answer
from math_tools.common.sympy_backend import elementary_calculus, inverse_integral_derivative
from math_tools.expression_tools import parse_expression


def limit_expr(expression: Any, variable: str = "x", point: Any = 0, direction: str = "+-") -> str | None:
    """函数极限，支持普通极限、左右极限和无穷极限。"""

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        dir_arg = direction if direction in {"+", "-"} else "+-"
        return format_answer(sympy.limit(expr, symbol, sympy.sympify(point), dir=dir_arg))
    except Exception:
        return None


def derivative(expression: Any, variable: str = "x", order: int = 1) -> str | None:
    """一阶或高阶导数。"""

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return format_answer(sympy.diff(expr, symbol, order))
    except Exception:
        return None


def implicit_derivative(equation: Any, y: str = "y", x: str = "x", order: int = 1) -> str | None:
    """隐函数求导。"""

    x_sym = sympy.Symbol(x)
    y_func = sympy.Function(y)(x_sym)
    try:
        expr = sympy.sympify(str(equation).replace(y, f"{y}({x})"))
        result = sympy.idiff(expr, y_func, x_sym, order)
        return format_answer(result)
    except Exception:
        return None


def partial_derivative(expression: Any, variable: str, order: int = 1) -> str | None:
    """偏导数。"""

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return format_answer(sympy.diff(expr, sympy.Symbol(variable), order))
    except Exception:
        return None


def gradient(expression: Any, variables: Sequence[str]) -> str | None:
    """梯度 grad f。"""

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return format_answer([sympy.diff(expr, sympy.Symbol(var)) for var in variables])
    except Exception:
        return None


def hessian_matrix(expression: Any, variables: Sequence[str]) -> str | None:
    """Hessian 矩阵。"""

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        symbols = [sympy.Symbol(var) for var in variables]
        return format_answer(sympy.hessian(expr, symbols))
    except Exception:
        return None


def critical_points(expression: Any, variables: Sequence[str]) -> str | None:
    """求驻点/临界点。"""

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        symbols = [sympy.Symbol(var) for var in variables]
        equations = [sympy.diff(expr, symbol) for symbol in symbols]
        return format_answer(sympy.solve(equations, symbols, dict=True))
    except Exception:
        return None


def classify_critical_point_2d(expression: Any, point: dict[str, Any], variables: tuple[str, str] = ("x", "y")) -> str | None:
    """二维函数临界点分类：极小、极大、鞍点或不确定。"""

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        x_sym, y_sym = [sympy.Symbol(var) for var in variables]
        f_xx = sympy.diff(expr, x_sym, 2)
        f_yy = sympy.diff(expr, y_sym, 2)
        f_xy = sympy.diff(expr, x_sym, y_sym)
        subs = {sympy.Symbol(name): value for name, value in point.items()}
        determinant = sympy.simplify((f_xx * f_yy - f_xy**2).subs(subs))
        f_xx_val = sympy.simplify(f_xx.subs(subs))
        if determinant.is_positive and f_xx_val.is_positive:
            return "relative_minimum"
        if determinant.is_positive and f_xx_val.is_negative:
            return "relative_maximum"
        if determinant.is_negative:
            return "saddle_point"
        return "inconclusive"
    except Exception:
        return None


def taylor_expand(expression: Any, variable: str = "x", point: Any = 0, order: int = 6) -> str | None:
    """Taylor/Maclaurin 展开。"""

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return format_answer(sympy.series(expr, symbol, sympy.sympify(point), order))
    except Exception:
        return None


def indefinite_integral(expression: Any, variable: str = "x") -> str | None:
    """不定积分。"""

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return format_answer(sympy.integrate(expr, symbol))
    except Exception:
        return None


def definite_integral(expression: Any, variable: str = "x", lower: Any = 0, upper: Any = 1) -> str | None:
    """定积分和反常积分。"""

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return format_answer(sympy.integrate(expr, (symbol, sympy.sympify(lower), sympy.sympify(upper))))
    except Exception:
        return None


def multiple_integral(expression: Any, bounds: Sequence[tuple[str, Any, Any]]) -> str | None:
    """二重/三重积分。bounds 格式为 [(变量, 下限, 上限), ...]。"""

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        sympy_bounds = [(sympy.Symbol(var), sympy.sympify(lower), sympy.sympify(upper)) for var, lower, upper in bounds]
        return format_answer(sympy.integrate(expr, *sympy_bounds))
    except Exception:
        return None


def series_sum(expression: Any, variable: str = "n", start: Any = 1, end: Any = sympy.oo) -> str | None:
    """数项级数求和。"""

    symbol = sympy.Symbol(variable, integer=True, positive=True)
    try:
        expr = sympy.sympify(expression, locals={variable: symbol})
        return format_answer(sympy.summation(expr, (symbol, sympy.sympify(start), sympy.sympify(end))))
    except Exception:
        return None


def convergence_test(expression: Any, variable: str = "n") -> str | None:
    """基础收敛性判别：优先尝试 SymPy 求和与比值判别。"""

    symbol = sympy.Symbol(variable, integer=True, positive=True)
    try:
        expr = sympy.sympify(expression, locals={variable: symbol})
        ratio = sympy.limit(abs(expr.subs(symbol, symbol + 1) / expr), symbol, sympy.oo)
        if ratio.is_number:
            if ratio < 1:
                return f"ratio_test: convergent, ratio={ratio}"
            if ratio > 1:
                return f"ratio_test: divergent, ratio={ratio}"
        total = sympy.summation(expr, (symbol, 1, sympy.oo))
        return f"summation: {total}"
    except Exception:
        return None


def fourier_series(expression: Any, variable: str = "x", interval: tuple[Any, Any] = (-sympy.pi, sympy.pi)) -> str | None:
    """Fourier 级数。"""

    symbol = sympy.Symbol(variable)
    try:
        expr = sympy.sympify(expression)
        return str(sympy.fourier_series(expr, (symbol, sympy.sympify(interval[0]), sympy.sympify(interval[1]))))
    except Exception:
        return None


__all__ = [
    "elementary_calculus",
    "inverse_integral_derivative",
    "limit_expr",
    "derivative",
    "implicit_derivative",
    "partial_derivative",
    "gradient",
    "hessian_matrix",
    "critical_points",
    "classify_critical_point_2d",
    "taylor_expand",
    "indefinite_integral",
    "definite_integral",
    "multiple_integral",
    "series_sum",
    "convergence_test",
    "fourier_series",
]
