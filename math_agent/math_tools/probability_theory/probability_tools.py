"""概率论工具：离散分布、连续分布和基础统计量。"""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from ..basic_common.formatter import format_answer


def conditional_probability(p_a_and_b: Any, p_b: Any) -> str | None:
    """Description:
    Use to compute the conditional probability P(A|B) from P(A and B) / P(B). Do not use when P(B) is zero or when the two inputs do not describe the same events.

    Args:
        p_a_and_b: The joint probability P(A and B), as a number or SymPy-compatible expression.
        p_b: The conditioning-event probability P(B), as a nonzero number or SymPy-compatible expression.

    Returns:
        A normalized symbolic string for P(A|B), or None when an input cannot be parsed or the division cannot be formed.
    """

    try:
        return format_answer(sympy.simplify(sympy.sympify(p_a_and_b) / sympy.sympify(p_b)))
    except Exception:
        return None


def total_probability(part_probabilities: Sequence[Any], conditional_probabilities: Sequence[Any]) -> str | None:
    """Description:
    Use to compute P(A) = sum_i P(B_i) P(A|B_i) for a finite partition {B_i}. Do not use unless both sequences are aligned, have equal nonzero length, and represent a partition; the implementation pairs entries positionally.

    Args:
        part_probabilities: A sequence [P(B_1), ..., P(B_n)] of partition-event probabilities.
        conditional_probabilities: A same-length sequence [P(A|B_1), ..., P(A|B_n)] aligned by index with part_probabilities.

    Returns:
        A normalized symbolic string for the total probability, or None when an input cannot be parsed.
    """

    try:
        total = sum(sympy.sympify(p) * sympy.sympify(c) for p, c in zip(part_probabilities, conditional_probabilities))
        return format_answer(sympy.simplify(total))
    except Exception:
        return None


def bayes_probability(prior: Any, likelihood: Any, evidence: Any) -> str | None:
    """Description:
    Use to compute a posterior probability with Bayes' rule P(H|E) = P(H)P(E|H)/P(E). Do not use when evidence is zero or when likelihood is not P(E|H).

    Args:
        prior: The prior probability P(H), as a number or SymPy-compatible expression.
        likelihood: The likelihood P(E|H), as a number or SymPy-compatible expression.
        evidence: The marginal evidence probability P(E), nonzero for the requested division.

    Returns:
        A normalized symbolic string for P(H|E), or None when an input cannot be parsed or the division cannot be formed.
    """

    try:
        return format_answer(sympy.simplify(sympy.sympify(prior) * sympy.sympify(likelihood) / sympy.sympify(evidence)))
    except Exception:
        return None


def are_independent(p_a: Any, p_b: Any, p_a_and_b: Any) -> bool | None:
    """Description:
    Use to test event independence via P(A and B) = P(A)P(B). Do not use to test random-variable independence from insufficient event data.

    Args:
        p_a: The probability P(A), as a number or SymPy-compatible expression.
        p_b: The probability P(B), as a number or SymPy-compatible expression.
        p_a_and_b: The joint probability P(A and B), as a number or SymPy-compatible expression.

    Returns:
        True when the symbolic equality holds, False otherwise, or None when an input cannot be parsed.
    """

    try:
        return sympy.simplify(sympy.sympify(p_a) * sympy.sympify(p_b) - sympy.sympify(p_a_and_b)) == 0
    except Exception:
        return None


def expectation_discrete(values: Sequence[Any], probabilities: Sequence[Any]) -> str | None:
    """Description:
    Use to compute E[X] = sum_i x_i p_i for a finite discrete distribution. Do not use unless values and probabilities are equal-length aligned sequences for one distribution.

    Args:
        values: A sequence [x_1, ..., x_n] of numeric or SymPy-compatible outcomes.
        probabilities: A same-length sequence [p_1, ..., p_n] aligned with values, where p_i is the probability of x_i.

    Returns:
        A normalized symbolic string for E[X], or None when an input cannot be parsed.
    """

    try:
        result = sum(sympy.sympify(x) * sympy.sympify(p) for x, p in zip(values, probabilities))
        return format_answer(sympy.simplify(result))
    except Exception:
        return None


def variance_discrete(values: Sequence[Any], probabilities: Sequence[Any]) -> str | None:
    """Description:
    Use to compute Var(X) = E[X^2] - E[X]^2 for a finite discrete distribution. Do not use unless values and probabilities are equal-length aligned sequences for one normalized distribution.

    Args:
        values: A sequence [x_1, ..., x_n] of numeric or SymPy-compatible outcomes.
        probabilities: A same-length sequence [p_1, ..., p_n] aligned with values, where p_i is the probability of x_i.

    Returns:
        A normalized symbolic string for Var(X), or None when an input cannot be parsed.
    """

    try:
        mean = sum(sympy.sympify(x) * sympy.sympify(p) for x, p in zip(values, probabilities))
        second = sum(sympy.sympify(x) ** 2 * sympy.sympify(p) for x, p in zip(values, probabilities))
        return format_answer(sympy.simplify(second - mean**2))
    except Exception:
        return None


