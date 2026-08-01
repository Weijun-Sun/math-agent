"""Fourier and periodic-function tools."""

from __future__ import annotations

from typing import Any

import sympy

from ..basic_common.expression_tools import parse_expression
from ..basic_common.formatter import format_answer


def angular_frequency_from_period(period: Any) -> str | None:
    """Description:
    Return omega = 2*pi/T.

    Args:
        period: The positive period of the function, written as a number or a SymPy-compatible expression.

    Returns:
        The exact result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        t = sympy.sympify(period)
        return format_answer(sympy.simplify(2 * sympy.pi / t))
    except Exception:
        return None


def period_from_angular_frequency(omega: Any) -> str | None:
    """Description:
    Return T = 2*pi/omega.

    Args:
        omega: The angular frequency, written as a number or a SymPy-compatible expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        w = sympy.sympify(omega)
        return format_answer(sympy.simplify(2 * sympy.pi / w))
    except Exception:
        return None


def fundamental_angular_frequency(period: Any) -> str | None:
    """Description:
    Return the fundamental angular frequency omega_0.

    Args:
        period: The positive period of the function, written as a number or a SymPy-compatible expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    return angular_frequency_from_period(period)


def fundamental_angular_frequency_from_half_period(half_period: Any) -> str | None:
    """Description:
    Return omega_0 = pi/L when the period is 2L.

    Args:
        half_period: Half of the positive Fourier period, written as a number or a SymPy-compatible expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        L = sympy.sympify(half_period)
        return format_answer(sympy.simplify(sympy.pi / L))
    except Exception:
        return None


def fourier_harmonic_angular_frequency(period: Any, n_value: Any) -> str | None:
    """Description:
    Return the nth harmonic angular frequency 2*pi*n/T.

    Args:
        period: The positive period of the function, written as a number or a SymPy-compatible expression.
        n_value: The numeric or symbolic positive harmonic index n.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        t = sympy.sympify(period)
        n = sympy.sympify(n_value)
        return format_answer(sympy.simplify(2 * sympy.pi * n / t))
    except Exception:
        return None


def fourier_harmonic_angular_frequency_from_half_period(half_period: Any, n_value: Any) -> str | None:
    """Description:
    Return n*pi/L when the period is 2L.

    Args:
        half_period: Half of the positive Fourier period, written as a number or a SymPy-compatible expression.
        n_value: The numeric or symbolic positive harmonic index n.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        L = sympy.sympify(half_period)
        n = sympy.sympify(n_value)
        return format_answer(sympy.simplify(sympy.pi * n / L))
    except Exception:
        return None


def fourier_series_template(period: Any, variable: str = "x") -> str | None:
    """Return the standard trigonometric Fourier series template."""

    try:
        t = sympy.sympify(period)
        x = sympy.Symbol(variable)
        n = sympy.Symbol("n", integer=True, positive=True)
        omega0 = sympy.simplify(2 * sympy.pi / t)
        template = sympy.Symbol("a0") / 2 + sympy.Symbol("an") * sympy.cos(n * omega0 * x) + sympy.Symbol("bn") * sympy.sin(n * omega0 * x)
        return format_answer(template)
    except Exception:
        return None


def fourier_series_template_on_half_period(half_period: Any, variable: str = "x") -> str | None:
    """Return the standard Fourier template on [-L, L]."""

    try:
        L = sympy.sympify(half_period)
        x = sympy.Symbol(variable)
        n = sympy.Symbol("n", integer=True, positive=True)
        template = sympy.Symbol("a0") / 2 + sympy.Symbol("an") * sympy.cos(sympy.pi * n * x / L) + sympy.Symbol("bn") * sympy.sin(sympy.pi * n * x / L)
        return format_answer(template)
    except Exception:
        return None


