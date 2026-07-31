"""概率论工具：离散分布、连续分布和基础统计量。"""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from ..basic_common.formatter import format_answer


def conditional_probability(p_a_and_b: Any, p_b: Any) -> str | None:
    """Description:
    Compute P(A|B).

    Args:
        p_a_and_b: The joint probability P(A and B), written as a number or a SymPy-compatible expression.
        p_b: The probability P(B), written as a number or a SymPy-compatible expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        return format_answer(sympy.simplify(sympy.sympify(p_a_and_b) / sympy.sympify(p_b)))
    except Exception:
        return None


def total_probability(part_probabilities: Sequence[Any], conditional_probabilities: Sequence[Any]) -> str | None:
    """Description:
    Compute a total probability from aligned partition and conditional probabilities.

    Args:
        part_probabilities: A JSON array of partition-event probabilities P(B_i).
        conditional_probabilities: A JSON array of aligned conditional probabilities P(A|B_i).

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        total = sum(sympy.sympify(p) * sympy.sympify(c) for p, c in zip(part_probabilities, conditional_probabilities))
        return format_answer(sympy.simplify(total))
    except Exception:
        return None


def bayes_probability(prior: Any, likelihood: Any, evidence: Any) -> str | None:
    """Description:
    Compute a posterior probability as prior*likelihood/evidence.

    Args:
        prior: The prior probability, written as a number or a SymPy-compatible expression.
        likelihood: The conditional likelihood, written as a number or a SymPy-compatible expression.
        evidence: The marginal evidence probability, written as a number or a SymPy-compatible expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        return format_answer(sympy.simplify(sympy.sympify(prior) * sympy.sympify(likelihood) / sympy.sympify(evidence)))
    except Exception:
        return None


def are_independent(p_a: Any, p_b: Any, p_a_and_b: Any) -> bool | None:
    """Description:
    Check whether independent.

    Args:
        p_a: The probability P(A), written as a number or a SymPy-compatible expression.
        p_b: The probability P(B), written as a number or a SymPy-compatible expression.
        p_a_and_b: The joint probability P(A and B), written as a number or a SymPy-compatible expression.

    Returns:
        A Boolean result indicating whether the stated condition holds, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        return sympy.simplify(sympy.sympify(p_a) * sympy.sympify(p_b) - sympy.sympify(p_a_and_b)) == 0
    except Exception:
        return None


def expectation_discrete(values: Sequence[Any], probabilities: Sequence[Any]) -> str | None:
    """Description:
    Compute discrete expectation.

    Args:
        values: A JSON array of numeric or SymPy-compatible symbolic values.
        probabilities: A JSON array of probabilities aligned positionally with the corresponding values or events.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        result = sum(sympy.sympify(x) * sympy.sympify(p) for x, p in zip(values, probabilities))
        return format_answer(sympy.simplify(result))
    except Exception:
        return None


def variance_discrete(values: Sequence[Any], probabilities: Sequence[Any]) -> str | None:
    """Description:
    Compute discrete variance.

    Args:
        values: A JSON array of numeric or SymPy-compatible symbolic values.
        probabilities: A JSON array of probabilities aligned positionally with the corresponding values or events.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        mean = sum(sympy.sympify(x) * sympy.sympify(p) for x, p in zip(values, probabilities))
        second = sum(sympy.sympify(x) ** 2 * sympy.sympify(p) for x, p in zip(values, probabilities))
        return format_answer(sympy.simplify(second - mean**2))
    except Exception:
        return None


def covariance_discrete(x_values: Sequence[Any], y_values: Sequence[Any], probabilities: Sequence[Any]) -> str | None:
    """Description:
    Compute covariance for aligned pairs of discrete values and probabilities.

    Args:
        x_values: A JSON array of values required as x values by covariance discrete.
        y_values: A JSON array of values required as y values by covariance discrete.
        probabilities: A JSON array of probabilities aligned positionally with the corresponding values or events.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        ex = sum(sympy.sympify(x) * sympy.sympify(p) for x, p in zip(x_values, probabilities))
        ey = sum(sympy.sympify(y) * sympy.sympify(p) for y, p in zip(y_values, probabilities))
        exy = sum(sympy.sympify(x) * sympy.sympify(y) * sympy.sympify(p) for x, y, p in zip(x_values, y_values, probabilities))
        return format_answer(sympy.simplify(exy - ex * ey))
    except Exception:
        return None


def bernoulli_stats(p: Any) -> dict[str, str] | None:
    """Description:
    Compute the mean and variance for bernoulli.

    Args:
        p: A probability value in [0, 1], or a SymPy-compatible probability expression.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        p_val = sympy.sympify(p)
        return {"mean": format_answer(p_val), "variance": format_answer(p_val * (1 - p_val))}
    except Exception:
        return None


