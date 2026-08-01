"""Deterministic tools for descriptive statistics and basic inference."""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from ..basic_common.formatter import format_answer


def sample_mean(data: Sequence[Any]) -> str | None:
    """Description:
    Use to compute the arithmetic sample mean sum(x_i)/n. Do not use with an empty sample or when the entries are not numeric or SymPy-compatible expressions.

    Args:
        data: A non-empty sequence of numeric or SymPy-compatible observations.

    Returns:
        A normalized symbolic string for the sample mean, or None when the input cannot be parsed or the sample is empty.
    """

    try:
        return format_answer(sum(sympy.sympify(x) for x in data) / len(data))
    except Exception:
        return None

def sample_variance(data: Sequence[Any], unbiased: bool = True) -> str | None:
    """Description:
    Use to compute the variance of one sample. With unbiased=True the denominator is n-1; with unbiased=False it is n. Do not use an empty sample; an unbiased estimate should have at least two observations.

    Args:
        data: A sequence of numeric or SymPy-compatible observations.
        unbiased: If true, use denominator n-1; if false, use denominator n. Defaults to true.

    Returns:
        A normalized symbolic string for the selected variance, or None when an input cannot be parsed.
    """

    try:
        values = [sympy.sympify(x) for x in data]
        mean = sum(values) / len(values)
        denominator = len(values) - 1 if unbiased and len(values) > 1 else len(values)
        return format_answer(sum((x - mean) ** 2 for x in values) / denominator)
    except Exception:
        return None

def sample_covariance(x_data: Sequence[Any], y_data: Sequence[Any], unbiased: bool = True) -> str | None:
    """Description:
    Use to compute covariance of two aligned samples. With unbiased=True the denominator is n-1; with unbiased=False it is n. Do not use empty or unequal-length samples.

    Args:
        x_data: A non-empty sequence of numeric or SymPy-compatible observations for X.
        y_data: A same-length sequence of observations for Y, aligned by row with x_data.
        unbiased: If true, use denominator n-1; if false, use denominator n. Defaults to true.

    Returns:
        A normalized symbolic string for the covariance, or None when inputs cannot be parsed or lengths differ.
    """

    try:
        x = [sympy.sympify(v) for v in x_data]
        y = [sympy.sympify(v) for v in y_data]
        if len(x) != len(y) or not x:
            return None
        mean_x = sum(x) / len(x)
        mean_y = sum(y) / len(y)
        denom = len(x) - 1 if unbiased and len(x) > 1 else len(x)
        value = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y)) / denom
        return format_answer(sympy.simplify(value))
    except Exception:
        return None

def sample_correlation(x_data: Sequence[Any], y_data: Sequence[Any]) -> str | None:
    """Description:
    Use to compute Pearson correlation r between two aligned samples. Do not use empty or unequal-length samples, or a sample with zero variation in either variable.

    Args:
        x_data: A non-empty sequence of numeric or SymPy-compatible observations for X.
        y_data: A same-length sequence of observations for Y, aligned by row with x_data.

    Returns:
        A normalized symbolic string for Pearson r, or None when inputs cannot be parsed or lengths differ.
    """

    try:
        x = [sympy.sympify(v) for v in x_data]
        y = [sympy.sympify(v) for v in y_data]
        if len(x) != len(y) or not x:
            return None
        mean_x = sum(x) / len(x)
        mean_y = sum(y) / len(y)
        cov = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y))
        sx = sympy.sqrt(sum((xi - mean_x) ** 2 for xi in x))
        sy = sympy.sqrt(sum((yi - mean_y) ** 2 for yi in y))
        return format_answer(sympy.simplify(cov / (sx * sy)))
    except Exception:
        return None

def z_confidence_interval(mean: Any, sigma: Any, n: Any, z_value: Any) -> str | None:
    """Description:
    Use to compute the two-sided z interval mean +/- z_value*sigma/sqrt(n) for a population mean when sigma is known. Do not use a Student-t critical value or a nonpositive sample size.

    Args:
        mean: The observed sample mean or interval center, as a number or SymPy-compatible expression.
        sigma: The known positive population standard deviation.
        n: The positive sample size.
        z_value: The positive standard-normal critical value for the desired two-sided confidence level.

    Returns:
        A normalized interval string '(lower, upper)', or None when an input cannot be parsed.
    """

    try:
        center = sympy.sympify(mean)
        margin = sympy.sympify(z_value) * sympy.sympify(sigma) / sympy.sqrt(sympy.sympify(n))
        return f"({format_answer(center - margin)}, {format_answer(center + margin)})"
    except Exception:
        return None

def t_confidence_interval(mean: Any, sample_std: Any, n: Any, t_value: Any) -> str | None:
    """Description:
    Use to compute the two-sided Student-t interval mean +/- t_value*sample_std/sqrt(n) when population sigma is unknown. Do not use a z critical value or a nonpositive sample size.

    Args:
        mean: The observed sample mean or interval center.
        sample_std: The positive sample standard deviation.
        n: The positive sample size.
        t_value: The positive Student-t critical value, with degrees of freedom determined externally.

    Returns:
        A normalized interval string '(lower, upper)', or None when an input cannot be parsed.
    """

    try:
        center = sympy.sympify(mean)
        margin = sympy.sympify(t_value) * sympy.sympify(sample_std) / sympy.sqrt(sympy.sympify(n))
        return f"({format_answer(center - margin)}, {format_answer(center + margin)})"
    except Exception:
        return None