def is_even_function(function_expr: Any, variable: str = "x") -> bool | None:
    """Description:
    Check whether a function is even.

    Args:
        function_expr: A SymPy-compatible symbolic expression used as function expr in is even function.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        A Boolean result indicating whether the stated condition holds, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        expr = parse_expression(str(function_expr)) or sympy.sympify(function_expr)
        return sympy.simplify(expr.subs(x, -x) - expr) == 0
    except Exception:
        return None


def is_odd_function(function_expr: Any, variable: str = "x") -> bool | None:
    """Description:
    Check whether a function is odd.

    Args:
        function_expr: A SymPy-compatible symbolic expression used as function expr in is odd function.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        A Boolean result indicating whether the stated condition holds, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        expr = parse_expression(str(function_expr)) or sympy.sympify(function_expr)
        return sympy.simplify(expr.subs(x, -x) + expr) == 0
    except Exception:
        return None


def symmetric_integral_even(function_expr: Any, half_interval: Any, variable: str = "x") -> str | None:
    """Description:
    Use even symmetry: integral[-L, L] f(x) dx = 2 * integral[0, L] f(x) dx.

    Args:
        function_expr: A SymPy-compatible symbolic expression used as function expr in symmetric integral even.
        half_interval: The positive endpoint L of the symmetric interval [-L, L].
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        expr = parse_expression(str(function_expr)) or sympy.sympify(function_expr)
        L = sympy.sympify(half_interval)
        result = 2 * sympy.integrate(expr, (x, 0, L))
        return format_answer(sympy.simplify(result))
    except Exception:
        return None


def symmetric_integral_odd(function_expr: Any, half_interval: Any, variable: str = "x") -> str | None:
    """Description:
    Use odd symmetry: integral[-L, L] f(x) dx = 0.

    Args:
        function_expr: A SymPy-compatible symbolic expression used as function expr in symmetric integral odd.
        half_interval: The positive endpoint L of the symmetric interval [-L, L].
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        return format_answer(0)
    except Exception:
        return None


def cosine_product_to_sum(a: Any, b: Any) -> str | None:
    """Description:
    Apply cos(A)cos(B) product-to-sum.

    Args:
        a: The first complete angle expression A in cos(A)*cos(B).
        b: The second complete angle expression B in cos(A)*cos(B).

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        a_expr = sympy.sympify(a)
        b_expr = sympy.sympify(b)
        expr = sympy.Rational(1, 2) * (sympy.cos(a_expr + b_expr) + sympy.cos(a_expr - b_expr))
        return format_answer(expr)
    except Exception:
        return None


def cosine_product_to_sum_identity(a: Any, b: Any) -> str | None:
    """Return the product-to-sum identity directly."""

    try:
        a_expr = sympy.sympify(a)
        b_expr = sympy.sympify(b)
        expr = sympy.Rational(1, 2) * (sympy.cos(a_expr + b_expr) + sympy.cos(a_expr - b_expr))
        return format_answer(expr)
    except Exception:
        return None


def integrate_cos_product(a: Any, b: Any, variable: str = "x", lower: Any = 0, upper: Any = sympy.pi) -> str | None:
    """Description:
    Integrate cos(a*x)cos(b*x).

    Args:
        a: The frequency coefficient a in cos(a*x).
        b: The frequency coefficient b in cos(b*x).
        variable: The variable name with respect to which the operation is performed.
        lower: The lower endpoint of the interval or integration range.
        upper: The upper endpoint of the interval or integration range.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        a_expr = sympy.sympify(a)
        b_expr = sympy.sympify(b)
        expr = sympy.cos(a_expr * symbol) * sympy.cos(b_expr * symbol)
        result = sympy.integrate(expr, (symbol, sympy.sympify(lower), sympy.sympify(upper)))
        return format_answer(sympy.simplify(result))
    except Exception:
        return None


def cos_basic_period(k_value: Any) -> str | None:
    """Description:
    Return the basic period of cos(kx): 2*pi/|k|.

    Args:
        k_value: The numeric or symbolic frequency coefficient k.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        k = sympy.sympify(k_value)
        return format_answer(sympy.simplify(2 * sympy.pi / sympy.Abs(k)))
    except Exception:
        return None


def abs_cos_period(k_value: Any) -> str | None:
    """Description:
    Return the period of |cos(kx)|: pi/|k|.

    Args:
        k_value: The numeric or symbolic frequency coefficient k.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        k = sympy.sympify(k_value)
        return format_answer(sympy.simplify(sympy.pi / sympy.Abs(k)))
    except Exception:
        return None