def binomial_stats(n: Any, p: Any) -> dict[str, str] | None:
    """Description:
    Compute the mean and variance for binomial.

    Args:
        n: The non-negative integer number of Bernoulli trials.
        p: A probability value in [0, 1], or a SymPy-compatible probability expression.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        n_val = sympy.sympify(n)
        p_val = sympy.sympify(p)
        return {"mean": format_answer(n_val * p_val), "variance": format_answer(n_val * p_val * (1 - p_val))}
    except Exception:
        return None


def poisson_stats(lam: Any) -> dict[str, str] | None:
    """Description:
    Compute the mean and variance for poisson.

    Args:
        lam: The positive Poisson rate parameter, written as a number or a SymPy-compatible expression.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        value = sympy.sympify(lam)
        return {"mean": format_answer(value), "variance": format_answer(value)}
    except Exception:
        return None


def uniform_continuous_stats(a: Any, b: Any) -> dict[str, str] | None:
    """Description:
    Compute the mean and variance for uniform continuous.

    Args:
        a: The lower endpoint a of the uniform distribution U(a, b).
        b: The upper endpoint b of the uniform distribution U(a, b), with b > a.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        a_val = sympy.sympify(a)
        b_val = sympy.sympify(b)
        return {
            "mean": format_answer((a_val + b_val) / 2),
            "variance": format_answer((b_val - a_val) ** 2 / 12),
        }
    except Exception:
        return None


def exponential_stats(rate: Any) -> dict[str, str] | None:
    """Description:
    Compute the mean and variance for exponential.

    Args:
        rate: The positive rate parameter, written as a number or a SymPy-compatible expression.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        lam = sympy.sympify(rate)
        return {"mean": format_answer(1 / lam), "variance": format_answer(1 / lam**2)}
    except Exception:
        return None


def normal_standard_cdf(x: Any) -> str | None:
    """Description:
    Evaluate the normal standard cdf.

    Args:
        x: The real evaluation point x for the standard normal CDF P(Z <= x).

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        value = sympy.sympify(x)
        return format_answer(sympy.Rational(1, 2) * (1 + sympy.erf(value / sympy.sqrt(2))))
    except Exception:
        return None


def binomial_pmf(n: Any, k: Any, p: Any) -> str | None:
    """Description:
    Compute binomial probability mass.

    Args:
        n: The non-negative integer number of Bernoulli trials.
        k: The integer event count k in P(X = k).
        p: A probability value in [0, 1], or a SymPy-compatible probability expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        n_val = sympy.sympify(n)
        k_val = sympy.sympify(k)
        p_val = sympy.sympify(p)
        expr = sympy.binomial(n_val, k_val) * p_val**k_val * (1 - p_val) ** (n_val - k_val)
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def binomial_cdf(n: Any, k: Any, p: Any) -> str | None:
    """Description:
    Evaluate the binomial cdf.

    Args:
        n: The non-negative integer number of Bernoulli trials.
        k: The integer upper event count k in P(X <= k).
        p: A probability value in [0, 1], or a SymPy-compatible probability expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        n_val = int(sympy.sympify(n))
        k_val = int(sympy.sympify(k))
        p_val = sympy.sympify(p)
        expr = sum(sympy.binomial(n_val, i) * p_val**i * (1 - p_val) ** (n_val - i) for i in range(k_val + 1))
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def poisson_pmf(k: Any, lam: Any) -> str | None:
    """Description:
    Compute Poisson probability mass.

    Args:
        k: The non-negative integer event count k in P(X = k).
        lam: The positive Poisson rate parameter, written as a number or a SymPy-compatible expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        k_val = sympy.sympify(k)
        lam_val = sympy.sympify(lam)
        expr = sympy.exp(-lam_val) * lam_val**k_val / sympy.factorial(k_val)
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def poisson_cdf(k: Any, lam: Any) -> str | None:
    """Description:
    Evaluate the poisson cdf.

    Args:
        k: The non-negative integer upper event count k in P(X <= k).
        lam: The positive Poisson rate parameter, written as a number or a SymPy-compatible expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        k_val = int(sympy.sympify(k))
        lam_val = sympy.sympify(lam)
        expr = sum(sympy.exp(-lam_val) * lam_val**i / sympy.factorial(i) for i in range(k_val + 1))
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def normal_pdf(x: Any, mean: Any = 0, sigma: Any = 1) -> str | None:
    """Description:
    Evaluate the normal pdf.

    Args:
        x: The real evaluation point x for the normal density.
        mean: The population or distribution mean, written as a number or a SymPy-compatible expression.
        sigma: The positive population standard deviation, written as a number or a SymPy-compatible expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x_val = sympy.sympify(x)
        mu = sympy.sympify(mean)
        sig = sympy.sympify(sigma)
        expr = sympy.exp(-((x_val - mu) ** 2) / (2 * sig**2)) / (sig * sympy.sqrt(2 * sympy.pi))
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def normal_cdf(x: Any, mean: Any = 0, sigma: Any = 1) -> str | None:
    """Description:
    Evaluate the normal cdf.

    Args:
        x: The real evaluation point x for the normal CDF P(X <= x).
        mean: The population or distribution mean, written as a number or a SymPy-compatible expression.
        sigma: The positive population standard deviation, written as a number or a SymPy-compatible expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x_val = sympy.sympify(x)
        mu = sympy.sympify(mean)
        sig = sympy.sympify(sigma)
        z = (x_val - mu) / sig
        expr = sympy.Rational(1, 2) * (1 + sympy.erf(z / sympy.sqrt(2)))
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def exponential_pdf(x: Any, rate: Any) -> str | None:
    """Description:
    Evaluate the exponential pdf.

    Args:
        x: The non-negative real evaluation point x for the exponential density.
        rate: The positive rate parameter, written as a number or a SymPy-compatible expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x_val = sympy.sympify(x)
        lam = sympy.sympify(rate)
        expr = lam * sympy.exp(-lam * x_val)
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def exponential_cdf(x: Any, rate: Any) -> str | None:
    """Description:
    Evaluate the exponential cdf.

    Args:
        x: The non-negative real evaluation point x for the exponential CDF P(X <= x).
        rate: The positive rate parameter, written as a number or a SymPy-compatible expression.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x_val = sympy.sympify(x)
        lam = sympy.sympify(rate)
        expr = 1 - sympy.exp(-lam * x_val)
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def continuous_expectation(pdf: Any, variable: str = "x", lower: Any = -sympy.oo, upper: Any = sympy.oo) -> str | None:
    """Description:
    Integrate x times a probability density over the supplied support.

    Args:
        pdf: A probability density expression in the declared variable, using SymPy-compatible syntax.
        variable: The variable name with respect to which the operation is performed.
        lower: The lower endpoint of the interval or integration range.
        upper: The upper endpoint of the interval or integration range.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        density = sympy.sympify(pdf, locals={variable: symbol})
        result = sympy.integrate(symbol * density, (symbol, sympy.sympify(lower), sympy.sympify(upper)))
        return format_answer(sympy.simplify(result))
    except Exception:
        return None


