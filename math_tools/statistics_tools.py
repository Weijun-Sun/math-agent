"""统计推断与线性回归工具：估计、检验、区间和回归诊断。"""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from math_tools.common.formatter import format_answer


def sample_mean(data: Sequence[Any]) -> str | None:
    """样本均值。"""

    try:
        return format_answer(sum(sympy.sympify(x) for x in data) / len(data))
    except Exception:
        return None


def sample_variance(data: Sequence[Any], unbiased: bool = True) -> str | None:
    """样本方差。"""

    try:
        values = [sympy.sympify(x) for x in data]
        mean = sum(values) / len(values)
        denominator = len(values) - 1 if unbiased and len(values) > 1 else len(values)
        return format_answer(sum((x - mean) ** 2 for x in values) / denominator)
    except Exception:
        return None


def sample_covariance(x_data: Sequence[Any], y_data: Sequence[Any], unbiased: bool = True) -> str | None:
    """样本协方差。"""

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
    """样本相关系数。"""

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
    """已知总体标准差时的均值置信区间。"""

    try:
        center = sympy.sympify(mean)
        margin = sympy.sympify(z_value) * sympy.sympify(sigma) / sympy.sqrt(sympy.sympify(n))
        return f"({format_answer(center - margin)}, {format_answer(center + margin)})"
    except Exception:
        return None


def t_confidence_interval(mean: Any, sample_std: Any, n: Any, t_value: Any) -> str | None:
    """未知总体标准差时的均值置信区间。"""

    try:
        center = sympy.sympify(mean)
        margin = sympy.sympify(t_value) * sympy.sympify(sample_std) / sympy.sqrt(sympy.sympify(n))
        return f"({format_answer(center - margin)}, {format_answer(center + margin)})"
    except Exception:
        return None


def confidence_interval_proportion(successes: Any, n: Any, z_value: Any) -> str | None:
    """比例的近似置信区间。"""

    try:
        s = sympy.sympify(successes)
        n_val = sympy.sympify(n)
        p_hat = s / n_val
        margin = sympy.sympify(z_value) * sympy.sqrt(p_hat * (1 - p_hat) / n_val)
        return f"({format_answer(p_hat - margin)}, {format_answer(p_hat + margin)})"
    except Exception:
        return None


def z_test_statistic(sample_mean_value: Any, null_mean: Any, sigma: Any, n: Any) -> str | None:
    """Z 检验统计量。"""

    try:
        z = (sympy.sympify(sample_mean_value) - sympy.sympify(null_mean)) / (sympy.sympify(sigma) / sympy.sqrt(sympy.sympify(n)))
        return format_answer(sympy.simplify(z))
    except Exception:
        return None


def t_test_statistic(sample_mean_value: Any, null_mean: Any, sample_std: Any, n: Any) -> str | None:
    """单样本 t 检验统计量。"""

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
    """Bernoulli 分布的极大似然估计 p_hat。"""

    try:
        values = [sympy.sympify(x) for x in samples]
        return format_answer(sum(values) / len(values))
    except Exception:
        return None


def mle_poisson(samples: Sequence[Any]) -> str | None:
    """Poisson 分布的极大似然估计 lambda_hat。"""

    try:
        values = [sympy.sympify(x) for x in samples]
        return format_answer(sum(values) / len(values))
    except Exception:
        return None


def method_of_moments_mean(samples: Sequence[Any]) -> str | None:
    """一阶矩估计，直接返回样本均值。"""

    return sample_mean(samples)


def ols_coefficients(x_matrix: Sequence[Sequence[Any]], y_values: Sequence[Any]) -> str | None:
    """OLS 最小二乘系数。"""

    try:
        x_mat = sympy.Matrix(x_matrix)
        y_vec = sympy.Matrix(y_values)
        beta = (x_mat.T * x_mat).inv() * x_mat.T * y_vec
        return format_answer(beta)
    except Exception:
        return None


def regression_residuals(x_matrix: Sequence[Sequence[Any]], y_values: Sequence[Any]) -> str | None:
    """线性回归残差。"""

    try:
        x_mat = sympy.Matrix(x_matrix)
        y_vec = sympy.Matrix(y_values)
        beta = (x_mat.T * x_mat).inv() * x_mat.T * y_vec
        return format_answer(y_vec - x_mat * beta)
    except Exception:
        return None


def residual_sum_squares(y_values: Sequence[Any], fitted_values: Sequence[Any]) -> str | None:
    """残差平方和。"""

    try:
        y = [sympy.sympify(v) for v in y_values]
        fitted = [sympy.sympify(v) for v in fitted_values]
        return format_answer(sum((v - f) ** 2 for v, f in zip(y, fitted)))
    except Exception:
        return None


def mean_squared_error(y_values: Sequence[Any], fitted_values: Sequence[Any]) -> str | None:
    """均方误差。"""

    try:
        y = [sympy.sympify(v) for v in y_values]
        fitted = [sympy.sympify(v) for v in fitted_values]
        return format_answer(sum((v - f) ** 2 for v, f in zip(y, fitted)) / len(y))
    except Exception:
        return None


def r_squared(y_values: Sequence[Any], fitted_values: Sequence[Any]) -> str | None:
    """决定系数 R^2。"""

    try:
        y = [sympy.sympify(v) for v in y_values]
        fitted = [sympy.sympify(v) for v in fitted_values]
        mean_y = sum(y) / len(y)
        ss_tot = sum((v - mean_y) ** 2 for v in y)
        ss_res = sum((v - f) ** 2 for v, f in zip(y, fitted))
        return format_answer(sympy.simplify(1 - ss_res / ss_tot))
    except Exception:
        return None


def anova_f_statistic(ssr_reduced: Any, ssr_full: Any, df_reduced: int, df_full: int, n: int) -> str | None:
    """嵌套模型 ANOVA 的 F 统计量。"""

    try:
        numerator = (sympy.sympify(ssr_reduced) - sympy.sympify(ssr_full)) / (df_full - df_reduced)
        denominator = sympy.sympify(ssr_full) / (n - df_full)
        return format_answer(sympy.simplify(numerator / denominator))
    except Exception:
        return None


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
    "ols_coefficients",
    "regression_residuals",
    "residual_sum_squares",
    "mean_squared_error",
    "r_squared",
    "anova_f_statistic",
]
