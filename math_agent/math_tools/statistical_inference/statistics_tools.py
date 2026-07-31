"""Statistical Inference tools (????)."""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from ..basic_common.formatter import format_answer


def sample_mean(data: Sequence[Any]) -> str | None:
    """Description:
    Compute the arithmetic mean of a non-empty sample.

    Args:
        data: A non-empty JSON array of sample observations.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        return format_answer(sum(sympy.sympify(x) for x in data) / len(data))
    except Exception:
        return None

def sample_variance(data: Sequence[Any], unbiased: bool = True) -> str | None:
    """Description:
    Compute sample variance using biased or unbiased normalization.

    Args:
        data: A JSON array of sample observations; at least two are needed when unbiased is true.
        unbiased: Whether to use the sample correction with denominator n - 1 instead of n.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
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
    Compute covariance between two aligned samples using biased or unbiased normalization.

    Args:
        x_data: A JSON array of x observations aligned with y_data.
        y_data: A JSON array of y observations or response values in row order.
        unbiased: Whether to use the sample correction with denominator n - 1 instead of n.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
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
    Compute the Pearson sample correlation between two aligned data arrays.

    Args:
        x_data: A JSON array of x observations aligned with y_data.
        y_data: A JSON array of y observations or response values in row order.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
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
    Compute a two-sided z confidence interval for a population mean with known standard deviation.

    Args:
        mean: The population or distribution mean, written as a number or a SymPy-compatible expression.
        sigma: The positive population standard deviation, written as a number or a SymPy-compatible expression.
        n: The positive sample size n.
        z_value: The standard-normal critical value or z score required by the formula.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        center = sympy.sympify(mean)
        margin = sympy.sympify(z_value) * sympy.sympify(sigma) / sympy.sqrt(sympy.sympify(n))
        return f"({format_answer(center - margin)}, {format_answer(center + margin)})"
    except Exception:
        return None

def t_confidence_interval(mean: Any, sample_std: Any, n: Any, t_value: Any) -> str | None:
    """Description:
    Compute a two-sided t confidence interval for a population mean.

    Args:
        mean: The population or distribution mean, written as a number or a SymPy-compatible expression.
        sample_std: The positive sample standard deviation.
        n: The positive sample size n.
        t_value: The Student-t critical value required by the confidence interval.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        center = sympy.sympify(mean)
        margin = sympy.sympify(t_value) * sympy.sympify(sample_std) / sympy.sqrt(sympy.sympify(n))
        return f"({format_answer(center - margin)}, {format_answer(center + margin)})"
    except Exception:
        return None

def confidence_interval_proportion(successes: Any, n: Any, z_value: Any) -> str | None:
    """Description:
    Compute a normal-approximation confidence interval for a population proportion.

    Args:
        successes: The non-negative number of observed successes.
        n: The positive total sample size n.
        z_value: The standard-normal critical value or z score required by the formula.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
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
    Compute one-sample z statistic.

    Args:
        sample_mean_value: The observed sample mean used in the test statistic.
        null_mean: The population mean asserted by the null hypothesis.
        sigma: The positive population standard deviation, written as a number or a SymPy-compatible expression.
        n: The positive sample size n.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        z = (sympy.sympify(sample_mean_value) - sympy.sympify(null_mean)) / (sympy.sympify(sigma) / sympy.sqrt(sympy.sympify(n)))
        return format_answer(sympy.simplify(z))
    except Exception:
        return None

def t_test_statistic(sample_mean_value: Any, null_mean: Any, sample_std: Any, n: Any) -> str | None:
    """Description:
    Compute a one-sample t statistic from sample mean, null mean, sample deviation, and sample size.

    Args:
        sample_mean_value: The observed sample mean used in the test statistic.
        null_mean: The population mean asserted by the null hypothesis.
        sample_std: The positive sample standard deviation.
        n: The positive sample size n.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        t = (sympy.sympify(sample_mean_value) - sympy.sympify(null_mean)) / (sympy.sympify(sample_std) / sympy.sqrt(sympy.sympify(n)))
        return format_answer(sympy.simplify(t))
    except Exception:
        return None

def fisher_information(log_likelihood: Any, parameter: str) -> str | None:
    """Fisher 信息量的符号表达。"""

    theta = sympy.Symbol(parameter)
    try:
        second = sympy.diff(sympy.sympify(log_likelihood), theta, 2)
        return format_answer(-second)
    except Exception:
        return None

def mle_bernoulli(samples: Sequence[Any]) -> str | None:
    """Description:
    Compute the Bernoulli maximum-likelihood estimate from binary observations.

    Args:
        samples: A non-empty JSON array of sample observations.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        values = [sympy.sympify(x) for x in samples]
        return format_answer(sum(values) / len(values))
    except Exception:
        return None

def mle_poisson(samples: Sequence[Any]) -> str | None:
    """Description:
    Compute the Poisson rate maximum-likelihood estimate from count observations.

    Args:
        samples: A non-empty JSON array of sample observations.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        values = [sympy.sympify(x) for x in samples]
        return format_answer(sum(values) / len(values))
    except Exception:
        return None

def method_of_moments_mean(samples: Sequence[Any]) -> str | None:
    """Description:
    Estimate a distribution mean by the first sample moment.

    Args:
        samples: A non-empty JSON array of sample observations.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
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