def covariance_discrete(x_values: Sequence[Any], y_values: Sequence[Any], probabilities: Sequence[Any]) -> str | None:
    """Description:
    Use to compute Cov(X,Y) = E[XY] - E[X]E[Y] for paired finite discrete outcomes. Do not use unless all three sequences have equal length and probabilities are aligned with each (x_i, y_i) pair.

    Args:
        x_values: A sequence [x_1, ..., x_n] of outcomes for X.
        y_values: A same-length sequence [y_1, ..., y_n] of outcomes for Y paired by index with x_values.
        probabilities: A same-length sequence [p_1, ..., p_n] where p_i is the joint probability of (x_i, y_i).

    Returns:
        A normalized symbolic string for Cov(X,Y), or None when an input cannot be parsed.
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
    Use for a Bernoulli random variable X in {0,1}; compute E[X] and Var(X). Do not use for a binomial variable with more than one trial.

    Args:
        p: The success probability, constrained to 0 <= p <= 1, as a number or SymPy-compatible expression.

    Returns:
        A structured result with fields mean = p and variance = p*(1-p), or None when p cannot be parsed.
    """

    try:
        p_val = sympy.sympify(p)
        return {"mean": format_answer(p_val), "variance": format_answer(p_val * (1 - p_val))}
    except Exception:
        return None


def binomial_stats(n: Any, p: Any) -> dict[str, str] | None:
    """Description:
    Use for X ~ Binomial(n,p); compute E[X] and Var(X). Do not use for a non-integer trial count or a non-Bernoulli trial model.

    Args:
        n: The nonnegative integer number of independent Bernoulli trials.
        p: The success probability, constrained to 0 <= p <= 1, as a number or SymPy-compatible expression.

    Returns:
        A structured result with fields mean = n*p and variance = n*p*(1-p), or None when an input cannot be parsed.
    """

    try:
        n_val = sympy.sympify(n)
        p_val = sympy.sympify(p)
        return {"mean": format_answer(n_val * p_val), "variance": format_answer(n_val * p_val * (1 - p_val))}
    except Exception:
        return None


def poisson_stats(lam: Any) -> dict[str, str] | None:
    """Description:
    Use for X ~ Poisson(lambda); compute E[X] and Var(X). Do not use for a nonpositive rate.

    Args:
        lam: The strictly positive Poisson rate lambda, as a number or SymPy-compatible expression.

    Returns:
        A structured result with fields mean = lambda and variance = lambda, or None when lambda cannot be parsed.
    """

    try:
        value = sympy.sympify(lam)
        return {"mean": format_answer(value), "variance": format_answer(value)}
    except Exception:
        return None


def uniform_continuous_stats(a: Any, b: Any) -> dict[str, str] | None:
    """Description:
    Use for X ~ Uniform(a,b) on a finite interval with a < b; compute E[X] and Var(X). Do not use for a discrete uniform distribution or a reversed interval.

    Args:
        a: The lower real endpoint of the continuous uniform distribution.
        b: The upper real endpoint, required to satisfy b > a.

    Returns:
        A structured result with fields mean = (a+b)/2 and variance = (b-a)^2/12, or None when an endpoint cannot be parsed.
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
    Use for an exponential random variable with rate lambda; compute E[X] and Var(X). Do not use for a scale parameter unless it has first been converted to a rate.

    Args:
        rate: The strictly positive rate lambda, as a number or SymPy-compatible expression.

    Returns:
        A structured result with fields mean = 1/lambda and variance = 1/lambda^2, or None when lambda cannot be parsed.
    """

    try:
        lam = sympy.sympify(rate)
        return {"mean": format_answer(1 / lam), "variance": format_answer(1 / lam**2)}
    except Exception:
        return None


def normal_standard_cdf(x: Any) -> str | None:
    """Description:
    Use to evaluate Phi(x) = P(Z <= x) for a standard normal variable Z ~ N(0,1). Do not use for a nonstandard normal distribution; use normal_cdf instead.

    Args:
        x: The real evaluation point for the standard normal CDF.

    Returns:
        A normalized symbolic string for Phi(x), or None when x cannot be parsed.
    """

    try:
        value = sympy.sympify(x)
        return format_answer(sympy.Rational(1, 2) * (1 + sympy.erf(value / sympy.sqrt(2))))
    except Exception:
        return None


