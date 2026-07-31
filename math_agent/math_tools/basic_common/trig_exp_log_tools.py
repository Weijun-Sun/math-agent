"""三角、反三角、指数和对数工具。"""

from __future__ import annotations

import sympy

from .formatter import format_answer
from .expression_tools import parse_expression


def degree_to_radian(degree: int | float | str) -> str:
    """Description:
    Rewrite degree to radian.

    Args:
        degree: The angle measured in degrees, as a number or SymPy-compatible expression.

    Returns:
        The computed mathematical result as a normalized symbolic string.
    """

    return format_answer(sympy.Rational(str(degree)) * sympy.pi / 180)


def radian_to_degree(radian: str) -> str | None:
    """Description:
    Rewrite radian to degree.

    Args:
        radian: The angle in radians, written as a number or a SymPy-compatible symbolic expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(radian)
    if expr is None:
        return None
    return format_answer(sympy.simplify(expr * 180 / sympy.pi))


def simplify_trig_exp_log(problem: str) -> str | None:
    """Description:
    Simplify trig exp log.

    Args:
        problem: A mathematical expression or short problem statement containing only the information needed by this tool.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    simplified = sympy.trigsimp(sympy.powsimp(sympy.logcombine(expr, force=True), force=True))
    return format_answer(simplified)


def exact_trig_value(problem: str) -> str | None:
    """Description:
    Evaluate exact trig value.

    Args:
        problem: A mathematical expression or short problem statement containing only the information needed by this tool.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.simplify(expr))


def trig_value(function_name: str, angle: str | int | float, *, degree: bool = False) -> str | None:
    """Description:
    Exact trigonometric value.

    Args:
        function_name: The trigonometric function name: sin, cos, tan, cot, sec, or csc.
        angle: The angle to evaluate, written as a number or a SymPy-compatible symbolic expression.
        degree: Whether angle is measured in degrees. Use false when angle is in radians.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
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
    Evaluate inverse trig value.

    Args:
        function_name: The inverse trigonometric function name, such as asin, acos, or atan.
        value: The numeric or symbolic value used by this operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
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
    Rewrite cot to sin cos.

    Args:
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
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
        problem: A mathematical expression or short problem statement containing only the information needed by this tool.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.expand_log(expr, force=True))


def combine_log(problem: str) -> str | None:
    """Description:
    Combine logarithms using log laws.

    Args:
        problem: A mathematical expression or short problem statement containing only the information needed by this tool.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.logcombine(expr, force=True))


def log_product_to_sum(left: str | int | float, right: str | int | float) -> str | None:
    """Description:
    Rewrite log product to sum.

    Args:
        left: The first positive logarithm argument A in log(A*B).
        right: The second positive logarithm argument B in log(A*B).

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    left_expr = parse_expression(str(left))
    right_expr = parse_expression(str(right))
    if left_expr is None or right_expr is None:
        return None
    return format_answer(sympy.expand_log(sympy.log(left_expr * right_expr), force=True))


def log_quotient_to_difference(numerator: str | int | float, denominator: str | int | float) -> str | None:
    """Description:
    Rewrite log quotient to difference.

    Args:
        numerator: The numerator expression in SymPy-compatible text syntax.
        denominator: The denominator expression in SymPy-compatible text syntax; it must be nonzero when division is required.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    num_expr = parse_expression(str(numerator))
    den_expr = parse_expression(str(denominator))
    if num_expr is None or den_expr is None:
        return None
    return format_answer(sympy.expand_log(sympy.log(num_expr / den_expr), force=True))


def log_power_to_coefficient(base: str | int | float, exponent: str | int | float) -> str | None:
    """Description:
    Rewrite log power to coefficient.

    Args:
        base: The numeric or symbolic base expression used by the logarithmic or power identity.
        exponent: The numeric or symbolic exponent used by the formula.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    base_expr = parse_expression(str(base))
    exponent_expr = parse_expression(str(exponent))
    if base_expr is None or exponent_expr is None:
        return None
    return format_answer(sympy.expand_log(sympy.log(base_expr**exponent_expr), force=True))


def log_difference_to_quotient(left: str | int | float, right: str | int | float) -> str | None:
    """Description:
    Rewrite log difference to quotient.

    Args:
        left: The argument A of the first term log(A) in log(A) - log(B).
        right: The argument B of the second term log(B) in log(A) - log(B).

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    left_expr = parse_expression(str(left))
    right_expr = parse_expression(str(right))
    if left_expr is None or right_expr is None:
        return None
    return format_answer(sympy.logcombine(sympy.log(left_expr) - sympy.log(right_expr), force=True))


def log_coefficient_to_power(coefficient: str | int | float, base: str | int | float) -> str | None:
    """Description:
    Rewrite log coefficient to power.

    Args:
        coefficient: The numeric or symbolic coefficient used by the formula.
        base: The numeric or symbolic base expression used by the logarithmic or power identity.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    coeff = parse_expression(str(coefficient))
    base_expr = parse_expression(str(base))
    if coeff is None or base_expr is None:
        return None
    return format_answer(sympy.logcombine(coeff * sympy.log(base_expr), force=True))


def log_sum_to_product(left: str | int | float, right: str | int | float) -> str | None:
    """Description:
    Rewrite log sum to product.

    Args:
        left: The argument A of the first term log(A) in log(A) + log(B).
        right: The argument B of the second term log(B) in log(A) + log(B).

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    left_expr = parse_expression(str(left))
    right_expr = parse_expression(str(right))
    if left_expr is None or right_expr is None:
        return None
    return format_answer(sympy.logcombine(sympy.log(left_expr) + sympy.log(right_expr), force=True))


def simplify_log_expression(problem: str) -> str | None:
    """Description:
    Simplify log expression.

    Args:
        problem: A mathematical expression or short problem statement containing only the information needed by this tool.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return format_answer(sympy.simplify(sympy.logcombine(expr, force=True)))


def tan_substitution_power_form(sin_power: int, cos_power: int) -> dict[str, str] | None:
    """Description:
    Compute tan substitution power form.

    Args:
        sin_power: The non-negative integer exponent of the sine factor.
        cos_power: The non-negative integer exponent of the cosine factor.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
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
    Apply the reciprocal integral rule.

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
