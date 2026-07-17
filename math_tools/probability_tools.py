"""概率论工具：条件概率、分布、期望、方差和随机变量变换。"""

from __future__ import annotations

from typing import Any, Sequence

import sympy

from math_tools.common.formatter import format_answer


def conditional_probability(p_a_and_b: Any, p_b: Any) -> str | None:
    """条件概率 P(A|B)=P(A∩B)/P(B)。"""

    try:
        return format_answer(sympy.simplify(sympy.sympify(p_a_and_b) / sympy.sympify(p_b)))
    except Exception:
        return None


def total_probability(part_probabilities: Sequence[Any], conditional_probabilities: Sequence[Any]) -> str | None:
    """全概率公式：sum P(B_i)P(A|B_i)。"""

    try:
        total = sum(sympy.sympify(p) * sympy.sympify(c) for p, c in zip(part_probabilities, conditional_probabilities))
        return format_answer(sympy.simplify(total))
    except Exception:
        return None


def bayes_probability(prior: Any, likelihood: Any, evidence: Any) -> str | None:
    """Bayes 公式：P(B|A)=P(B)P(A|B)/P(A)。"""

    try:
        return format_answer(sympy.simplify(sympy.sympify(prior) * sympy.sympify(likelihood) / sympy.sympify(evidence)))
    except Exception:
        return None


def are_independent(p_a: Any, p_b: Any, p_a_and_b: Any) -> bool | None:
    """事件独立性判断。"""

    try:
        return sympy.simplify(sympy.sympify(p_a) * sympy.sympify(p_b) - sympy.sympify(p_a_and_b)) == 0
    except Exception:
        return None


def expectation_discrete(values: Sequence[Any], probabilities: Sequence[Any]) -> str | None:
    """离散随机变量期望。"""

    try:
        result = sum(sympy.sympify(x) * sympy.sympify(p) for x, p in zip(values, probabilities))
        return format_answer(sympy.simplify(result))
    except Exception:
        return None


def variance_discrete(values: Sequence[Any], probabilities: Sequence[Any]) -> str | None:
    """离散随机变量方差。"""

    try:
        mean = sum(sympy.sympify(x) * sympy.sympify(p) for x, p in zip(values, probabilities))
        second = sum(sympy.sympify(x) ** 2 * sympy.sympify(p) for x, p in zip(values, probabilities))
        return format_answer(sympy.simplify(second - mean**2))
    except Exception:
        return None


def covariance_discrete(x_values: Sequence[Any], y_values: Sequence[Any], probabilities: Sequence[Any]) -> str | None:
    """离散二维随机变量协方差。"""

    try:
        ex = sum(sympy.sympify(x) * sympy.sympify(p) for x, p in zip(x_values, probabilities))
        ey = sum(sympy.sympify(y) * sympy.sympify(p) for y, p in zip(y_values, probabilities))
        exy = sum(sympy.sympify(x) * sympy.sympify(y) * sympy.sympify(p) for x, y, p in zip(x_values, y_values, probabilities))
        return format_answer(sympy.simplify(exy - ex * ey))
    except Exception:
        return None


def bernoulli_stats(p: Any) -> dict[str, str] | None:
    """Bernoulli 分布期望和方差。"""

    try:
        p_val = sympy.sympify(p)
        return {"mean": format_answer(p_val), "variance": format_answer(p_val * (1 - p_val))}
    except Exception:
        return None


def binomial_stats(n: Any, p: Any) -> dict[str, str] | None:
    """Binomial(n,p) 期望和方差。"""

    try:
        n_val = sympy.sympify(n)
        p_val = sympy.sympify(p)
        return {"mean": format_answer(n_val * p_val), "variance": format_answer(n_val * p_val * (1 - p_val))}
    except Exception:
        return None


def poisson_stats(lam: Any) -> dict[str, str] | None:
    """Poisson(lambda) 期望和方差。"""

    try:
        value = sympy.sympify(lam)
        return {"mean": format_answer(value), "variance": format_answer(value)}
    except Exception:
        return None


def uniform_continuous_stats(a: Any, b: Any) -> dict[str, str] | None:
    """连续均匀分布 U(a,b) 期望和方差。"""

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
    """指数分布 Exp(lambda) 期望和方差。"""

    try:
        lam = sympy.sympify(rate)
        return {"mean": format_answer(1 / lam), "variance": format_answer(1 / lam**2)}
    except Exception:
        return None


def normal_standard_cdf(x: Any) -> str | None:
    """标准正态分布 CDF。"""

    try:
        value = sympy.sympify(x)
        return format_answer(sympy.Rational(1, 2) * (1 + sympy.erf(value / sympy.sqrt(2))))
    except Exception:
        return None


def moment_generating_function_discrete(values: Sequence[Any], probabilities: Sequence[Any], variable: str = "t") -> str | None:
    """离散随机变量矩母函数。"""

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
    "moment_generating_function_discrete",
]
