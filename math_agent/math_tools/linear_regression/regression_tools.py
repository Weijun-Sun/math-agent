"""Deterministic tools for ordinary least-squares regression calculations."""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from ..basic_common.formatter import format_answer


def ols_coefficients(x_matrix: Sequence[Sequence[Any]], y_values: Sequence[Any]) -> str | None:
    """Description:
    Use when the ordinary least-squares coefficient vector beta for one explicit design matrix is required. Trigger only when the design matrix has one row per response, at least as many rows as columns, and full column rank. Do not use for rank-deficient, underdetermined, or differently sized data; do not flatten matrix rows.

    Args:
        x_matrix: Nonempty rectangular design matrix X, with one observation per row and one predictor or intercept column per entry. Example shape: [[1, 2], [1, 3]]. Every entry must be numeric or a SymPy-compatible scalar expression; never flatten rows.
        y_values: Nonempty response vector y with exactly one numeric or SymPy-compatible scalar entry for each row of x_matrix.

    Returns:
        The exact coefficient column vector beta = (X^T X)^(-1) X^T y as a normalized symbolic matrix string, or None when dimensions, rank, or parsing conditions fail.
    """

    try:
        if not x_matrix or not y_values:
            return None
        row_lengths = {len(row) for row in x_matrix}
        if len(row_lengths) != 1 or not next(iter(row_lengths)) or len(x_matrix) != len(y_values):
            return None
        x_mat = sympy.Matrix(x_matrix)
        y_vec = sympy.Matrix(y_values)
        if x_mat.rows < x_mat.cols or x_mat.rank() != x_mat.cols:
            return None
        beta = (x_mat.T * x_mat).inv() * x_mat.T * y_vec
        return format_answer(beta)
    except Exception:
        return None

def regression_residuals(x_matrix: Sequence[Sequence[Any]], y_values: Sequence[Any]) -> str | None:
    """Description:
    Use when the ordinary least-squares residual vector e = y - X beta is required for one explicit full-column-rank design matrix. Trigger only when the design matrix has one row per response, at least as many rows as columns, and full column rank. Do not use for rank-deficient or underdetermined designs; the tool computes beta internally from the supplied X and y.

    Args:
        x_matrix: Nonempty rectangular design matrix X, with one observation per row and one predictor or intercept column per entry. Every entry must be numeric or a SymPy-compatible scalar expression; never flatten rows.
        y_values: Nonempty response vector y with exactly one numeric or SymPy-compatible scalar entry for each row of x_matrix.

    Returns:
        The exact residual column vector y - X(X^T X)^(-1)X^T y as a normalized symbolic matrix string, or None when dimensions, rank, or parsing conditions fail.
    """

    try:
        if not x_matrix or not y_values:
            return None
        row_lengths = {len(row) for row in x_matrix}
        if len(row_lengths) != 1 or not next(iter(row_lengths)) or len(x_matrix) != len(y_values):
            return None
        x_mat = sympy.Matrix(x_matrix)
        y_vec = sympy.Matrix(y_values)
        if x_mat.rows < x_mat.cols or x_mat.rank() != x_mat.cols:
            return None
        beta = (x_mat.T * x_mat).inv() * x_mat.T * y_vec
        return format_answer(y_vec - x_mat * beta)
    except Exception:
        return None

def residual_sum_squares(y_values: Sequence[Any], fitted_values: Sequence[Any]) -> str | None:
    """Description:
    Use when the residual sum of squares for paired observed and fitted responses is required. Trigger only when both sequences describe the same observations in the same order. Do not use for mean squared error, total sum of squares, or a sequence pair with different lengths.

    Args:
        y_values: Nonempty sequence of observed response values y_i. Each item must be a number or a SymPy-compatible scalar expression. Keep the observation order.
        fitted_values: Nonempty sequence of fitted response values yhat_i, aligned one-for-one and in the same order with y_values.

    Returns:
        The exact SSR = sum((y_i - yhat_i)^2) as a normalized symbolic string, or None when either sequence is empty, their lengths differ, or an entry cannot be parsed.
    """

    try:
        if not y_values or len(y_values) != len(fitted_values):
            return None
        y = [sympy.sympify(v) for v in y_values]
        fitted = [sympy.sympify(v) for v in fitted_values]
        return format_answer(sum((v - f) ** 2 for v, f in zip(y, fitted)))
    except Exception:
        return None