def confidence_interval_proportion(successes: Any, n: Any, z_value: Any) -> str | None:
    """Description:
    Use to compute the Wald normal-approximation interval p_hat +/- z_value*sqrt(p_hat*(1-p_hat)/n), where p_hat=successes/n. Do not use when successes is outside [0,n] or when the normal approximation is inappropriate.

    Args:
        successes: The observed number of successes, satisfying 0 <= successes <= n.
        n: The positive total sample size.
        z_value: The positive standard-normal critical value for the desired two-sided confidence level.

    Returns:
        A normalized interval string '(lower, upper)', or None when an input cannot be parsed.
    """

    try:
        s = sympy.sympify(successes)
        n_val = sympy.sympify(n)
        p_hat = s / n_val
        margin = sympy.sympify(z_value) * sympy.sqrt(p_hat * (1 - p_hat) / n_val)
        return f"({format_answer(p_hat - margin)}, {format_answer(p_hat + margin)})"
    except Exception:
        return None

def z_test_statistic(sample_mean_value: Any, null_mean: Any, sigma: Any, n: Any) -> str | None:
    """Description:
    Use to compute the one-sample z statistic (sample_mean_value-null_mean)/(sigma/sqrt(n)) when population sigma is known. Do not use a nonpositive sigma or sample size.

    Args:
        sample_mean_value: The observed sample mean.
        null_mean: The population mean under the null hypothesis.
        sigma: The known positive population standard deviation.
        n: The positive sample size.

    Returns:
        A normalized symbolic string for the z statistic, or None when an input cannot be parsed.
    """

    try:
        z = (sympy.sympify(sample_mean_value) - sympy.sympify(null_mean)) / (sympy.sympify(sigma) / sympy.sqrt(sympy.sympify(n)))
        return format_answer(sympy.simplify(z))
    except Exception:
        return None

def t_test_statistic(sample_mean_value: Any, null_mean: Any, sample_std: Any, n: Any) -> str | None:
    """Description:
    Use to compute the one-sample t statistic (sample_mean_value-null_mean)/(sample_std/sqrt(n)) when population sigma is unknown. Do not use a nonpositive sample standard deviation or sample size.

    Args:
        sample_mean_value: The observed sample mean.
        null_mean: The population mean under the null hypothesis.
        sample_std: The positive sample standard deviation.
        n: The positive sample size.

    Returns:
        A normalized symbolic string for the t statistic, or None when an input cannot be parsed.
    """

    try:
        t = (sympy.sympify(sample_mean_value) - sympy.sympify(null_mean)) / (sympy.sympify(sample_std) / sympy.sqrt(sympy.sympify(n)))
        return format_answer(sympy.simplify(t))
    except Exception:
        return None

def fisher_information(log_likelihood: Any, parameter: str) -> str | None:
    """Description:
    Use to compute the observed Fisher information -d^2/dtheta^2 log_likelihood(theta) for a supplied log-likelihood expression. Do not use for expected Fisher information unless the expectation is already included in log_likelihood or computed separately.

    Args:
        log_likelihood: A SymPy-compatible symbolic log-likelihood expression containing the parameter named by parameter.
        parameter: The parameter symbol name with respect to which the second derivative is taken, for example theta.

    Returns:
        A normalized symbolic string for the observed Fisher information, or None when the expression cannot be parsed or differentiated.
    """

    theta = sympy.Symbol(parameter)
    try:
        second = sympy.diff(sympy.sympify(log_likelihood), theta, 2)
        return format_answer(-second)
    except Exception:
        return None

def mle_bernoulli(samples: Sequence[Any]) -> str | None:
    """Description:
    Use to compute the Bernoulli success-probability MLE p_hat = sum(x_i)/n from binary observations. Do not use samples containing values other than 0 and 1 or an empty sample.

    Args:
        samples: A non-empty sequence of binary observations, each equal to 0 or 1.

    Returns:
        A normalized symbolic string for p_hat, or None when the input cannot be parsed.
    """

    try:
        values = [sympy.sympify(x) for x in samples]
        return format_answer(sum(values) / len(values))
    except Exception:
        return None

def mle_poisson(samples: Sequence[Any]) -> str | None:
    """Description:
    Use to compute the Poisson rate MLE lambda_hat = sample mean from nonnegative count observations. Do not use an empty sample or observations that are not counts.

    Args:
        samples: A non-empty sequence of nonnegative integer count observations.

    Returns:
        A normalized symbolic string for lambda_hat, or None when the input cannot be parsed.
    """

    try:
        values = [sympy.sympify(x) for x in samples]
        return format_answer(sum(values) / len(values))
    except Exception:
        return None

def method_of_moments_mean(samples: Sequence[Any]) -> str | None:
    """Description:
    Use to estimate a distribution mean by matching the first theoretical moment to the first sample moment. This implementation returns the arithmetic sample mean. Do not use an empty sample.

    Args:
        samples: A non-empty sequence of numeric or SymPy-compatible observations.

    Returns:
        A normalized symbolic string for the first sample moment, or None when the input cannot be parsed.
    """

    return sample_mean(samples)


__all__ = [
    "sample_mean",
    "sample_variance",
    "sample_covariance",
    "sample_correlation",
    "z_confidence_interval",
    "t_confidence_interval",
    "confidence_interval_proportion",
    "z_test_statistic",
    "t_test_statistic",
    "fisher_information",
    "mle_bernoulli",
    "mle_poisson",
    "method_of_moments_mean",
]
