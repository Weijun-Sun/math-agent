"""Deterministic integer-arithmetic tools used by Abstract Algebra."""

from __future__ import annotations

from math import gcd, lcm
from typing import Sequence

import sympy


def gcd_lcm(numbers: Sequence[int]) -> dict[str, int]:
    """Description:
    Use this tool whenever the exact greatest common divisor or least common multiple of explicit integers is required. Do not manually apply the Euclidean algorithm, prime-factor reasoning, or calculate an answer before calling this tool. Treat the returned gcd and lcm as the authoritative exact arithmetic result.

    Args:
        numbers: A non-empty array of integers whose common gcd and lcm are requested; zero and negative entries are accepted.

    Returns:
        An object with integer fields gcd and lcm; lcm is zero when any input is zero.
    """

    return {"gcd": gcd(*numbers), "lcm": lcm(*numbers)}

def prime_factorization(number: int) -> dict[int, int] | None:
    """Description:
    Use this tool whenever the exact prime-power factorization of an explicit nonunit integer is required. Do not manually trial-divide, guess factors, or factor the integer before calling this tool. Treat the returned factor-to-exponent mapping as the authoritative exact factorization.

    Args:
        number: The integer to factor; its absolute value must be at least 2.

    Returns:
        A mapping from each prime factor to its positive exponent, including -1 with exponent 1 for a negative input; None for -1, 0, or 1.
    """

    if abs(number) < 2:
        return None
    return dict(sympy.factorint(number))

def modular_inverse(a: int, modulus: int) -> int | None:
    """Description:
    Use this tool whenever the exact multiplicative inverse of an integer modulo a stated modulus is required. Do not manually run the extended Euclidean algorithm or calculate an inverse before calling this tool. Treat the returned canonical residue as authoritative; a missing result means no inverse exists under the stated inputs.

    Args:
        a: Any integer a whose residue class is to be inverted modulo modulus.
        modulus: The integer modulus m; it must satisfy m >= 2.

    Returns:
        The unique inverse in the range 0 through modulus - 1, or None when gcd(a, modulus) is not 1.
    """

    try:
        return int(sympy.mod_inverse(a, modulus))
    except Exception:
        return None

def solve_linear_congruence(a: int, b: int, modulus: int) -> list[int]:
    """Description:
    Use this tool whenever all exact residue-class solutions of a linear congruence a*x congruent to b modulo m are required. Do not manually reduce the congruence, assume coprimality, or enumerate residues before calling this tool. Treat the returned canonical residue list as the authoritative complete solution set.

    Args:
        a: The integer coefficient a multiplying the unknown residue x.
        b: The integer right-hand side b of the congruence.
        modulus: The positive modulus m; m = 1 is allowed and has the single canonical residue 0.

    Returns:
        A sorted array of every solution in the canonical range 0 through modulus - 1, or an empty array when no solution exists.
    """

    if modulus <= 0:
        return []
    g = gcd(a, modulus)
    if b % g != 0:
        return []
    a1, b1, m1 = a // g, b // g, modulus // g
    if m1 == 1:
        x0 = 0
    else:
        inv = modular_inverse(a1 % m1, m1)
        if inv is None:
            return []
        x0 = (inv * b1) % m1
    return sorted((x0 + t * m1) % modulus for t in range(g))


__all__ = [
    "gcd_lcm",
    "prime_factorization",
    "modular_inverse",
    "solve_linear_congruence",
]
