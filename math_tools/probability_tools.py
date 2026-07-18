"""概率论工具：离散分布、连续分布和基础统计量。"""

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
    """全概率公式。"""

    try:
        total = sum(sympy.sympify(p) * sympy.sympify(c) for p, c in zip(part_probabilities, conditional_probabilities))
        return format_answer(sympy.simplify(total))
    except Exception:
        return None


def bayes_probability(prior: Any, likelihood: Any, evidence: Any) -> str | None:
    """Bayes 公式。"""

    try:
        return format_answer(sympy.simplify(sympy.sympify(prior) * sympy.sympify(likelihood) / sympy.sympify(evidence)))
    except Exception:
        return None


def are_independent(p_a: Any, p_b: Any, p_a_and_b: Any) -> bool | None:
    """判断两个事件是否独立。"""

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
    """Bernoulli 分布的均值和方差。"""

    try:
        p_val = sympy.sympify(p)
        return {"mean": format_answer(p_val), "variance": format_answer(p_val * (1 - p_val))}
    except Exception:
        return None


def binomial_stats(n: Any, p: Any) -> dict[str, str] | None:
    """Binomial(n, p) 的均值和方差。"""

    try:
        n_val = sympy.sympify(n)
        p_val = sympy.sympify(p)
        return {"mean": format_answer(n_val * p_val), "variance": format_answer(n_val * p_val * (1 - p_val))}
    except Exception:
        return None


def poisson_stats(lam: Any) -> dict[str, str] | None:
    """Poisson(lambda) 的均值和方差。"""

    try:
        value = sympy.sympify(lam)
        return {"mean": format_answer(value), "variance": format_answer(value)}
    except Exception:
        return None


def uniform_continuous_stats(a: Any, b: Any) -> dict[str, str] | None:
    """连续均匀分布 U(a, b) 的均值和方差。"""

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
    """指数分布 Exp(lambda) 的均值和方差。"""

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


def binomial_pmf(n: Any, k: Any, p: Any) -> str | None:
    """二项分布 P(X=k)。"""

    try:
        n_val = sympy.sympify(n)
        k_val = sympy.sympify(k)
        p_val = sympy.sympify(p)
        expr = sympy.binomial(n_val, k_val) * p_val**k_val * (1 - p_val) ** (n_val - k_val)
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def binomial_cdf(n: Any, k: Any, p: Any) -> str | None:
    """二项分布 P(X<=k)。"""

    try:
        n_val = int(sympy.sympify(n))
        k_val = int(sympy.sympify(k))
        p_val = sympy.sympify(p)
        expr = sum(sympy.binomial(n_val, i) * p_val**i * (1 - p_val) ** (n_val - i) for i in range(k_val + 1))
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def poisson_pmf(k: Any, lam: Any) -> str | None:
    """泊松分布 P(X=k)。"""

    try:
        k_val = sympy.sympify(k)
        lam_val = sympy.sympify(lam)
        expr = sympy.exp(-lam_val) * lam_val**k_val / sympy.factorial(k_val)
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def poisson_cdf(k: Any, lam: Any) -> str | None:
    """泊松分布 P(X<=k)。"""

    try:
        k_val = int(sympy.sympify(k))
        lam_val = sympy.sympify(lam)
        expr = sum(sympy.exp(-lam_val) * lam_val**i / sympy.factorial(i) for i in range(k_val + 1))
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def normal_pdf(x: Any, mean: Any = 0, sigma: Any = 1) -> str | None:
    """正态分布密度函数。"""

    try:
        x_val = sympy.sympify(x)
        mu = sympy.sympify(mean)
        sig = sympy.sympify(sigma)
        expr = sympy.exp(-((x_val - mu) ** 2) / (2 * sig**2)) / (sig * sympy.sqrt(2 * sympy.pi))
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def normal_cdf(x: Any, mean: Any = 0, sigma: Any = 1) -> str | None:
    """正态分布分布函数。"""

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
    """指数分布密度函数。"""

    try:
        x_val = sympy.sympify(x)
        lam = sympy.sympify(rate)
        expr = lam * sympy.exp(-lam * x_val)
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def exponential_cdf(x: Any, rate: Any) -> str | None:
    """指数分布分布函数。"""

    try:
        x_val = sympy.sympify(x)
        lam = sympy.sympify(rate)
        expr = 1 - sympy.exp(-lam * x_val)
        return format_answer(sympy.simplify(expr))
    except Exception:
        return None


def continuous_expectation(pdf: Any, variable: str = "x", lower: Any = -sympy.oo, upper: Any = sympy.oo) -> str | None:
    """由密度函数计算连续型随机变量期望。"""

    symbol = sympy.Symbol(variable)
    try:
        density = sympy.sympify(pdf, locals={variable: symbol})
        result = sympy.integrate(symbol * density, (symbol, sympy.sympify(lower), sympy.sympify(upper)))
        return format_answer(sympy.simplify(result))
    except Exception:
        return None


def continuous_variance(pdf: Any, variable: str = "x", lower: Any = -sympy.oo, upper: Any = sympy.oo) -> str | None:
    """由密度函数计算连续型随机变量方差。"""

    symbol = sympy.Symbol(variable)
    try:
        density = sympy.sympify(pdf, locals={variable: symbol})
        mean = sympy.integrate(symbol * density, (symbol, sympy.sympify(lower), sympy.sympify(upper)))
        second = sympy.integrate(symbol**2 * density, (symbol, sympy.sympify(lower), sympy.sympify(upper)))
        return format_answer(sympy.simplify(second - mean**2))
    except Exception:
        return None


def probability_from_pdf(pdf: Any, variable: str, lower: Any, upper: Any) -> str | None:
    """由密度函数积分求区间概率。"""

    symbol = sympy.Symbol(variable)
    try:
        density = sympy.sympify(pdf, locals={variable: symbol})
        result = sympy.integrate(density, (symbol, sympy.sympify(lower), sympy.sympify(upper)))
        return format_answer(sympy.simplify(result))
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