def continuous_variance(pdf: Any, variable: str = "x", lower: Any = -sympy.oo, upper: Any = sympy.oo) -> str | None:
    """Description:
    Compute variance from the first two moments of a probability density.

    Args:
        pdf: A probability density expression in the declared variable, using SymPy-compatible syntax.
        variable: The variable name with respect to which the operation is performed.
        lower: The lower endpoint of the interval or integration range.
        upper: The upper endpoint of the interval or integration range.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        density = sympy.sympify(pdf, locals={variable: symbol})
        mean = sympy.integrate(symbol * density, (symbol, sympy.sympify(lower), sympy.sympify(upper)))
        second = sympy.integrate(symbol**2 * density, (symbol, sympy.sympify(lower), sympy.sympify(upper)))
        return format_answer(sympy.simplify(second - mean**2))
    except Exception:
        return None


def probability_from_pdf(pdf: Any, variable: str, lower: Any, upper: Any) -> str | None:
    """Description:
    Evaluate the probability from pdf.

    Args:
        pdf: A probability density expression in the declared variable, using SymPy-compatible syntax.
        variable: The variable name with respect to which the operation is performed.
        lower: The lower endpoint of the interval or integration range.
        upper: The upper endpoint of the interval or integration range.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    symbol = sympy.Symbol(variable)
    try:
        density = sympy.sympify(pdf, locals={variable: symbol})
        result = sympy.integrate(density, (symbol, sympy.sympify(lower), sympy.sympify(upper)))
        return format_answer(sympy.simplify(result))
    except Exception:
        return None


def moment_generating_function_discrete(values: Sequence[Any], probabilities: Sequence[Any], variable: str = "t") -> str | None:
    """Description:
    Construct the moment-generating function E[exp(t*X)] of a finite discrete distribution.

    Args:
        values: A JSON array of numeric or SymPy-compatible symbolic values.
        probabilities: A JSON array of probabilities aligned positionally with the corresponding values or events.
        variable: The variable name with respect to which the operation is performed.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    t = sympy.Symbol(variable)
    try:
        mgf = sum(sympy.sympify(p) * sympy.exp(t * sympy.sympify(x)) for x, p in zip(values, probabilities))
        return format_answer(sympy.simplify(mgf))
    except Exception:
        return None


__all__ = [
    "conditional_probability",
    "total_probability",
    "bayes_probability",
    "are_independent",
    "expectation_discrete",
    "variance_discrete",
    "covariance_discrete",
    "bernoulli_stats",
    "binomial_stats",
    "poisson_stats",
    "uniform_continuous_stats",
    "exponential_stats",
    "normal_standard_cdf",
    "binomial_pmf",
    "binomial_cdf",
    "poisson_pmf",
    "poisson_cdf",
    "normal_pdf",
    "normal_cdf",
    "exponential_pdf",
    "exponential_cdf",
    "continuous_expectation",
    "continuous_variance",
    "probability_from_pdf",
    "moment_generating_function_discrete",
]