def fourier_coefficients(function_expr: Any, period: Any, variable: str = "x") -> dict[str, str] | None:
    """Description:
    Compute Fourier coefficients on one period.

    Args:
        function_expr: A SymPy-compatible symbolic expression used as function expr in fourier coefficients.
        period: The positive period of the function, written as a number or a SymPy-compatible expression.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        A structured result containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        n = sympy.Symbol("n", integer=True, positive=True)
        f = parse_expression(str(function_expr)) or sympy.sympify(function_expr)
        t = sympy.sympify(period)
        half = t / 2
        omega0 = sympy.simplify(2 * sympy.pi / t)
        a0 = sympy.simplify(2 / t * sympy.integrate(f, (x, -half, half)))
        an = sympy.simplify(2 / t * sympy.integrate(f * sympy.cos(n * omega0 * x), (x, -half, half)))
        bn = sympy.simplify(2 / t * sympy.integrate(f * sympy.sin(n * omega0 * x), (x, -half, half)))
        return {
            "a0": format_answer(a0),
            "an": format_answer(an),
            "bn": format_answer(bn),
            "period": format_answer(t),
            "fundamental_omega": format_answer(omega0),
        }
    except Exception:
        return None


def fourier_coefficients_on_half_period(function_expr: Any, half_period: Any, variable: str = "x") -> dict[str, str] | None:
    """Description:
    Compute a0, an, bn for a general Fourier series on [-L, L].

    Args:
        function_expr: A SymPy-compatible symbolic expression used as function expr in fourier coefficients on half period.
        half_period: Half of the positive Fourier period, written as a number or a SymPy-compatible expression.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        A structured result containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        n = sympy.Symbol("n", integer=True, positive=True)
        f = parse_expression(str(function_expr)) or sympy.sympify(function_expr)
        L = sympy.sympify(half_period)
        a0 = sympy.simplify(1 / L * sympy.integrate(f, (x, -L, L)))
        an = sympy.simplify(1 / L * sympy.integrate(f * sympy.cos(sympy.pi * n * x / L), (x, -L, L)))
        bn = sympy.simplify(1 / L * sympy.integrate(f * sympy.sin(sympy.pi * n * x / L), (x, -L, L)))
        return {
            "a0": format_answer(a0),
            "an": format_answer(an),
            "bn": format_answer(bn),
            "half_period": format_answer(L),
            "period": format_answer(2 * L),
            "fundamental_omega": format_answer(sympy.pi / L),
        }
    except Exception:
        return None


def even_fourier_coefficients(function_expr: Any, period: Any, variable: str = "x") -> dict[str, str] | None:
    """Description:
    Compute the cosine coefficients for an even function.

    Args:
        function_expr: A SymPy-compatible symbolic expression used as function expr in even fourier coefficients.
        period: The positive period of the function, written as a number or a SymPy-compatible expression.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        A structured result containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
    """

    x = sympy.Symbol(variable)
    n = sympy.Symbol("n", integer=True, positive=True)
    try:
        f = parse_expression(str(function_expr)) or sympy.sympify(function_expr)
        t = sympy.sympify(period)
        half = t / 2
        a0 = sympy.simplify(4 / t * sympy.integrate(f, (x, 0, half)))
        an = sympy.simplify(4 / t * sympy.integrate(f * sympy.cos(2 * sympy.pi * n * x / t), (x, 0, half)))
        return {
            "a0": format_answer(a0),
            "an": format_answer(an),
            "period": format_answer(t),
            "fundamental_omega": format_answer(2 * sympy.pi / t),
        }
    except Exception:
        return None


