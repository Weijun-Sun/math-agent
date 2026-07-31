"""Numerical Analysis tools (????)."""

from __future__ import annotations

from typing import Callable

import sympy


def _numeric_function(
    value: Callable[..., float] | str,
    variables: tuple[str, ...],
) -> Callable[..., float]:
    """Convert a native-tool expression string into a numerical callable."""

    if callable(value):
        return value
    symbols = tuple(sympy.Symbol(name) for name in variables)
    expression = sympy.sympify(str(value), locals=dict(zip(variables, symbols)))
    unexpected = expression.free_symbols.difference(symbols)
    if unexpected:
        names = ", ".join(sorted(str(symbol) for symbol in unexpected))
        raise ValueError(f"unexpected function variables: {names}")
    compiled = sympy.lambdify(symbols, expression, modules="math")
    return lambda *args: float(compiled(*args))

def newton_iteration(function: Callable[[float], float] | str, derivative: Callable[[float], float] | str, x0: float, *, tolerance: float = 1e-8, max_iter: int = 50) -> dict[str, float | int | bool]:
    """Description:
    Approximate a root with Newton's method using explicit function and derivative expressions in x.

    Args:
        function: A numerical function expression as a string. Use only the variables documented for this tool and SymPy-compatible syntax such as x**2 - 1.
        derivative: The derivative function expression as a string in x, using SymPy-compatible syntax such as 2*x.
        x0: The numerical initial x value or initial root estimate.
        tolerance: A positive numerical stopping tolerance.
        max_iter: The maximum positive number of numerical iterations.

    Returns:
        A JSON object containing the computed fields described above.
    """

    function = _numeric_function(function, ("x",))
    derivative = _numeric_function(derivative, ("x",))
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

def bisection_method(function: Callable[[float], float] | str, left: float, right: float, *, tolerance: float = 1e-8, max_iter: int = 100) -> dict[str, float | int | bool]:
    """Description:
    Approximate a root by bisection on an interval whose endpoint function values have opposite signs.

    Args:
        function: A numerical function expression as a string. Use only the variables documented for this tool and SymPy-compatible syntax such as x**2 - 1.
        left: The numerical left endpoint of the root bracket.
        right: The numerical right endpoint of the root bracket.
        tolerance: A positive numerical stopping tolerance.
        max_iter: The maximum positive number of numerical iterations.

    Returns:
        A JSON object containing the computed fields described above.
    """

    function = _numeric_function(function, ("x",))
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

def trapezoidal_rule(function: Callable[[float], float] | str, a: float, b: float, n: int) -> float:
    """Description:
    Approximate a definite integral with the composite trapezoidal rule over n equal subintervals.

    Args:
        function: A numerical function expression as a string. Use only the variables documented for this tool and SymPy-compatible syntax such as x**2 - 1.
        a: The numerical lower integration endpoint.
        b: The numerical upper integration endpoint.
        n: The positive number of equal subintervals.

    Returns:
        The computed numerical result.
    """

    function = _numeric_function(function, ("x",))
    h = (b - a) / n
    return h * (0.5 * function(a) + sum(function(a + i * h) for i in range(1, n)) + 0.5 * function(b))

def simpson_rule(function: Callable[[float], float] | str, a: float, b: float, n: int) -> float | None:
    """Description:
    Approximate a definite integral with the composite Simpson rule using a positive even number of subintervals.

    Args:
        function: A numerical function expression as a string. Use only the variables documented for this tool and SymPy-compatible syntax such as x**2 - 1.
        a: The numerical lower integration endpoint.
        b: The numerical upper integration endpoint.
        n: The positive even number of equal subintervals.

    Returns:
        The computed numerical result, or None when the input cannot be parsed or the operation is not applicable.
    """

    if n % 2:
        return None
    function = _numeric_function(function, ("x",))
    h = (b - a) / n
    odd = sum(function(a + i * h) for i in range(1, n, 2))
    even = sum(function(a + i * h) for i in range(2, n, 2))
    return h / 3 * (function(a) + function(b) + 4 * odd + 2 * even)

def euler_method(function: Callable[[float, float], float] | str, x0: float, y0: float, h: float, steps: int) -> list[tuple[float, float]]:
    """Description:
    Approximate the initial-value problem y' = f(x, y) with the forward Euler method.

    Args:
        function: A numerical function expression as a string. Use only the variables documented for this tool and SymPy-compatible syntax such as x**2 - 1.
        x0: The numerical initial x value or initial root estimate.
        y0: The numerical initial y value.
        h: The positive numerical step size.
        steps: The positive integer number of numerical integration or ODE steps.

    Returns:
        A JSON array containing the computed values described above.
    """

    function = _numeric_function(function, ("x", "y"))
    x, y = float(x0), float(y0)
    points = [(x, y)]
    for _ in range(steps):
        y = y + h * function(x, y)
        x = x + h
        points.append((x, y))
    return points

def runge_kutta_4(function: Callable[[float, float], float] | str, x0: float, y0: float, h: float, steps: int) -> list[tuple[float, float]]:
    """Description:
    Approximate the initial-value problem y' = f(x, y) with the classical fourth-order Runge-Kutta method.

    Args:
        function: A numerical function expression as a string. Use only the variables documented for this tool and SymPy-compatible syntax such as x**2 - 1.
        x0: The numerical initial x value or initial root estimate.
        y0: The numerical initial y value.
        h: The positive numerical step size.
        steps: The positive integer number of numerical integration or ODE steps.

    Returns:
        A JSON array containing the computed values described above.
    """

    function = _numeric_function(function, ("x", "y"))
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
    "newton_iteration",
    "bisection_method",
    "trapezoidal_rule",
    "simpson_rule",
    "euler_method",
    "runge_kutta_4",
]
