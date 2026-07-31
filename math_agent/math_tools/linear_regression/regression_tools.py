"""Linear Regression tools (????)."""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from ..basic_common.formatter import format_answer


def ols_coefficients(x_matrix: Sequence[Sequence[Any]], y_values: Sequence[Any]) -> str | None:
    """Description:
    Compute ordinary least-squares regression coefficients from a design matrix and response vector.

    Args:
        x_matrix: A rectangular two-dimensional JSON design matrix, for example [[1, 2], [1, 3]], with one observation per row. Never flatten the rows.
        y_values: A JSON array of values required as y values by ols coefficients.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x_mat = sympy.Matrix(x_matrix)
        y_vec = sympy.Matrix(y_values)
        beta = (x_mat.T * x_mat).inv() * x_mat.T * y_vec
        return format_answer(beta)
    except Exception:
        return None

def regression_residuals(x_matrix: Sequence[Sequence[Any]], y_values: Sequence[Any]) -> str | None:
    """Description:
    Compute observed-minus-fitted residuals from a design matrix, responses, and OLS coefficients.

    Args:
        x_matrix: A rectangular two-dimensional JSON design matrix, for example [[1, 2], [1, 3]], with one observation per row. Never flatten the rows.
        y_values: A JSON array of values required as y values by regression residuals.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        x_mat = sympy.Matrix(x_matrix)
        y_vec = sympy.Matrix(y_values)
        beta = (x_mat.T * x_mat).inv() * x_mat.T * y_vec
        return format_answer(y_vec - x_mat * beta)
    except Exception:
        return None

def residual_sum_squares(y_values: Sequence[Any], fitted_values: Sequence[Any]) -> str | None:
    """Description:
    Compute the sum of squared differences between observed and fitted values.

    Args:
        y_values: A JSON array of values required as y values by residual sum squares.
        fitted_values: A JSON array of fitted values aligned with y_values.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        y = [sympy.sympify(v) for v in y_values]
        fitted = [sympy.sympify(v) for v in fitted_values]
        return format_answer(sum((v - f) ** 2 for v, f in zip(y, fitted)))
    except Exception:
        return None

def mean_squared_error(y_values: Sequence[Any], fitted_values: Sequence[Any]) -> str | None:
    """Description:
    Compute the mean squared difference between observed and fitted values.

    Args:
        y_values: A JSON array of values required as y values by mean squared error.
        fitted_values: A JSON array of fitted values aligned with y_values.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        y = [sympy.sympify(v) for v in y_values]
        fitted = [sympy.sympify(v) for v in fitted_values]
        return format_answer(sum((v - f) ** 2 for v, f in zip(y, fitted)) / len(y))
    except Exception:
        return None

def r_squared(y_values: Sequence[Any], fitted_values: Sequence[Any]) -> str | None:
    """Description:
    Compute the coefficient of determination from observed and fitted values.

    Args:
        y_values: A JSON array of values required as y values by r squared.
        fitted_values: A JSON array of fitted values aligned with y_values.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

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
    """Description:
    Compute the nested-model ANOVA F statistic from residual sums of squares and degrees of freedom.

    Args:
        ssr_reduced: The residual sum of squares for the reduced regression model.
        ssr_full: The residual sum of squares for the full regression model.
        df_reduced: The positive residual degrees of freedom of the reduced model.
        df_full: The positive residual degrees of freedom of the full model.
        n: The total number of observations in the full regression model.

    Returns:
        The computed mathematical result as a normalized symbolic string, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        numerator = (sympy.sympify(ssr_reduced) - sympy.sympify(ssr_full)) / (df_full - df_reduced)
        denominator = sympy.sympify(ssr_full) / (n - df_full)
        return format_answer(sympy.simplify(numerator / denominator))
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
