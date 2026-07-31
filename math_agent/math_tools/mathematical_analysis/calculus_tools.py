"""微积分工具：极限、求导、积分、级数和多元微分。"""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from ..basic_common.expression_tools import parse_expression
from ..basic_common.formatter import format_answer
from ..basic_common.sympy_backend import elementary_calculus, inverse_integral_derivative


def limit_expr(expression: Any, variable: str = "x", point: Any = 0, direction: str = "+-") -> str | None:
    """Description:
    Compute a symbolic limit.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        point: The evaluation or expansion point, written as a number or a SymPy-compatible symbolic value.
        direction: The requested direction. For one-sided limits use + or -; use +- only when the tool supports a two-sided limit.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        dir_arg = direction if direction in {"+", "-"} else "+-"
        return format_answer(sympy.limit(expr, symbol, sympy.sympify(point), dir=dir_arg))
    except Exception:
        return None


def left_limit(expression: Any, variable: str = "x", point: Any = 0) -> str | None:
    """Description:
    Evaluate left limit.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        point: The evaluation or expansion point, written as a number or a SymPy-compatible symbolic value.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    return limit_expr(expression, variable=variable, point=point, direction="-")


def right_limit(expression: Any, variable: str = "x", point: Any = 0) -> str | None:
    """Description:
    Evaluate right limit.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        point: The evaluation or expansion point, written as a number or a SymPy-compatible symbolic value.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    return limit_expr(expression, variable=variable, point=point, direction="+")


def quotient_limit_from_limits(numerator_limit: Any, denominator_limit: Any) -> str | None:
    """Description:
    Compute the quotient of two already known limits when the denominator limit is nonzero.

    Args:
        numerator_limit: The known limit of the numerator expression.
        denominator_limit: The known nonzero limit of the denominator expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        num = sympy.sympify(numerator_limit)
        den = sympy.sympify(denominator_limit)
        if den == 0:
            return None
        return format_answer(sympy.simplify(num / den))
    except Exception:
        return None


def continuous_limit_by_substitution(expression: Any, substitutions: dict[str, Any]) -> str | None:
    """Description:
    Evaluate a limit by directly substituting the supplied variable values into a continuous expression.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        substitutions: A JSON object mapping variable names to numeric or SymPy-compatible replacement values.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        subs = {sympy.Symbol(name): sympy.sympify(value) for name, value in substitutions.items()}
        return format_answer(sympy.simplify(expr.subs(subs)))
    except Exception:
        return None


def horizontal_asymptote_limit(expression: Any, variable: str = "x", direction: str = "+") -> str | None:
    """Description:
    Evaluate horizontal asymptote limit.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        direction: The requested direction. For one-sided limits use + or -; use +- only when the tool supports a two-sided limit.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    point = sympy.oo if direction != "-" else -sympy.oo
    return limit_expr(expression, variable=variable, point=point)


def oblique_asymptote_slope(expression: Any, variable: str = "x", direction: str = "+") -> str | None:
    """Description:
    Compute the slope limit of an oblique asymptote at positive or negative infinity.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        direction: The requested direction. For one-sided limits use + or -; use +- only when the tool supports a two-sided limit.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    point = sympy.oo if direction != "-" else -sympy.oo
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return format_answer(sympy.limit(expr / symbol, symbol, point))
    except Exception:
        return None


def oblique_asymptote_intercept(expression: Any, slope: Any, variable: str = "x", direction: str = "+") -> str | None:
    """Description:
    Compute the intercept of an oblique asymptote after its slope is known.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        slope: The previously computed numeric or symbolic slope of the oblique asymptote.
        variable: The variable name with respect to which the operation is performed.
        direction: The requested direction. For one-sided limits use + or -; use +- only when the tool supports a two-sided limit.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    point = sympy.oo if direction != "-" else -sympy.oo
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        m = sympy.sympify(slope)
        return format_answer(sympy.limit(expr - m * symbol, symbol, point))
    except Exception:
        return None


def vertical_asymptote_value(expression: Any, variable: str = "x", point: Any = 0, direction: str = "+") -> str | None:
    """Description:
    Evaluate vertical asymptote value.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        point: The evaluation or expansion point, written as a number or a SymPy-compatible symbolic value.
        direction: The requested direction. For one-sided limits use + or -; use +- only when the tool supports a two-sided limit.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    return limit_expr(expression, variable=variable, point=point, direction=direction)


def is_continuous_at(expression: Any, variable: str = "x", point: Any = 0) -> bool | None:
    """Description:
    Check whether continuous at.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        point: The evaluation or expansion point, written as a number or a SymPy-compatible symbolic value.

    Returns:
        A Boolean result indicating whether the stated condition holds, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        symbol = sympy.Symbol(variable)
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        left = sympy.limit(expr, symbol, sympy.sympify(point), dir="-")
        right = sympy.limit(expr, symbol, sympy.sympify(point), dir="+")
        value = sympy.simplify(expr.subs(symbol, sympy.sympify(point)))
        return sympy.simplify(left - value) == 0 and sympy.simplify(right - value) == 0
    except Exception:
        return None


