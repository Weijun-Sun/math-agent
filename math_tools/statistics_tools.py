"""统计推断与线性回归工具：估计、检验、置信区间和回归诊断。"""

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


def z_confidence_interval(mean: Any, sigma: Any, n: Any, z_value: Any) -> str | None:
    """总体方差已知时的均值置信区间。"""

    try:
        center = sympy.sympify(mean)
        margin = sympy.sympify(z_value) * sympy.sympify(sigma) / sympy.sqrt(sympy.sympify(n))
        return f"({format_answer(center - margin)}, {format_answer(center + margin)})"
    except Exception:
        return None


def t_confidence_interval(mean: Any, sample_std: Any, n: Any, t_value: Any) -> str | None:
    """总体方差未知时的均值 t 置信区间。"""

    try:
        center = sympy.sympify(mean)
        margin = sympy.sympify(t_value) * sympy.sympify(sample_std) / sympy.sqrt(sympy.sympify(n))
        return f"({format_answer(center - margin)}, {format_answer(center + margin)})"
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
    """Fisher 信息量：-E[l''(theta)] 的符号辅助形式。"""

    theta = sympy.Symbol(parameter)
    try:
        second = sympy.diff(sympy.sympify(log_likelihood), theta, 2)
        return format_answer(-second)
    except Exception:
        return None


def ols_coefficients(x_matrix: Sequence[Sequence[Any]], y_values: Sequence[Any]) -> str | None:
    """OLS 最小二乘系数 beta=(X'X)^(-1)X'y。"""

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


def r_squared(y_values: Sequence[Any], fitted_values: Sequence[Any]) -> str | None:
    """回归 R 方。"""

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
    "z_confidence_interval",
    "t_confidence_interval",
    "z_test_statistic",
    "t_test_statistic",
    "fisher_information",
    "ols_coefficients",
    "regression_residuals",
    "r_squared",
    "anova_f_statistic",
]