def binomial_pmf(n: Any, k: Any, p: Any) -> str | None:
    """Description:
    Use to compute P(X=k) for X ~ Binomial(n,p). Do not use unless n is a nonnegative integer and k is an integer with 0 <= k <= n.

    Args:
        n: The nonnegative integer number of independent Bernoulli trials.
        k: The integer success count, required to satisfy 0 <= k <= n.
        p: The success probability, constrained to 0 <= p <= 1.

    Returns:
        A normalized symbolic string for the binomial mass, or None when an input cannot be parsed.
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
    Use to compute P(X <= k) for X ~ Binomial(n,p) by summing masses from 0 through k. Do not use unless n is a nonnegative integer and k is an integer; for k < 0 the mathematical CDF is 0, but this wrapper is not intended for that case.

    Args:
        n: The nonnegative integer number of independent Bernoulli trials.
        k: The integer upper success-count threshold in P(X <= k).
        p: The success probability, constrained to 0 <= p <= 1.

    Returns:
        A normalized symbolic string for the finite binomial CDF sum, or None when an input cannot be parsed.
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
    Use to compute P(X=k) for X ~ Poisson(lambda). Do not use unless k is a nonnegative integer and lambda is positive.

    Args:
        k: The nonnegative integer event count in P(X=k).
        lam: The strictly positive Poisson rate lambda.

    Returns:
        A normalized symbolic string for the Poisson mass, or None when an input cannot be parsed.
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
    Use to compute P(X <= k) for X ~ Poisson(lambda) by summing masses from 0 through k. Do not use unless k is a nonnegative integer and lambda is positive.

    Args:
        k: The nonnegative integer upper event-count threshold in P(X <= k).
        lam: The strictly positive Poisson rate lambda.

    Returns:
        A normalized symbolic string for the finite Poisson CDF sum, or None when an input cannot be parsed.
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
    Use to evaluate the density f_X(x) for X ~ Normal(mean,sigma^2). Do not use unless sigma is strictly positive.

    Args:
        x: The real evaluation point at which the density is evaluated.
        mean: The distribution mean mu, as a number or SymPy-compatible expression; defaults to 0.
        sigma: The strictly positive standard deviation sigma, as a number or SymPy-compatible expression; defaults to 1.

    Returns:
        A normalized symbolic string for the normal density, or None when an input cannot be parsed.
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
    Use to evaluate P(X <= x) for X ~ Normal(mean,sigma^2). Do not use unless sigma is strictly positive.

    Args:
        x: The real upper threshold in P(X <= x).
        mean: The distribution mean mu; defaults to 0.
        sigma: The strictly positive standard deviation sigma; defaults to 1.

    Returns:
        A normalized symbolic string for the normal CDF, or None when an input cannot be parsed.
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
    Use to evaluate f_X(x) = lambda*exp(-lambda*x) for an exponential variable with rate lambda. Do not use outside x >= 0 or with a nonpositive rate.

    Args:
        x: The nonnegative real point at which the density is evaluated.
        rate: The strictly positive rate lambda.

    Returns:
        A normalized symbolic string for the exponential density, or None when an input cannot be parsed.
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
    Use to evaluate F_X(x) = 1-exp(-lambda*x) for an exponential variable with rate lambda. Do not use outside x >= 0 or with a nonpositive rate.

    Args:
        x: The nonnegative real threshold in P(X <= x).
        rate: The strictly positive rate lambda.

    Returns:
        A normalized symbolic string for the exponential CDF, or None when an input cannot be parsed.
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
    Use to compute E[X] = integral(variable * pdf, variable) over a stated support. Do not use unless pdf is a normalized density on the supplied interval and the integral converges.

    Args:
        pdf: A SymPy-compatible density expression using the symbol named by variable.
        variable: The integration variable name; defaults to x.
        lower: The lower support endpoint, finite or SymPy infinity; defaults to -oo.
        upper: The upper support endpoint, finite or SymPy infinity; defaults to oo.

    Returns:
        A normalized symbolic string for the first moment, or None when parsing or integration fails.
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
    Use to compute Var(X) = E[X^2] - E[X]^2 from a continuous density over a stated support. Do not use unless pdf is normalized on the interval and both required integrals converge.

    Args:
        pdf: A SymPy-compatible density expression using the symbol named by variable.
        variable: The integration variable name; defaults to x.
        lower: The lower support endpoint; defaults to -oo.
        upper: The upper support endpoint; defaults to oo.

    Returns:
        A normalized symbolic string for the variance, or None when parsing or integration fails.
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
    Use to compute P(lower <= X <= upper) by integrating a continuous density over the requested interval. Do not use unless pdf is expressed in variable and lower <= upper.

    Args:
        pdf: A SymPy-compatible density expression using the symbol named by variable.
        variable: The integration variable name.
        lower: The lower interval endpoint.
        upper: The upper interval endpoint, required to be no smaller than lower.

    Returns:
        A normalized symbolic string for the integrated probability, or None when parsing or integration fails.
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
    Use to construct M_X(t) = E[exp(tX)] for a finite discrete distribution. Do not use unless values and probabilities are equal-length aligned sequences and the MGF sum is finite for the requested symbolic variable.

    Args:
        values: A sequence [x_1, ..., x_n] of numeric or SymPy-compatible outcomes.
        probabilities: A same-length sequence [p_1, ..., p_n] aligned by index with values.
        variable: The symbolic MGF argument t; defaults to t.

    Returns:
        A normalized symbolic string for sum_i p_i*exp(variable*x_i), or None when an input cannot be parsed.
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
