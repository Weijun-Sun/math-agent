"""Deterministic numerical-analysis tools for roots, quadrature, and ODEs."""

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
    Use when a numerical root of f(x)=0 is required and both f(x) and its derivative f'(x) are available explicitly. The iteration is x_(k+1)=x_k-f(x_k)/f'(x_k). Do not use this tool without a derivative, when the derivative is zero at an iterate, or when a guaranteed bracketed root is required; the returned convergence flag must be checked.

    Args:
        function: The scalar function f(x), supplied as a callable or an expression string using only x, for example x**2 - 2.
        derivative: The scalar derivative f'(x), supplied as a callable or an expression string using only x, for example 2*x. It must match function.
        x0: The finite numerical starting value x_0 for Newton iteration; it is not required to be a bracket endpoint.
        tolerance: Positive stopping tolerance. The tool reports convergence when the change between successive iterates is smaller than this value.
        max_iter: Positive maximum number of Newton updates. If reached first, converged is False.

    Returns:
        A structured result with root, iterations, converged, and residual fields. residual is abs(f(root)); converged is False if a zero derivative or the iteration limit prevents the stopping criterion.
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
    Use when a numerical root of a continuous scalar function is bracketed on a finite interval. The method repeatedly halves [left,right] and preserves an endpoint sign change. Do not use unless the endpoint values have opposite signs or one endpoint is already a root; continuity on the interval is a mathematical assumption that this tool cannot prove.

    Args:
        function: The scalar function f(x), supplied as a callable or an expression string using only x, for example x**2 - 2.
        left: The finite lower endpoint a of the root bracket; it must be strictly less than right.
        right: The finite upper endpoint b of the root bracket; f(left)*f(right) must be nonpositive.
        tolerance: Positive stopping tolerance for the midpoint residual or half interval width.
        max_iter: Positive maximum number of bisection updates. If reached first, converged is False.

    Returns:
        A structured result with root, iterations, converged, and residual fields, where residual is abs(f(root)). A same-sign initial bracket returns converged=False and does not certify a root.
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
    Use when a numerical approximation to integral_a^b f(x) dx is required with the composite trapezoidal rule. The interval is divided into n equal subintervals.

    Args:
        function: The scalar integrand f(x), supplied as a callable or an expression string using only x, for example x**2.
        a: The finite lower integration endpoint. The implementation also supports a > b by returning a signed integral approximation.
        b: The finite upper integration endpoint.
        n: Positive integer number of equal subintervals.

    Returns:
        A floating-point approximation produced by the composite trapezoidal rule.
    """

    function = _numeric_function(function, ("x",))
    h = (b - a) / n
    return h * (0.5 * function(a) + sum(function(a + i * h) for i in range(1, n)) + 0.5 * function(b))

def simpson_rule(function: Callable[[float], float] | str, a: float, b: float, n: int) -> float | None:
    """Description:
    Use when a numerical approximation to integral_a^b f(x) dx is required with the composite Simpson rule. The interval is divided into an even number of equal subintervals.

    Args:
        function: The scalar integrand f(x), supplied as a callable or an expression string using only x, for example x**2.
        a: The finite lower integration endpoint.
        b: The finite upper integration endpoint.
        n: Positive even integer number of equal subintervals; odd n is rejected.

    Returns:
        A floating-point Simpson approximation, or None when n is odd or an input expression cannot be evaluated.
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
    Use when a numerical trajectory for the initial-value problem y'=f(x,y), y(x0)=y0 is required with the forward Euler method. Each step uses y_(k+1)=y_k+h*f(x_k,y_k).

    Args:
        function: The right-hand side f(x,y), supplied as a callable or an expression string using only x and y, for example x + y.
        x0: The initial independent-variable value x_0.
        y0: The initial dependent-variable value y_0=fixed at x0.
        h: Positive numerical step size between consecutive x values.
        steps: Positive integer number of Euler updates; the result contains steps+1 points including the initial point.

    Returns:
        An ordered list of (x_k,y_k) numerical points, beginning with (x0,y0) and containing one point after each Euler update.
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
    Use when a numerical trajectory for the initial-value problem y'=f(x,y), y(x0)=y0 is required with the classical fourth-order Runge-Kutta method. Each update combines the four standard slopes k1,k2,k3,k4.

    Args:
        function: The right-hand side f(x,y), supplied as a callable or an expression string using only x and y, for example x + y.
        x0: The initial independent-variable value x_0.
        y0: The initial dependent-variable value y_0=fixed at x0.
        h: Positive numerical step size between consecutive x values.
        steps: Positive integer number of Runge-Kutta updates; the result contains steps+1 points including the initial point.

    Returns:
        An ordered list of (x_k,y_k) numerical points, beginning with (x0,y0) and containing one point after each Runge-Kutta update.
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