def derivative(expression: Any, variable: str = "x", order: int = 1) -> str | None:
    """Description:
    Compute an ordinary derivative.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        order: The non-negative integer order of the derivative, expansion, or operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return format_answer(sympy.diff(expr, symbol, order))
    except Exception:
        return None


def implicit_derivative(equation: Any, y: str = "y", x: str = "x", order: int = 1) -> str | None:
    """Description:
    Differentiate to obtain implicit derivative.

    Args:
        equation: An equation or zero-equality expression in SymPy-compatible text syntax.
        y: The dependent variable name in the implicit equation.
        x: The independent variable name in the implicit equation.
        order: The non-negative integer order of the derivative, expansion, or operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    x_sym = sympy.Symbol(x)
    y_func = sympy.Function(y)(x_sym)
    try:
        expr = sympy.sympify(str(equation).replace(y, f"{y}({x})"))
        result = sympy.idiff(expr, y_func, x_sym, order)
        return format_answer(result)
    except Exception:
        return None


def partial_derivative(expression: Any, variable: str, order: int = 1) -> str | None:
    """Description:
    Compute a partial derivative.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        order: The non-negative integer order of the derivative, expansion, or operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return format_answer(sympy.diff(expr, sympy.Symbol(variable), order))
    except Exception:
        return None


def product_rule_derivative(u_expr: Any, v_expr: Any, variable: str = "x") -> str | None:
    """Description:
    Differentiate to obtain product rule derivative.

    Args:
        u_expr: A SymPy-compatible symbolic expression used as u expr in product rule derivative.
        v_expr: A SymPy-compatible symbolic expression used as v expr in product rule derivative.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        u = parse_expression(str(u_expr)) or sympy.sympify(u_expr)
        v = parse_expression(str(v_expr)) or sympy.sympify(v_expr)
        result = sympy.diff(u, x) * v + u * sympy.diff(v, x)
        return format_answer(sympy.simplify(result))
    except Exception:
        return None


def power_function_derivative(exponent: Any, variable: str = "x") -> str | None:
    """Description:
    Differentiate to obtain power function derivative.

    Args:
        exponent: The numeric or symbolic exponent used by the formula.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        n = sympy.sympify(exponent)
        return format_answer(sympy.simplify(n * x ** (n - 1)))
    except Exception:
        return None


def exponential_chain_derivative(inner_expression: Any, variable: str = "x") -> str | None:
    """Description:
    Differentiate to obtain exponential chain derivative.

    Args:
        inner_expression: A SymPy-compatible symbolic expression used as inner expression in exponential chain derivative.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        inner = parse_expression(str(inner_expression)) or sympy.sympify(inner_expression)
        return format_answer(sympy.simplify(sympy.exp(inner) * sympy.diff(inner, x)))
    except Exception:
        return None


def arctan_derivative(inner_expression: Any, variable: str = "x") -> str | None:
    """Description:
    Differentiate to obtain arctan derivative.

    Args:
        inner_expression: A SymPy-compatible symbolic expression used as inner expression in arctan derivative.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        inner = parse_expression(str(inner_expression)) or sympy.sympify(inner_expression)
        result = sympy.diff(inner, x) / (1 + inner**2)
        return format_answer(sympy.simplify(result))
    except Exception:
        return None


def arccot_derivative(inner_expression: Any, variable: str = "x") -> str | None:
    """Description:
    Differentiate to obtain arccot derivative.

    Args:
        inner_expression: A SymPy-compatible symbolic expression used as inner expression in arccot derivative.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        inner = parse_expression(str(inner_expression)) or sympy.sympify(inner_expression)
        result = -sympy.trigsimp(sympy.diff(inner, x)) / (1 + inner**2)
        result = sympy.simplify(sympy.trigsimp(result.rewrite(sympy.sin)))
        result = sympy.simplify(result.subs(1 - sympy.cos(x) ** 2, sympy.sin(x) ** 2))
        return format_answer(result)
    except Exception:
        return None

def natural_log_derivative(inner_expression: Any, variable: str = "x") -> str | None:
    """Description:
    Differentiate to obtain natural log derivative.

    Args:
        inner_expression: A SymPy-compatible symbolic expression used as inner expression in natural log derivative.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        inner = parse_expression(str(inner_expression)) or sympy.sympify(inner_expression)
        return format_answer(sympy.simplify(sympy.diff(inner, x) / inner))
    except Exception:
        return None


def logarithmic_derivative_factor(expression: Any, variable: str = "x") -> str | None:
    """Description:
    Differentiate to obtain logarithmic derivative factor.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    return natural_log_derivative(expression, variable=variable)


def logarithmic_derivative(expression: Any, variable: str = "x") -> str | None:
    """Description:
    Differentiate to obtain logarithmic derivative.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        factor = parse_expression(logarithmic_derivative_factor(expr, variable=variable) or "")
        if factor is None:
            return None
        return format_answer(sympy.simplify(expr * factor))
    except Exception:
        return None


def implicit_log_derivative(function_name: str = "y", variable: str = "x") -> str | None:
    """Description:
    Differentiate to obtain implicit log derivative.

    Args:
        function_name: The dependent function name, without arguments, for example y.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        y = sympy.Function(function_name)(x)
        return str(sympy.diff(sympy.log(y), x))
    except Exception:
        return None


