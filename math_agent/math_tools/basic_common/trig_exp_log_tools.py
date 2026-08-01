"""三角、反三角、指数和对数工具。"""

from __future__ import annotations

import sympy

from .formatter import format_answer
from .expression_tools import parse_expression


def degree_to_radian(degree: int | float | str) -> str:
    """Description:
    Convert one angle from degrees to an exact radian expression.

    Args:
        degree: A numeric or SymPy-compatible angle measured in degrees.

    Returns:
        A normalized symbolic result string.
    """

    return format_answer(sympy.Rational(str(degree)) * sympy.pi / 180)


def radian_to_degree(radian: str) -> str | None:
    """Description:
    Convert one angle from radians to a simplified degree expression.

    Args:
        radian: One angle expression measured in radians, written in SymPy or supported LaTeX syntax.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(radian)
    if expr is None:
        return None
    return format_answer(sympy.simplify(expr * 180 / sympy.pi))


def simplify_trig_exp_log(problem: str) -> str | None:
    """Description:
    Simplify a symbolic expression containing trigonometric, exponential, or logarithmic terms using standard SymPy identities. Do not use for solving equations or numerical approximation.

    Args:
        problem: One parseable symbolic expression; include all terms in the requested identity and no surrounding prose.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    simplified = sympy.trigsimp(sympy.powsimp(sympy.logcombine(expr, force=True), force=True))
    return format_answer(simplified)


def exact_trig_value(problem: str) -> str | None:
    """Description:
    Evaluate a trigonometric expression exactly, preserving radicals and rational multiples of pi where possible.

    Args:
        problem: One trigonometric expression in SymPy or supported LaTeX syntax, such as sin(pi/6).

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.simplify(expr))


def trig_value(function_name: str, angle: str | int | float, *, degree: bool = False) -> str | None:
    """Description:
    Evaluate one supported trigonometric function exactly at a supplied angle.

    Args:
        function_name: One of sin, cos, tan, cot, sec, or csc; case-insensitive.
        angle: The angle expression. Use radians by default, or provide a numeric degree value when degree is true.
        degree: True if angle is measured in degrees; false if angle is measured in radians. Defaults to false.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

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
    """Description:
    Evaluate one inverse trigonometric function on a supplied argument using its principal real branch when applicable.

    Args:
        function_name: One supported name: arcsin, arccos, arctan, or arccot.
        value: The numeric or symbolic argument. For real arcsin/arccos, use a value in [-1, 1].

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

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


def csc_square_identity(variable: str = "x") -> str | None:
    """恒等式：csc(x)**2 = 1/sin(x)**2。"""

    try:
        x = sympy.Symbol(variable)
        return format_answer(1 / sympy.sin(x) ** 2)
    except Exception:
        return None


def cot_to_sin_cos(variable: str = "x") -> str | None:
    """Description:
    Rewrite cot(variable) as cos(variable)/sin(variable) for a symbolic identity.

    Args:
        variable: The symbol used as the argument of cot; defaults to x.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        return format_answer(sympy.cos(x) / sympy.sin(x))
    except Exception:
        return None


def pythagorean_identity(variable: str = "x") -> str | None:
    """恒等式：sin(x)**2 + cos(x)**2 = 1。"""

    try:
        x = sympy.Symbol(variable)
        return format_answer(sympy.simplify(sympy.sin(x) ** 2 + sympy.cos(x) ** 2))
    except Exception:
        return None

def expand_log(problem: str) -> str | None:
    """Description:
    Expand logarithms using log laws.

    Args:
        problem: One logarithmic expression whose products, quotients, or powers should be expanded. Positivity assumptions may be required for equality over the reals.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.expand_log(expr, force=True))


def combine_log(problem: str) -> str | None:
    """Description:
    Combine logarithms using log laws.

    Args:
        problem: One sum or difference of logarithms to combine. The usual real-log positivity conditions must hold for the identity to be valid.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.logcombine(expr, force=True))


def log_product_to_sum(left: str | int | float, right: str | int | float) -> str | None:
    """Description:
    Apply log(A*B)=log(A)+log(B) to two positive logarithm arguments.

    Args:
        left: The first positive logarithm argument A in log(A*B).
        right: The second positive logarithm argument B in log(A*B).

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    left_expr = parse_expression(str(left))
    right_expr = parse_expression(str(right))
    if left_expr is None or right_expr is None:
        return None
    return format_answer(sympy.expand_log(sympy.log(left_expr * right_expr), force=True))


def log_quotient_to_difference(numerator: str | int | float, denominator: str | int | float) -> str | None:
    """Description:
    Apply log(A/B)=log(A)-log(B) to positive numerator and denominator arguments.

    Args:
        numerator: The numerator expression in SymPy-compatible text syntax.
        denominator: The denominator expression in SymPy-compatible text syntax; it must be nonzero when division is required.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    num_expr = parse_expression(str(numerator))
    den_expr = parse_expression(str(denominator))
    if num_expr is None or den_expr is None:
        return None
    return format_answer(sympy.expand_log(sympy.log(num_expr / den_expr), force=True))


