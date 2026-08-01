"""通用表达式计算工具：解析、化简、代入、展开、因式分解和数值计算。"""

from __future__ import annotations

from typing import Any

import sympy

from .formatter import format_answer
from .parser import latex_to_sympy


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
    """Description:
    Compute exact arithmetic, powers, and other fully specified numeric or symbolic expressions. Use for a closed calculation; do not pass a word problem or an equation that requires solving.

    Args:
        expression: One numeric or symbolic expression in SymPy-compatible syntax, using explicit operators such as ** for powers.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(expression)
    if expr is None:
        return None
    return _safe_format(sympy.simplify(expr))


def simplify_expression(problem: str) -> str | None:
    """Description:
    Simplify one complete symbolic expression without changing its mathematical value. Use for algebraic simplification, not expansion, factoring, numerical approximation, or equation solving.

    Args:
        problem: One parseable expression in SymPy or supported LaTeX syntax. Do not include a full word problem, an equation to solve, or prose outside the expression.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return _safe_format(sympy.simplify(expr))


def simplify_fraction(problem: str) -> str | None:
    """Description:
    Combine and cancel a rational expression while preserving its symbolic form. Use when the input is a quotient or contains rational subexpressions; do not use for decimal approximation.

    Args:
        problem: One rational expression in SymPy or supported LaTeX syntax. Denominators must be nonzero on the intended domain.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return _safe_format(sympy.cancel(sympy.together(expr)))


def cancel_fraction(expression: Any) -> str | None:
    """Description:
    Cancel common symbolic factors in one rational expression while preserving its mathematical value on the original domain.

    Args:
        expression: One rational expression in SymPy-compatible syntax. Any denominator must be nonzero on the intended domain.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(str(expression))
    if expr is None:
        return None
    return _safe_format(sympy.cancel(expr))


def cancel_numerator_denominator(numerator: Any, denominator: Any) -> str | None:
    """Description:
    Cancel common symbolic factors between an explicit numerator and denominator.

    Args:
        numerator: The numerator expression in SymPy-compatible text syntax.
        denominator: The denominator expression in SymPy-compatible text syntax; it must be nonzero when division is required.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        num = parse_expression(str(numerator)) or sympy.sympify(numerator)
        den = parse_expression(str(denominator)) or sympy.sympify(denominator)
        if den == 0:
            return None
        return _safe_format(sympy.cancel(num / den))
    except Exception:
        return None


def simplify_radical(problem: str) -> str | None:
    """Description:
    Simplify radicals and rationalize suitable denominators in one symbolic expression. Use for radical algebra, not numerical approximation.

    Args:
        problem: One expression containing radicals, written in SymPy or supported LaTeX syntax.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return _safe_format(sympy.radsimp(sympy.sqrtdenest(expr)))


def root_to_fractional_power(radicand: Any, degree: int | str = 2) -> str | None:
    """Description:
    Rewrite the degree-th root of a radicand as a fractional power radicand**(1/degree).

    Args:
        radicand: The numeric or symbolic expression inside the root.
        degree: A nonzero positive root degree; use 2 for a square root.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(radicand)) or sympy.sympify(radicand)
        n = sympy.sympify(degree)
        if n == 0:
            return None
        return f"({format_answer(expr)})**(1/{format_answer(n)})"
    except Exception:
        return None


def reciprocal_root_to_fractional_power(radicand: Any, degree: int | str = 2) -> str | None:
    """Description:
    Rewrite the reciprocal of the degree-th root as radicand**(-1/degree).

    Args:
        radicand: The numeric or symbolic expression inside the root.
        degree: A nonzero positive root degree; use 2 for a reciprocal square root.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(radicand)) or sympy.sympify(radicand)
        n = sympy.sympify(degree)
        if n == 0:
            return None
        return f"({format_answer(expr)})**(-1/{format_answer(n)})"
    except Exception:
        return None


def expand_expression(problem: str) -> str | None:
    """Description:
    Expand products, powers, and polynomial expressions without factoring or solving them.

    Args:
        problem: One numeric or symbolic expression in SymPy or supported LaTeX syntax; do not include a full word problem.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return _safe_format(sympy.expand(expr))


def distribute_expand(expression: Any) -> str | None:
    """Description:
    Expand products and integer powers in a symbolic expression.

    Args:
        expression: One product or power expression in SymPy-compatible syntax, using ** for powers and explicit multiplication.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(str(expression))
    if expr is None:
        return None
    return _safe_format(sympy.expand(expr))


def factor_expression(problem: str) -> str | None:
    """Description:
    Factor a polynomial or algebraic expression into multiplicative factors. Use for factorization, not for root solving or numerical evaluation.

    Args:
        problem: One polynomial or symbolic expression in SymPy or supported LaTeX syntax.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return _safe_format(sympy.factor(expr))


def factor_common(expression: Any) -> str | None:
    """Description:
    Factor a symbolic expression and expose common multiplicative factors. Use for polynomial or algebraic factorization, not for merely collecting terms or solving for roots.

    Args:
        expression: One polynomial or symbolic expression in SymPy-compatible syntax, using ** for powers and explicit multiplication where needed.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(str(expression))
    if expr is None:
        return None
    return _safe_format(sympy.factor(expr))