def chain_rule_report(expression: Any, x_map: Any, y_map: Any, outer_variables: tuple[str, str] = ("r", "theta")) -> dict[str, str] | None:
    """二元复合函数的链式法则报告。"""

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        r_sym = sympy.Symbol(outer_variables[0])
        theta_sym = sympy.Symbol(outer_variables[1])
        x_expr = parse_expression(str(x_map)) or sympy.sympify(x_map)
        y_expr = parse_expression(str(y_map)) or sympy.sympify(y_map)
        substituted = expr.subs({sympy.Symbol("x"): x_expr, sympy.Symbol("y"): y_expr})
        return {
            "expression": format_answer(substituted),
            "d_dr": format_answer(sympy.simplify(sympy.diff(substituted, r_sym))),
            "d_dtheta": format_answer(sympy.simplify(sympy.diff(substituted, theta_sym))),
        }
    except Exception:
        return None


def polar_coordinate_transform(r_value: Any, theta_value: Any) -> dict[str, str] | None:
    """Description:
    Convert polar coordinates (r, theta) to Cartesian coordinates (x, y).

    Args:
        r_value: The numeric or symbolic polar radius r.
        theta_value: The numeric or symbolic polar angle theta in radians.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        r = sympy.sympify(r_value)
        theta = sympy.sympify(theta_value)
        x = sympy.simplify(r * sympy.cos(theta))
        y = sympy.simplify(r * sympy.sin(theta))
        return {
            "x": format_answer(x),
            "y": format_answer(y),
            "dx_dr": format_answer(sympy.cos(theta)),
            "dy_dr": format_answer(sympy.sin(theta)),
            "dx_dtheta": format_answer(-r * sympy.sin(theta)),
            "dy_dtheta": format_answer(r * sympy.cos(theta)),
        }
    except Exception:
        return None


def first_partial_derivative(expression: Any, variable: str) -> str | None:
    """Description:
    Differentiate to obtain first partial derivative.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    return partial_derivative(expression, variable, order=1)


def second_partial_derivative(expression: Any, variable_x: str, variable_y: str | None = None) -> str | None:
    """Description:
    Differentiate to obtain second partial derivative.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable_x: The first differentiation variable name.
        variable_y: The optional second differentiation variable name; omit it for a repeated derivative in variable_x.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        x_sym = sympy.Symbol(variable_x)
        if variable_y is None:
            return format_answer(sympy.diff(expr, x_sym, 2))
        y_sym = sympy.Symbol(variable_y)
        return format_answer(sympy.diff(expr, x_sym, y_sym))
    except Exception:
        return None


def gradient(expression: Any, variables: Sequence[str]) -> str | None:
    """Description:
    Differentiate to obtain gradient.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variables: A JSON array of variable names in the exact order expected by the operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return format_answer([sympy.diff(expr, sympy.Symbol(var)) for var in variables])
    except Exception:
        return None


def directional_derivative(expression: Any, variables: Sequence[str], direction: Sequence[Any]) -> str | None:
    """Description:
    Differentiate to obtain directional derivative.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variables: A JSON array of variable names in the exact order expected by the operation.
        direction: The requested direction. For one-sided limits use + or -; use +- only when the tool supports a two-sided limit.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        symbols = [sympy.Symbol(var) for var in variables]
        grad = sympy.Matrix([sympy.diff(expr, symbol) for symbol in symbols])
        vec = sympy.Matrix([sympy.sympify(v) for v in direction])
        unit_vec = vec / sympy.sqrt(vec.dot(vec))
        return format_answer(sympy.simplify(grad.dot(unit_vec)))
    except Exception:
        return None


def hessian_matrix(expression: Any, variables: Sequence[str]) -> str | None:
    """Description:
    Compute a Hessian matrix.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variables: A JSON array of variable names in the exact order expected by the operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        symbols = [sympy.Symbol(var) for var in variables]
        return format_answer(sympy.hessian(expr, symbols))
    except Exception:
        return None


def hessian_determinant(expression: Any, variables: Sequence[str] = ("x", "y")) -> str | None:
    """Description:
    Compute the 2D Hessian determinant.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variables: A JSON array of variable names in the exact order expected by the operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        symbols = [sympy.Symbol(var) for var in variables]
        return format_answer(sympy.simplify(sympy.hessian(expr, symbols).det()))
    except Exception:
        return None


def laplacian(expression: Any, variables: Sequence[str]) -> str | None:
    """Description:
    Differentiate to obtain laplacian.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variables: A JSON array of variable names in the exact order expected by the operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        result = sum(sympy.diff(expr, sympy.Symbol(var), 2) for var in variables)
        return format_answer(sympy.simplify(result))
    except Exception:
        return None