def even_fourier_coefficients_on_half_period(function_expr: Any, half_period: Any, variable: str = "x") -> dict[str, str] | None:
    """Description:
    Compute the cosine coefficients for an even function on [-L, L].

    Args:
        function_expr: A SymPy-compatible symbolic expression used as function expr in even fourier coefficients on half period.
        half_period: Half of the positive Fourier period, written as a number or a SymPy-compatible expression.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        A structured result containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
    """

    x = sympy.Symbol(variable)
    n = sympy.Symbol("n", integer=True, positive=True)
    try:
        f = parse_expression(str(function_expr)) or sympy.sympify(function_expr)
        L = sympy.sympify(half_period)
        a0 = sympy.simplify(2 / L * sympy.integrate(f, (x, 0, L)))
        an = sympy.simplify(2 / L * sympy.integrate(f * sympy.cos(sympy.pi * n * x / L), (x, 0, L)))
        return {
            "a0": format_answer(a0),
            "an": format_answer(an),
            "bn": "0",
            "half_period": format_answer(L),
            "period": format_answer(2 * L),
            "fundamental_omega": format_answer(sympy.pi / L),
            "symmetry": "even",
        }
    except Exception:
        return None


def even_fourier_coefficients_report(function_expr: Any, period: Any, variable: str = "x") -> dict[str, str] | None:
    """Even-function Fourier coefficient report with bn = 0."""

    base = even_fourier_coefficients(function_expr, period, variable=variable)
    if base is None:
        return None
    base["bn"] = "0"
    base["symmetry"] = "even"
    return base


def fourier_point_substitution(series_expression: Any, value: Any, variable: str = "x") -> str | None:
    """Description:
    Substitute a point into a Fourier series expression.

    Args:
        series_expression: A SymPy-compatible symbolic expression used as series expression in fourier point substitution.
        value: The numeric or symbolic value used by this operation.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(series_expression)) or sympy.sympify(series_expression)
        x = sympy.Symbol(variable)
        return format_answer(sympy.simplify(expr.subs(x, sympy.sympify(value))))
    except Exception:
        return None


def even_fourier_series(function_expr: Any, period: Any, variable: str = "x", terms: int = 5) -> str | None:
    """Description:
    Build a truncated cosine Fourier series for an even function.

    Args:
        function_expr: A SymPy-compatible symbolic expression used as function expr in even fourier series.
        period: The positive period of the function, written as a number or a SymPy-compatible expression.
        variable: The variable name with respect to which the operation is performed.
        terms: The positive number of Fourier terms to include in the truncated series.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    x = sympy.Symbol(variable)
    n = sympy.Symbol("n", integer=True, positive=True)
    try:
        f = parse_expression(str(function_expr)) or sympy.sympify(function_expr)
        t = sympy.sympify(period)
        half = t / 2
        a0 = sympy.simplify(4 / t * sympy.integrate(f, (x, 0, half)))
        an = sympy.simplify(4 / t * sympy.integrate(f * sympy.cos(2 * sympy.pi * n * x / t), (x, 0, half)))
        series_terms = [a0 / 2]
        for k in range(1, max(1, terms) + 1):
            coeff = sympy.simplify(an.subs(n, k))
            series_terms.append(coeff * sympy.cos(2 * sympy.pi * k * x / t))
        return format_answer(sum(series_terms))
    except Exception:
        return None


def extract_fourier_series_sum_equation(series_expression: Any, substitutions: dict[Any, Any], variable: str = "x") -> dict[str, str] | None:
    """Substitute special points into a Fourier series to produce linear relations."""

    try:
        expr = parse_expression(str(series_expression)) or sympy.sympify(series_expression)
        x = sympy.Symbol(variable)
        equations = []
        for point, value in substitutions.items():
            left = sympy.simplify(expr.subs(x, sympy.sympify(point)))
            right = sympy.sympify(value)
            equations.append(f"{format_answer(left)} = {format_answer(right)}")
        return {
            "equations": "; ".join(equations),
            "note": "use these relations to solve for the target series sum",
        }
    except Exception:
        return None


