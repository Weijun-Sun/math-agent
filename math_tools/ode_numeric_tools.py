"""微分方程与数值分析工具：ODE、Newton、数值积分和数值 ODE。"""

from __future__ import annotations

from typing import Callable

import sympy

from math_tools.common.formatter import format_answer


def solve_ode_equation(equation: str, function_name: str = "y", variable: str = "x") -> str | None:
    """符号求解常微分方程，适合可被 SymPy dsolve 识别的题。"""

    x = sympy.Symbol(variable)
    y = sympy.Function(function_name)
    try:
        expr = sympy.sympify(equation.replace(f"{function_name}'", f"Derivative({function_name}({variable}), {variable})"))
        return format_answer(sympy.dsolve(expr, y(x)))
    except Exception:
        return None


def solve_constant_coefficient_ode(coefficients: list[int | float], rhs: int | float = 0, function_name: str = "y", variable: str = "x") -> str | None:
    """高阶常系数线性齐次/非齐次 ODE 辅助求解。coefficients 从最高阶到零阶。"""

    x = sympy.Symbol(variable)
    y = sympy.Function(function_name)
    try:
        order = len(coefficients) - 1
        lhs = sum(sympy.sympify(coef) * (sympy.diff(y(x), x, order - idx) if order - idx else y(x)) for idx, coef in enumerate(coefficients))
        return format_answer(sympy.dsolve(sympy.Eq(lhs, rhs), y(x)))
    except Exception:
        return None


def laplace_transform_expr(expression: str, variable: str = "t", target: str = "s") -> str | None:
    """Laplace 变换。"""

    t = sympy.Symbol(variable)
    s = sympy.Symbol(target)
    try:
        return format_answer(sympy.laplace_transform(sympy.sympify(expression), t, s, noconds=True))
    except Exception:
        return None


def inverse_laplace_transform_expr(expression: str, variable: str = "s", target: str = "t") -> str | None:
    """逆 Laplace 变换。"""

    s = sympy.Symbol(variable)
    t = sympy.Symbol(target)
    try:
        return format_answer(sympy.inverse_laplace_transform(sympy.sympify(expression), s, t))
    except Exception:
        return None


def newton_iteration(function: Callable[[float], float], derivative: Callable[[float], float], x0: float, *, tolerance: float = 1e-8, max_iter: int = 50) -> dict[str, float | int | bool]:
    """Newton 迭代求根。"""

    x = float(x0)
    for iteration in range(1, max_iter + 1):
        fx = function(x)
        dfx = derivative(x)
        if dfx == 0:
            return {"root": x, "iterations": iteration, "converged": False, "residual": abs(fx)}
        x_next = x - fx / dfx
        if abs(x_next - x) < tolerance:
            return {"root": x_next, "iterations": iteration, "converged": True, "residual": abs(function(x_next))}
        x = x_next
    return {"root": x, "iterations": max_iter, "converged": False, "residual": abs(function(x))}


def bisection_method(function: Callable[[float], float], left: float, right: float, *, tolerance: float = 1e-8, max_iter: int = 100) -> dict[str, float | int | bool]:
    """二分法求根。"""

    a, b = float(left), float(right)
    fa, fb = function(a), function(b)
    if fa * fb > 0:
        return {"root": a, "iterations": 0, "converged": False, "residual": abs(fa)}
    mid = a
    for iteration in range(1, max_iter + 1):
        mid = (a + b) / 2
        fm = function(mid)
        if abs(fm) < tolerance or abs(b - a) / 2 < tolerance:
            return {"root": mid, "iterations": iteration, "converged": True, "residual": abs(fm)}
        if fa * fm <= 0:
            b, fb = mid, fm
        else:
            a, fa = mid, fm
    return {"root": mid, "iterations": max_iter, "converged": False, "residual": abs(function(mid))}


def trapezoidal_rule(function: Callable[[float], float], a: float, b: float, n: int) -> float:
    """复合梯形公式。"""

    h = (b - a) / n
    return h * (0.5 * function(a) + sum(function(a + i * h) for i in range(1, n)) + 0.5 * function(b))


def simpson_rule(function: Callable[[float], float], a: float, b: float, n: int) -> float | None:
    """复合 Simpson 公式，n 必须为偶数。"""

    if n % 2:
        return None
    h = (b - a) / n
    odd = sum(function(a + i * h) for i in range(1, n, 2))
    even = sum(function(a + i * h) for i in range(2, n, 2))
    return h / 3 * (function(a) + function(b) + 4 * odd + 2 * even)


def euler_method(function: Callable[[float, float], float], x0: float, y0: float, h: float, steps: int) -> list[tuple[float, float]]:
    """Euler 方法求 ODE 数值解 y'=f(x,y)。"""

    x, y = float(x0), float(y0)
    points = [(x, y)]
    for _ in range(steps):
        y = y + h * function(x, y)
        x = x + h
        points.append((x, y))
    return points


def runge_kutta_4(function: Callable[[float, float], float], x0: float, y0: float, h: float, steps: int) -> list[tuple[float, float]]:
    """四阶 Runge-Kutta 方法。"""

    x, y = float(x0), float(y0)
    points = [(x, y)]
    for _ in range(steps):
        k1 = function(x, y)
        k2 = function(x + h / 2, y + h * k1 / 2)
        k3 = function(x + h / 2, y + h * k2 / 2)
        k4 = function(x + h, y + h * k3)
        y = y + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        x = x + h
        points.append((x, y))
    return points


__all__ = [
    "solve_ode_equation",
    "solve_constant_coefficient_ode",
    "laplace_transform_expr",
    "inverse_laplace_transform_expr",
    "newton_iteration",
    "bisection_method",
    "trapezoidal_rule",
    "simpson_rule",
    "euler_method",
    "runge_kutta_4",
]