def critical_points(expression: Any, variables: Sequence[str]) -> str | None:
    """Description:
    Solve first-order critical point equations.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variables: A JSON array of variable names in the exact order expected by the operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        symbols = [sympy.Symbol(var) for var in variables]
        equations = [sympy.diff(expr, symbol) for symbol in symbols]
        return format_answer(sympy.solve(equations, symbols, dict=True))
    except Exception:
        return None


def derivative_sign_at(expression: Any, variable: str = "x", value: Any = 0) -> str | None:
    """Description:
    Differentiate to obtain derivative sign at.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        value: The numeric or symbolic value used by this operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        val = sympy.simplify(sympy.diff(expr, symbol).subs(symbol, sympy.sympify(value)))
        if val.is_positive:
            return "positive"
        if val.is_negative:
            return "negative"
        if val.is_zero:
            return "zero"
        return format_answer(sympy.sign(val))
    except Exception:
        return None


def monotonicity_from_derivative_sign(sign_value: Any) -> str | None:
    """Description:
    Infer increasing, decreasing, or stationary behavior from a known first-derivative sign.

    Args:
        sign_value: The known sign of the derivative, represented by a positive, negative, or zero value.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    text = str(sign_value).lower()
    if text in {"positive", "+", ">0"}:
        return "increasing"
    if text in {"negative", "-", "<0"}:
        return "decreasing"
    if text in {"zero", "0"}:
        return "flat"
    try:
        value = sympy.sympify(sign_value)
        if value.is_positive:
            return "increasing"
        if value.is_negative:
            return "decreasing"
        if value.is_zero:
            return "flat"
        return None
    except Exception:
        return None


def second_derivative_sign_at(expression: Any, variable: str = "x", value: Any = 0) -> str | None:
    """Description:
    Differentiate to obtain second derivative sign at.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        value: The numeric or symbolic value used by this operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        val = sympy.simplify(sympy.diff(expr, symbol, 2).subs(symbol, sympy.sympify(value)))
        if val.is_positive:
            return "positive"
        if val.is_negative:
            return "negative"
        if val.is_zero:
            return "zero"
        return format_answer(sympy.sign(val))
    except Exception:
        return None


def concavity_from_second_derivative_sign(sign_value: Any) -> str | None:
    """Description:
    Infer concave-up, concave-down, or inconclusive behavior from a known second-derivative sign.

    Args:
        sign_value: The known sign of the derivative, represented by a positive, negative, or zero value.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    text = str(sign_value).lower()
    if text in {"positive", "+", ">0"}:
        return "concave_up"
    if text in {"negative", "-", "<0"}:
        return "concave_down"
    if text in {"zero", "0"}:
        return "candidate_inflection"
    try:
        value = sympy.sympify(sign_value)
        if value.is_positive:
            return "concave_up"
        if value.is_negative:
            return "concave_down"
        if value.is_zero:
            return "candidate_inflection"
        return None
    except Exception:
        return None


def inflection_candidates(expression: Any, variable: str = "x") -> str | None:
    """Description:
    Solve where the second derivative is zero to obtain candidate inflection points.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return format_answer(sympy.solve(sympy.diff(expr, symbol, 2), symbol))
    except Exception:
        return None


def critical_point_report_2d(
    expression: Any,
    point: dict[str, Any],
    variables: tuple[str, str] = ("x", "y"),
) -> dict[str, Any] | None:
    """把二维临界点判别所需的量一次性整理出来。"""

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        x_sym, y_sym = [sympy.Symbol(var) for var in variables]
        x0 = sympy.sympify(point.get(variables[0], point.get("x")))
        y0 = sympy.sympify(point.get(variables[1], point.get("y")))
        subs = {x_sym: x0, y_sym: y0}

        fx = sympy.diff(expr, x_sym)
        fy = sympy.diff(expr, y_sym)
        fxx = sympy.diff(expr, x_sym, 2)
        fyy = sympy.diff(expr, y_sym, 2)
        fxy = sympy.diff(expr, x_sym, y_sym)
        d_value = sympy.simplify((fxx * fyy - fxy**2).subs(subs))
        fxx_value = sympy.simplify(fxx.subs(subs))
        grad_value = [sympy.simplify(fx.subs(subs)), sympy.simplify(fy.subs(subs))]

        if d_value.is_positive and fxx_value.is_positive:
            classification = "relative_minimum"
        elif d_value.is_positive and fxx_value.is_negative:
            classification = "relative_maximum"
        elif d_value.is_negative:
            classification = "saddle_point"
        elif d_value == 0:
            classification = "inconclusive"
        else:
            classification = "unknown"

        return {
            "point": {variables[0]: format_answer(x0), variables[1]: format_answer(y0)},
            "fx": format_answer(fx),
            "fy": format_answer(fy),
            "fxx": format_answer(fxx),
            "fyy": format_answer(fyy),
            "fxy": format_answer(fxy),
            "gradient_at_point": format_answer(grad_value),
            "hessian_determinant_at_point": format_answer(d_value),
            "fxx_at_point": format_answer(fxx_value),
            "classification": classification,
        }
    except Exception:
        return None