def collect_factor(expression: Any, factor: Any) -> str | None:
    """Description:
    Collect terms of a symbolic expression with respect to a supplied factor.

    Args:
        expression: One symbolic expression in SymPy-compatible syntax.
        factor: The exact symbolic expression whose powers should be collected.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        fac = parse_expression(str(factor)) or sympy.sympify(factor)
        return _safe_format(sympy.collect(expr, fac))
    except Exception:
        return None


def substitute_and_evaluate(problem: str, substitutions: dict[str, Any]) -> str | None:
    """Description:
    Substitute named values into a symbolic expression and simplify the resulting expression. Use when the requested operation is evaluation after replacement, not symbolic substitution alone.

    Args:
        problem: One expression containing the variables to replace, written in SymPy or supported LaTeX syntax.
        substitutions: A mapping from variable names to numeric values or SymPy-compatible replacement expressions. Keys must match symbols in problem.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    subs = {sympy.Symbol(name): value for name, value in substitutions.items()}
    return _safe_format(sympy.simplify(expr.subs(subs)))


def direct_substitution(expression: Any, substitutions: dict[str, Any]) -> str | None:
    """Description:
    Substitute values into an expression.

    Args:
        expression: One expression to transform, written in SymPy-compatible syntax with explicit operators such as ** for powers.
        substitutions: A mapping from variable names to numeric values or SymPy-compatible replacement expressions. This tool does not require every symbol to be replaced.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(str(expression))
    if expr is None:
        return None
    try:
        subs = {sympy.Symbol(name): sympy.sympify(value) for name, value in substitutions.items()}
        return _safe_format(expr.subs(subs))
    except Exception:
        return None


def numeric_evaluate(problem: str, substitutions: dict[str, Any] | None = None, digits: int = 15) -> str | None:
    """Description:
    Evaluate a parseable expression to a decimal approximation. Use when a numerical value is requested rather than an exact symbolic form.

    Args:
        problem: One expression in SymPy or supported LaTeX syntax; it must become numerically evaluable after substitutions.
        substitutions: An optional mapping from variable names to numeric or SymPy-compatible replacement values applied before evaluation.
        digits: A positive integer precision passed to SymPy numerical evaluation.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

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


def rational_number(numerator: Any, denominator: Any = 1) -> str | None:
    """Description:
    Construct and simplify an exact rational number from a numerator and denominator.

    Args:
        numerator: The numerator expression in SymPy-compatible text syntax.
        denominator: The denominator expression in SymPy-compatible text syntax; it must be nonzero when division is required.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        den = sympy.sympify(denominator)
        if den == 0:
            return None
        return _safe_format(sympy.Rational(numerator, denominator))
    except Exception:
        try:
            num = sympy.sympify(numerator)
            den = sympy.sympify(denominator)
            if den == 0:
                return None
            return _safe_format(sympy.simplify(num / den))
        except Exception:
            return None


def rational_add(left: Any, right: Any) -> str | None:
    """Description:
    Add two rational or symbolic expressions and simplify the result.

    Args:
        left: The first numeric, rational, or symbolic addend in SymPy-compatible syntax.
        right: The second numeric, rational, or symbolic addend in SymPy-compatible syntax.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        return _safe_format(sympy.simplify(sympy.sympify(left) + sympy.sympify(right)))
    except Exception:
        return None


def rational_divide(numerator: Any, denominator: Any) -> str | None:
    """Description:
    Divide a numerator expression by a nonzero denominator and simplify the quotient.

    Args:
        numerator: The numerator expression in SymPy-compatible text syntax.
        denominator: The denominator expression in SymPy-compatible text syntax; it must be nonzero when division is required.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        den = sympy.sympify(denominator)
        if den == 0:
            return None
        return _safe_format(sympy.simplify(sympy.sympify(numerator) / den))
    except Exception:
        return None


def decimal_approximation(expression: Any, digits: int = 15) -> str | None:
    """Description:
    Evaluate a symbolic expression to the requested number of decimal digits.

    Args:
        expression: One numeric or symbolic expression in SymPy-compatible syntax.
        digits: A positive integer precision passed to SymPy numerical evaluation; defaults to 15.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        expr = parse_expression(str(expression)) or sympy.sympify(expression)
        return str(expr.evalf(digits))
    except Exception:
        return None


def absolute_value(problem: str) -> str | None:
    """Description:
    Evaluate the absolute value of one real or symbolic expression. Use for an explicit absolute-value request, not for solving an absolute-value equation or inequality.

    Args:
        problem: One expression inside the absolute value, written in SymPy or supported LaTeX syntax.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

    expr = parse_expression(problem)
    if expr is None:
        return None
    return _safe_format(sympy.simplify(sympy.Abs(expr)))


def sign_at_value(problem: str, variable: str, value: Any) -> str | None:
    """Description:
    Determine whether a one-variable expression is positive, negative, or zero after substituting one value.

    Args:
        problem: One expression containing variable, written in SymPy or supported LaTeX syntax.
        variable: The exact symbol name to replace in problem.
        value: The numeric or symbolic value substituted for variable; it must make the expression evaluable.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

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
    """Description:
    Determine the intervals on which a one-variable expression is positive, negative, or zero.

    Args:
        problem: One real-valued expression in the declared variable, written in SymPy or supported LaTeX syntax.
        variable: The exact real symbol whose positive, negative, and zero sets are requested.

    Returns:
        A normalized symbolic result string, or None when the input cannot be parsed or the operation is not applicable.
    """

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
    "cancel_fraction",
    "cancel_numerator_denominator",
    "simplify_radical",
    "root_to_fractional_power",
    "reciprocal_root_to_fractional_power",
    "expand_expression",
    "distribute_expand",
    "factor_expression",
    "factor_common",
    "collect_factor",
    "substitute_and_evaluate",
    "direct_substitution",
    "numeric_evaluate",
    "rational_number",
    "rational_add",
    "rational_divide",
    "decimal_approximation",
    "absolute_value",
    "sign_at_value",
    "sign_intervals",
]