def evaluate_odd_half_pi_sine(n_value: Any) -> str | None:
    """Description:
    Return sin((2n+1)pi/2) = (-1)^n.

    Args:
        n_value: The numeric or symbolic positive harmonic index n.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        n = sympy.sympify(n_value)
        return format_answer(sympy.Pow(-1, n))
    except Exception:
        return None


def simplify_alternating_fraction(n_symbol: str = "n") -> str:
    """Description:
    Simplify 1/(1+2n)+1/(1-2n).

    Args:
        n_symbol: The symbol name used for the positive integer Fourier index.

    Returns:
        The computed mathematical result as a normalized symbolic string.
    """

    n = sympy.Symbol(n_symbol)
    expr = sympy.simplify(1 / (1 + 2 * n) + 1 / (1 - 2 * n))
    return format_answer(sympy.simplify(expr))


def tan_substitution_power_form(sin_power: int, cos_power: int) -> dict[str, str] | None:
    """Description:
    Transform sin(x)^m*cos(x)^n*dx under t=tan(x).

    Args:
        sin_power: The non-negative integer exponent of the sine factor.
        cos_power: The non-negative integer exponent of the cosine factor.

    Returns:
        A structured result containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        m = sympy.sympify(sin_power)
        n = sympy.sympify(cos_power)
        t = sympy.Symbol("t")
        transformed = sympy.simplify(t**m / (1 + t**2) ** (sympy.Rational(m + n, 2) + 1))
        return {
            "substitution": "t = tan(x)",
            "sin_x": "t/sqrt(1+t**2)",
            "cos_x": "1/sqrt(1+t**2)",
            "dx": "dt/(1+t**2)",
            "transformed_integrand": format_answer(transformed),
        }
    except Exception:
        return None


def power_integral_rule(exponent: int | str, variable: str = "t") -> str | None:
    """Description:
    Power rule for integrals.

    Args:
        exponent: The numeric or symbolic exponent used by the formula.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        n = sympy.sympify(exponent)
        x = sympy.Symbol(variable)
        if sympy.simplify(n + 1) == 0:
            return format_answer(sympy.log(sympy.Abs(x)))
        return format_answer(x ** (n + 1) / (n + 1))
    except Exception:
        return None


def reciprocal_integral_rule(variable: str = "u") -> str | None:
    """Description:
    Integral of 1/u.

    Args:
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        u = sympy.Symbol(variable)
        return format_answer(sympy.log(sympy.Abs(u)))
    except Exception:
        return None


def cot_derivative_identity(variable: str = "x") -> str | None:
    """Derivative of cot(x)."""

    try:
        x = sympy.Symbol(variable)
        return format_answer(-sympy.csc(x) ** 2)
    except Exception:
        return None


def log_abs_tan_derivative_identity(variable: str = "x") -> str | None:
    """Derivative of ln|tan(x)|."""

    try:
        x = sympy.Symbol(variable)
        return format_answer(1 / (sympy.sin(x) * sympy.cos(x)))
    except Exception:
        return None


def simplify_even_fourier_frequency(period: Any, n_value: Any) -> str | None:
    """Description:
    Return n*pi/L style harmonic terms from the period.

    Args:
        period: The positive period of the function, written as a number or a SymPy-compatible expression.
        n_value: The numeric or symbolic positive harmonic index n.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        t = sympy.sympify(period)
        n = sympy.sympify(n_value)
        return format_answer(sympy.simplify(2 * sympy.pi * n / t))
    except Exception:
        return None


__all__ = [
    "angular_frequency_from_period",
    "period_from_angular_frequency",
    "fundamental_angular_frequency",
    "fundamental_angular_frequency_from_half_period",
    "fourier_harmonic_angular_frequency",
    "fourier_harmonic_angular_frequency_from_half_period",
    "fourier_series_template",
    "fourier_series_template_on_half_period",
    "is_even_function",
    "is_odd_function",
    "symmetric_integral_even",
    "symmetric_integral_odd",
    "cosine_product_to_sum",
    "cosine_product_to_sum_identity",
    "integrate_cos_product",
    "cos_basic_period",
    "abs_cos_period",
    "fourier_coefficients",
    "fourier_coefficients_on_half_period",
    "even_fourier_coefficients",
    "even_fourier_coefficients_on_half_period",
    "even_fourier_coefficients_report",
    "fourier_point_substitution",
    "even_fourier_series",
    "extract_fourier_series_sum_equation",
    "evaluate_odd_half_pi_sine",
    "simplify_alternating_fraction",
    "tan_substitution_power_form",
    "power_integral_rule",
    "reciprocal_integral_rule",
    "cot_derivative_identity",
    "log_abs_tan_derivative_identity",
    "simplify_even_fourier_frequency",
]