def axis_path_probe_2d(
    expression: Any,
    point: dict[str, Any],
    variables: tuple[str, str] = ("x", "y"),
) -> dict[str, str] | None:
    """Description:
    Evaluate a two-variable function along the two coordinate-axis paths through a given point when the Hessian test is inconclusive.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        point: A JSON object mapping the two variable names to the coordinates of the point, for example {"x": 0, "y": 0}.
        variables: A JSON array of variable names in the exact order expected by the operation.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        x_sym, y_sym = [sympy.Symbol(var) for var in variables]
        u = sympy.Symbol("_u")
        v = sympy.Symbol("_v")
        x0 = sympy.sympify(point.get(variables[0], point.get("x")))
        y0 = sympy.sympify(point.get(variables[1], point.get("y")))
        f0 = sympy.simplify(expr.subs({x_sym: x0, y_sym: y0}))
        along_x_axis = sympy.simplify(expr.subs({x_sym: x0 + u, y_sym: y0}) - f0)
        along_y_axis = sympy.simplify(expr.subs({x_sym: x0, y_sym: y0 + v}) - f0)
        return {
            "f_at_point": format_answer(f0),
            "along_x_axis_offset": format_answer(along_x_axis),
            "along_y_axis_offset": format_answer(along_y_axis),
            "note": "offset variables _u and _v represent small perturbations along the two axes",
        }
    except Exception:
        return None


def classify_critical_point_2d(expression: Any, point: dict[str, Any], variables: tuple[str, str] = ("x", "y")) -> str | None:
    """Description:
    Classify a specified two-dimensional critical point as a local minimum, local maximum, saddle point, or inconclusive case.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        point: A JSON object mapping the two variable names to the coordinates of the critical point.
        variables: A JSON array of variable names in the exact order expected by the operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    report = critical_point_report_2d(expression, point, variables=variables)
    if report is None:
        return None
    return report["classification"]


def taylor_expand(expression: Any, variable: str = "x", point: Any = 0, order: int = 6) -> str | None:
    """Description:
    Taylor expansion around a point.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        point: The evaluation or expansion point, written as a number or a SymPy-compatible symbolic value.
        order: The non-negative integer order of the derivative, expansion, or operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return format_answer(sympy.series(expr, symbol, sympy.sympify(point), order))
    except Exception:
        return None


def maclaurin_sin(variable: str = "x", order: int = 7) -> str | None:
    """Description:
    Return the sine Maclaurin expansion through the requested truncation order.

    Args:
        variable: The variable name with respect to which the operation is performed.
        order: The non-negative integer order of the derivative, expansion, or operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        return format_answer(sympy.series(sympy.sin(x), x, 0, max(2, int(order))))
    except Exception:
        return None


def maclaurin_cos(variable: str = "x", order: int = 7) -> str | None:
    """Description:
    Return the cosine Maclaurin expansion through the requested truncation order.

    Args:
        variable: The variable name with respect to which the operation is performed.
        order: The non-negative integer order of the derivative, expansion, or operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        return format_answer(sympy.series(sympy.cos(x), x, 0, max(2, int(order))))
    except Exception:
        return None


def little_o_ratio_limit(remainder_expression: Any, variable: str = "x", power: int = 1, point: Any = 0) -> str | None:
    """Description:
    Evaluate the ratio limit used to test whether a remainder is little-o of a specified power.

    Args:
        remainder_expression: A SymPy-compatible symbolic expression used as remainder expression in little o ratio limit.
        variable: The variable name with respect to which the operation is performed.
        power: The integer exponent used in the asymptotic ratio or power operation.
        point: The evaluation or expansion point, written as a number or a SymPy-compatible symbolic value.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        expr = parse_expression(str(remainder_expression)) or sympy.sympify(remainder_expression)
        return format_answer(sympy.limit(expr / (x - sympy.sympify(point)) ** int(power), x, sympy.sympify(point)))
    except Exception:
        return None


def equivalent_one_minus_cos(variable: str = "x") -> str | None:
    """Description:
    Return the leading equivalent x**2/2 for 1 - cos(x) near zero.

    Args:
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        return format_answer(x**2 / 2)
    except Exception:
        return None


def equivalent_x_minus_sin(variable: str = "x") -> str | None:
    """Description:
    Return the leading equivalent x**3/6 for x - sin(x) near zero.

    Args:
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        return format_answer(x**3 / 6)
    except Exception:
        return None


def leading_term(expression: Any, variable: str = "x", point: Any = 0, order: int = 8) -> str | None:
    """Description:
    Return the lowest-order nonzero term of a Taylor expansion near the specified point.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        point: The evaluation or expansion point, written as a number or a SymPy-compatible symbolic value.
        order: The non-negative integer order of the derivative, expansion, or operation.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        p = sympy.sympify(point)
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        shifted = sympy.simplify(expr.subs(x, x + p)) if p != 0 else expr
        series_expr = sympy.series(shifted, x, 0, max(2, int(order))).removeO()
        return format_answer(sympy.simplify(series_expr.as_leading_term(x)))
    except Exception:
        return None


def lhopital_once(numerator: Any, denominator: Any, variable: str = "x") -> str | None:
    """Description:
    Apply one L'Hopital transformation by differentiating the supplied numerator and denominator once.

    Args:
        numerator: The numerator expression in SymPy-compatible text syntax.
        denominator: The denominator expression in SymPy-compatible text syntax; it must be nonzero when division is required.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x = sympy.Symbol(variable)
        num = parse_expression(str(numerator)) or sympy.sympify(numerator)
        den = parse_expression(str(denominator)) or sympy.sympify(denominator)
        den_derivative = sympy.diff(den, x)
        if sympy.simplify(den_derivative) == 0:
            return None
        return format_answer(sympy.simplify(sympy.diff(num, x) / den_derivative))
    except Exception:
        return None