def log_power_to_coefficient(base: str | int | float, exponent: str | int | float) -> str | None:
    """Description:
    Apply log(A**b)=b*log(A) to a positive base expression and an exponent.

    Args:
        base: The numeric or symbolic base expression used by the logarithmic or power identity.
        exponent: The numeric or symbolic exponent used by the formula.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    base_expr = parse_expression(str(base))
    exponent_expr = parse_expression(str(exponent))
    if base_expr is None or exponent_expr is None:
        return None
    return format_answer(sympy.expand_log(sympy.log(base_expr**exponent_expr), force=True))


def log_difference_to_quotient(left: str | int | float, right: str | int | float) -> str | None:
    """Description:
    Apply log(A)-log(B)=log(A/B) to two positive logarithm arguments.

    Args:
        left: The argument A of the first term log(A) in log(A) - log(B).
        right: The argument B of the second term log(B) in log(A) - log(B).

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    left_expr = parse_expression(str(left))
    right_expr = parse_expression(str(right))
    if left_expr is None or right_expr is None:
        return None
    return format_answer(sympy.logcombine(sympy.log(left_expr) - sympy.log(right_expr), force=True))


def log_coefficient_to_power(coefficient: str | int | float, base: str | int | float) -> str | None:
    """Description:
    Apply c*log(A)=log(A**c) to a coefficient and a positive logarithm argument.

    Args:
        coefficient: The numeric or symbolic coefficient used by the formula.
        base: The numeric or symbolic base expression used by the logarithmic or power identity.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    coeff = parse_expression(str(coefficient))
    base_expr = parse_expression(str(base))
    if coeff is None or base_expr is None:
        return None
    return format_answer(sympy.logcombine(coeff * sympy.log(base_expr), force=True))


def log_sum_to_product(left: str | int | float, right: str | int | float) -> str | None:
    """Description:
    Apply log(A)+log(B)=log(A*B) to two positive logarithm arguments.

    Args:
        left: The argument A of the first term log(A) in log(A) + log(B).
        right: The argument B of the second term log(B) in log(A) + log(B).

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    left_expr = parse_expression(str(left))
    right_expr = parse_expression(str(right))
    if left_expr is None or right_expr is None:
        return None
    return format_answer(sympy.logcombine(sympy.log(left_expr) + sympy.log(right_expr), force=True))


def simplify_log_expression(problem: str) -> str | None:
    """Description:
    Simplify one logarithmic expression by applying logarithm combination and algebraic simplification.

    Args:
        problem: One parseable logarithmic expression; real-domain identities require positive log arguments.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.simplify(sympy.logcombine(expr, force=True)))


def tan_substitution_power_form(sin_power: int, cos_power: int) -> dict[str, str] | None:
    """Description:
    Rewrite sin(x)**m*cos(x)**n dx using t=tan(x), including the transformed integrand and substitution relations.

    Args:
        sin_power: A non-negative integer m in sin(x)**m.
        cos_power: A non-negative integer n in cos(x)**n.

    Returns:
        A mapping with substitution, sin_x, cos_x, dx, and transformed_integrand fields, or None when the exponents are invalid.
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
    Apply the power integral rule.

    Args:
        exponent: The numeric or symbolic exponent n in the integrand variable**n.
        variable: The integration variable; defaults to t. If n=-1, the result is log(abs(variable)).

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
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
    Apply the reciprocal integral rule.

    Args:
        variable: The integration variable in the reciprocal integrand 1/variable; defaults to u.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        u = sympy.Symbol(variable)
        return format_answer(sympy.log(sympy.Abs(u)))
    except Exception:
        return None


def cot_derivative_identity(variable: str = "x", coefficient: int | float | str = 1) -> str | None:
    """cot(x) 的导数。"""

    try:
        x = sympy.Symbol(variable)
        coeff = sympy.sympify(coefficient)
        return format_answer(-coeff * sympy.csc(x) ** 2)
    except Exception:
        return None


def log_abs_tan_derivative_identity(variable: str = "x") -> str | None:
    """ln|tan(x)| 的导数。"""

    try:
        x = sympy.Symbol(variable)
        return format_answer(1 / (sympy.sin(x) * sympy.cos(x)))
    except Exception:
        return None


__all__ = [
    "degree_to_radian",
    "radian_to_degree",
    "simplify_trig_exp_log",
    "exact_trig_value",
    "trig_value",
    "inverse_trig_value",
    "csc_square_identity",
    "cot_to_sin_cos",
    "pythagorean_identity",
    "expand_log",
    "combine_log",
    "log_product_to_sum",
    "log_quotient_to_difference",
    "log_power_to_coefficient",
    "log_difference_to_quotient",
    "log_coefficient_to_power",
    "log_sum_to_product",
    "simplify_log_expression",
    "tan_substitution_power_form",
    "power_integral_rule",
    "reciprocal_integral_rule",
    "cot_derivative_identity",
    "log_abs_tan_derivative_identity",
]