def mean_squared_error(y_values: Sequence[Any], fitted_values: Sequence[Any]) -> str | None:
    """Description:
    Use when the mean squared error between paired observed responses and fitted responses is required. Trigger only when the two sequences refer to the same observations in the same order. Do not use for an unbiased residual variance estimate unless the requested divisor is explicitly the observation count n.

    Args:
        y_values: Nonempty sequence of observed response values y_i. Each item must be a number or a SymPy-compatible scalar expression. Keep the observation order.
        fitted_values: Nonempty sequence of fitted response values yhat_i, aligned one-for-one and in the same order with y_values.

    Returns:
        The exact MSE = sum((y_i - yhat_i)^2)/n as a normalized symbolic string, or None when either sequence is empty, their lengths differ, or an entry cannot be parsed.
    """

    try:
        if not y_values or len(y_values) != len(fitted_values):
            return None
        y = [sympy.sympify(v) for v in y_values]
        fitted = [sympy.sympify(v) for v in fitted_values]
        return format_answer(sum((v - f) ** 2 for v, f in zip(y, fitted)) / len(y))
    except Exception:
        return None

def r_squared(y_values: Sequence[Any], fitted_values: Sequence[Any]) -> str | None:
    """Description:
    Use when the coefficient of determination for paired observed and fitted responses is required. Trigger only when both sequences describe the same observations in the same order and the observed responses are not all equal. Do not use when SST = sum((y_i - mean(y))^2) is zero.

    Args:
        y_values: Nonempty sequence of observed response values y_i in observation order. The values must not all be equal, because R^2 is undefined when their total sum of squares is zero.
        fitted_values: Nonempty sequence of fitted response values yhat_i, aligned one-for-one and in the same order with y_values.

    Returns:
        The exact R^2 = 1 - sum((y_i - yhat_i)^2)/sum((y_i - mean(y))^2) as a normalized symbolic string, or None when either sequence is empty, their lengths differ, the observed responses are constant, or an entry cannot be parsed.
    """

    try:
        if not y_values or len(y_values) != len(fitted_values):
            return None
        y = [sympy.sympify(v) for v in y_values]
        fitted = [sympy.sympify(v) for v in fitted_values]
        mean_y = sum(y) / len(y)
        ss_tot = sum((v - mean_y) ** 2 for v in y)
        if sympy.simplify(ss_tot) == 0:
            return None
        ss_res = sum((v - f) ** 2 for v, f in zip(y, fitted))
        return format_answer(sympy.simplify(1 - ss_res / ss_tot))
    except Exception:
        return None

def anova_f_statistic(ssr_reduced: Any, ssr_full: Any, df_reduced: int, df_full: int, n: int) -> str | None:
    """Description:
    Use when the partial F statistic for two nested linear-regression models is required from their residual sums of squares and residual degrees of freedom. Trigger only when ssr_reduced belongs to the reduced model and ssr_full belongs to the nested full model. Do not use for unrelated or non-nested model comparisons, and do not use when ssr_full is zero.

    Args:
        ssr_reduced: Residual sum of squares SSR_reduced for the reduced model. Provide a nonnegative number or a SymPy-compatible exact expression; it must be at least ssr_full.
        ssr_full: Residual sum of squares SSR_full for the full model. Provide a strictly positive number or a SymPy-compatible exact expression so the denominator is finite.
        df_reduced: Positive residual degrees of freedom of the reduced model. It must be an integer strictly greater than df_full.
        df_full: Positive residual degrees of freedom of the full model. It must be an integer smaller than df_reduced and smaller than n.
        n: Number of observations used by the full model. It must be an integer strictly greater than df_full.

    Returns:
        The exact statistic F = ((SSR_reduced - SSR_full)/(df_reduced - df_full))/(SSR_full/df_full) as a normalized symbolic string, or None when parsing fails or any nested-model condition is not satisfied.
    """

    try:
        reduced = sympy.sympify(ssr_reduced)
        full = sympy.sympify(ssr_full)
        if (
            not isinstance(df_reduced, int)
            or isinstance(df_reduced, bool)
            or not isinstance(df_full, int)
            or isinstance(df_full, bool)
            or not isinstance(n, int)
            or isinstance(n, bool)
            or df_reduced <= df_full
            or df_full <= 0
            or n <= df_full
        ):
            return None
        reduction = sympy.simplify(reduced - full)
        if reduced.is_nonnegative is not True or full.is_positive is not True:
            return None
        if reduction.is_nonnegative is not True:
            return None
        f_statistic = (reduction / (df_reduced - df_full)) / (full / df_full)
        return format_answer(sympy.simplify(f_statistic))
    except Exception:
        return None


__all__ = [
    "ols_coefficients",
    "regression_residuals",
    "residual_sum_squares",
    "mean_squared_error",
    "r_squared",
    "anova_f_statistic",
]