def indefinite_integral(expression: Any, variable: str = "x") -> str | None:
    """Description:
    Compute an indefinite integral.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return format_answer(sympy.integrate(expr, symbol))
    except Exception:
        return None


def definite_integral(expression: Any, variable: str = "x", lower: Any = 0, upper: Any = 1) -> str | None:
    """Description:
    Compute a definite integral.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        lower: The lower endpoint of the interval or integration range.
        upper: The upper endpoint of the interval or integration range.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return format_answer(sympy.integrate(expr, (symbol, sympy.sympify(lower), sympy.sympify(upper))))
    except Exception:
        return None


def multiple_integral(expression: Any, bounds: Sequence[tuple[str, Any, Any]]) -> str | None:
    """Description:
    Compute an iterated multiple integral.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        bounds: A JSON array of integration bounds; each bound is [variable, lower, upper] in integration order.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        sympy_bounds = [(sympy.Symbol(var), sympy.sympify(lower), sympy.sympify(upper)) for var, lower, upper in bounds]
        return format_answer(sympy.integrate(expr, *sympy_bounds))
    except Exception:
        return None


def rectangle_double_integral(
    expression: Any,
    x_bounds: tuple[Any, Any],
    y_bounds: tuple[Any, Any],
    x_var: str = "x",
    y_var: str = "y",
) -> str | None:
    """Description:
    Integrate using rectangle double integral.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        x_bounds: A two-element JSON array [lower, upper] for the x variable.
        y_bounds: A two-element JSON array [lower, upper] for the y variable.
        x_var: The variable name representing the x coordinate.
        y_var: The variable name representing the y coordinate.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        x = sympy.Symbol(x_var)
        y = sympy.Symbol(y_var)
        result = sympy.integrate(
            expr,
            (x, sympy.sympify(x_bounds[0]), sympy.sympify(x_bounds[1])),
            (y, sympy.sympify(y_bounds[0]), sympy.sympify(y_bounds[1])),
        )
        return format_answer(sympy.simplify(result))
    except Exception:
        return None


def iterated_integral(
    expression: Any,
    inner_bound: tuple[str, Any, Any],
    outer_bound: tuple[str, Any, Any],
) -> str | None:
    """Description:
    Integrate using iterated integral.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        inner_bound: A three-element JSON array [variable, lower, upper] for the inner integral.
        outer_bound: A three-element JSON array [variable, lower, upper] for the outer integral.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        inner_var, inner_lower, inner_upper = inner_bound
        outer_var, outer_lower, outer_upper = outer_bound
        inner_symbol = sympy.Symbol(inner_var)
        outer_symbol = sympy.Symbol(outer_var)
        inner_value = sympy.integrate(expr, (inner_symbol, sympy.sympify(inner_lower), sympy.sympify(inner_upper)))
        result = sympy.integrate(inner_value, (outer_symbol, sympy.sympify(outer_lower), sympy.sympify(outer_upper)))
        return format_answer(sympy.simplify(result))
    except Exception:
        return None


def fubini_rectangle_report(
    expression: Any,
    x_bounds: tuple[Any, Any],
    y_bounds: tuple[Any, Any],
    variables: tuple[str, str] = ("x", "y"),
) -> dict[str, str | bool] | None:
    """矩形区域上的 Fubini 累次积分报告。"""

    try:
        x_var, y_var = variables
        dy_dx = iterated_integral(expression, (y_var, y_bounds[0], y_bounds[1]), (x_var, x_bounds[0], x_bounds[1]))
        dx_dy = iterated_integral(expression, (x_var, x_bounds[0], x_bounds[1]), (y_var, y_bounds[0], y_bounds[1]))
        if dy_dx is None or dx_dy is None:
            return None
        return {
            "order_dy_dx": dy_dx,
            "order_dx_dy": dx_dy,
            "same_value": dy_dx == dx_dy,
            "region": f"[{x_bounds[0]}, {x_bounds[1]}] x [{y_bounds[0]}, {y_bounds[1]}]",
        }
    except Exception:
        return None


def log_derivative_substitution_report(integrand: Any, denominator: Any, variable: str = "y") -> dict[str, str] | None:
    """识别 integrand = c * g'(y)/g(y) 的凑微分积分。"""

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(integrand)) or sympy.sympify(integrand)
        denom = parse_expression(str(denominator)) or sympy.sympify(denominator)
        derivative_denom = sympy.diff(denom, symbol)
        coefficient = sympy.simplify(expr / (derivative_denom / denom))
        if symbol in coefficient.free_symbols:
            return None
        antiderivative = sympy.simplify(coefficient * sympy.log(denom))
        return {
            "u": format_answer(denom),
            "du": format_answer(derivative_denom),
            "coefficient": format_answer(coefficient),
            "antiderivative": format_answer(antiderivative),
        }
    except Exception:
        return None


def log_linear_antiderivative(linear_expr: Any, variable: str = "x") -> str | None:
    """Description:
    Differentiate to obtain log linear antiderivative.

    Args:
        linear_expr: A SymPy-compatible symbolic expression used as linear expr in log linear antiderivative.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(linear_expr)) or sympy.sympify(linear_expr)
        return format_answer(sympy.integrate(sympy.log(expr), symbol))
    except Exception:
        return None


def newton_leibniz(antiderivative: Any, variable: str, lower: Any, upper: Any) -> str | None:
    """Description:
    Evaluate F(upper) - F(lower) for a supplied antiderivative F.

    Args:
        antiderivative: The antiderivative expression F(variable) used in the Newton-Leibniz evaluation.
        variable: The variable name with respect to which the operation is performed.
        lower: The lower endpoint of the interval or integration range.
        upper: The upper endpoint of the interval or integration range.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        expr = parse_expression(str(antiderivative)) or sympy.sympify(antiderivative)
        result = expr.subs(symbol, sympy.sympify(upper)) - expr.subs(symbol, sympy.sympify(lower))
        return format_answer(sympy.simplify(result))
    except Exception:
        return None


def reciprocal_derivative_identity(coefficient: Any = 1, variable: str = "x") -> str | None:
    """m/x 类型表达式的导数模板。"""

    try:
        x = sympy.Symbol(variable)
        coeff = sympy.sympify(coefficient)
        return format_answer(sympy.simplify(-coeff / x**2))
    except Exception:
        return None


def series_sum(expression: Any, variable: str = "n", start: Any = 1, end: Any = sympy.oo) -> str | None:
    """Description:
    Compute a symbolic series sum.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        start: The lower summation index or starting value, written as a number or a SymPy-compatible expression.
        end: The upper summation index or ending value; use the SymPy-compatible string oo for positive infinity.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable, integer=True, positive=True)
    try:
        expr = sympy.sympify(expression, locals={variable: symbol})
        return format_answer(sympy.summation(expr, (symbol, sympy.sympify(start), sympy.sympify(end))))
    except Exception:
        return None


def successive_ratio_limit(term: Any, variable: str = "n") -> str | None:
    """Description:
    Evaluate successive ratio limit.

    Args:
        term: The sequence or series term as a SymPy-compatible expression in the declared index variable.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable, integer=True, positive=True)
    try:
        expr = sympy.sympify(term, locals={variable: symbol})
        ratio = sympy.Abs(expr.subs(symbol, symbol + 1) / expr)
        return format_answer(sympy.limit(ratio, symbol, sympy.oo))
    except Exception:
        return None


def successive_inverse_ratio_limit(term: Any, variable: str = "n") -> str | None:
    """Description:
    Evaluate successive inverse ratio limit.

    Args:
        term: The sequence or series term as a SymPy-compatible expression in the declared index variable.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable, integer=True, positive=True)
    try:
        expr = sympy.sympify(term, locals={variable: symbol})
        ratio = sympy.Abs(expr / expr.subs(symbol, symbol + 1))
        return format_answer(sympy.limit(ratio, symbol, sympy.oo))
    except Exception:
        return None


def root_test_limit(term: Any, variable: str = "n") -> str | None:
    """Description:
    Evaluate root test limit.

    Args:
        term: The sequence or series term as a SymPy-compatible expression in the declared index variable.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable, integer=True, positive=True)
    try:
        expr = sympy.sympify(term, locals={variable: symbol})
        root_expr = sympy.Abs(expr) ** (sympy.Integer(1) / symbol)
        return format_answer(sympy.limit(root_expr, symbol, sympy.oo))
    except Exception:
        return None


def radius_from_limit(limit_value: Any) -> str | None:
    """Description:
    Derive radius from limit.

    Args:
        limit_value: The numeric or symbolic limit value used to derive the requested quantity.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        value = sympy.sympify(limit_value)
        if value == 0:
            return format_answer(sympy.oo)
        if value in {sympy.oo, -sympy.oo, sympy.zoo}:
            return format_answer(0)
        return format_answer(sympy.simplify(1 / value))
    except Exception:
        return None


def absolute_term(term: Any, variable: str = "n") -> str | None:
    """Description:
    Return the absolute value of a sequence or series term.

    Args:
        term: The sequence or series term as a SymPy-compatible expression in the declared index variable.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable, integer=True, positive=True)
    try:
        expr = sympy.sympify(term, locals={variable: symbol})
        return format_answer(sympy.Abs(expr))
    except Exception:
        return None


def alternating_term_limit(positive_term: Any, variable: str = "n") -> str | None:
    """Description:
    Evaluate alternating term limit.

    Args:
        positive_term: The non-negative magnitude term of the alternating series as a SymPy-compatible expression.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable, integer=True, positive=True)
    try:
        expr = sympy.sympify(positive_term, locals={variable: symbol})
        return format_answer(sympy.limit(expr, symbol, sympy.oo))
    except Exception:
        return None


def successive_difference(term: Any, variable: str = "n") -> str | None:
    """Description:
    Compute b_(n+1) - b_n for a supplied sequence term.

    Args:
        term: The sequence or series term as a SymPy-compatible expression in the declared index variable.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable, integer=True, positive=True)
    try:
        expr = sympy.sympify(term, locals={variable: symbol})
        return format_answer(sympy.simplify(expr.subs(symbol, symbol + 1) - expr))
    except Exception:
        return None


def comparison_quotient(term: Any, comparator: Any, variable: str = "n") -> str | None:
    """Description:
    Divide a target sequence term by a comparison sequence term.

    Args:
        term: The sequence or series term as a SymPy-compatible expression in the declared index variable.
        comparator: The comparison sequence term as a SymPy-compatible expression in the same index variable.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable, integer=True, positive=True)
    try:
        expr = sympy.sympify(term, locals={variable: symbol})
        comp = sympy.sympify(comparator, locals={variable: symbol})
        return format_answer(sympy.simplify(expr / comp))
    except Exception:
        return None


def comparison_difference(term: Any, comparator: Any, variable: str = "n") -> str | None:
    """Description:
    Subtract a comparison sequence term from the target sequence term.

    Args:
        term: The sequence or series term as a SymPy-compatible expression in the declared index variable.
        comparator: The comparison sequence term as a SymPy-compatible expression in the same index variable.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable, integer=True, positive=True)
    try:
        expr = sympy.sympify(term, locals={variable: symbol})
        comp = sympy.sympify(comparator, locals={variable: symbol})
        return format_answer(sympy.simplify(expr - comp))
    except Exception:
        return None


def improper_integral_to_infinity(function_expr: Any, variable: str = "x", lower: Any = 1) -> str | None:
    """Description:
    Rewrite improper integral to infinity.

    Args:
        function_expr: A SymPy-compatible symbolic expression used as function expr in improper integral to infinity.
        variable: The variable name with respect to which the operation is performed.
        lower: The lower endpoint of the interval or integration range.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable, positive=True)
    try:
        expr = sympy.sympify(function_expr, locals={variable: symbol})
        return format_answer(sympy.integrate(expr, (symbol, sympy.sympify(lower), sympy.oo)))
    except Exception:
        return None


def open_convergence_interval(radius: Any, variable: str = "x", center: Any = 0) -> str | None:
    """Description:
    Return the open interval |x - center| < radius before endpoint testing.

    Args:
        radius: The numeric or symbolic convergence radius R.
        variable: The variable name with respect to which the operation is performed.
        center: The numeric or symbolic center of the interval or expansion.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        r = sympy.sympify(radius)
        c = sympy.sympify(center)
        return f"{format_answer(c - r)} < {variable} < {format_answer(c + r)}"
    except Exception:
        return None


def convergence_test(expression: Any, variable: str = "n") -> str | None:
    """Description:
    Apply a basic ratio test and, when needed, symbolic summation to a series term.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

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
    """Description:
    Construct a symbolic Fourier series for a function on a supplied interval.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variable: The variable name with respect to which the operation is performed.
        interval: A two-element JSON array [lower, upper].

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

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
    "left_limit",
    "right_limit",
    "quotient_limit_from_limits",
    "continuous_limit_by_substitution",
    "is_continuous_at",
    "derivative",
    "implicit_derivative",
    "partial_derivative",
    "first_partial_derivative",
    "second_partial_derivative",
    "product_rule_derivative",
    "power_function_derivative",
    "exponential_chain_derivative",
    "arctan_derivative",
    "arccot_derivative",
    "natural_log_derivative",
    "logarithmic_derivative_factor",
    "logarithmic_derivative",
    "implicit_log_derivative",
    "chain_rule_report",
    "polar_coordinate_transform",
    "gradient",
    "directional_derivative",
    "hessian_matrix",
    "hessian_determinant",
    "laplacian",
    "critical_points",
    "derivative_sign_at",
    "monotonicity_from_derivative_sign",
    "second_derivative_sign_at",
    "concavity_from_second_derivative_sign",
    "inflection_candidates",
    "critical_point_report_2d",
    "axis_path_probe_2d",
    "classify_critical_point_2d",
    "taylor_expand",
    "horizontal_asymptote_limit",
    "vertical_asymptote_value",
    "oblique_asymptote_slope",
    "oblique_asymptote_intercept",
    "maclaurin_sin",
    "maclaurin_cos",
    "little_o_ratio_limit",
    "equivalent_one_minus_cos",
    "equivalent_x_minus_sin",
    "leading_term",
    "lhopital_once",
    "indefinite_integral",
    "definite_integral",
    "multiple_integral",
    "rectangle_double_integral",
    "iterated_integral",
    "fubini_rectangle_report",
    "log_derivative_substitution_report",
    "log_linear_antiderivative",
    "newton_leibniz",
    "reciprocal_derivative_identity",
    "series_sum",
    "successive_ratio_limit",
    "successive_inverse_ratio_limit",
    "root_test_limit",
    "radius_from_limit",
    "absolute_term",
    "alternating_term_limit",
    "successive_difference",
    "comparison_quotient",
    "comparison_difference",
    "improper_integral_to_infinity",
    "open_convergence_interval",
    "convergence_test",
    "fourier_series",
]
