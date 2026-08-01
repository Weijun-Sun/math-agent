"""Deterministic rule adapters for Abstract Algebra."""

from __future__ import annotations

from typing import Any

import sympy


def _run_rule(problem: str, rule_name: str, subject: str) -> dict[str, Any] | None:
    from math_agent.rule_tools.rule_solvers import solve_problem_by_rule

    result = solve_problem_by_rule(problem, rule_name, subject)
    if result is None:
        return None

    answer = str(result.get("final_answer") or "")
    summaries = {
        "number_theory_arithmetic": f"Parsed one explicit integer-arithmetic operation and obtained {answer}.",
        "finite_field_generator_count": f"Applied Mobius inversion to count full-degree field elements and obtained {answer}.",
        "cyclic_group_generator_count": f"Applied Euler's totient to the cyclic-group order and obtained {answer} generators.",
        "zn_unit_count": f"Applied Euler's totient to the quotient-ring modulus and obtained {answer} units.",
    }
    hints = {
        "number_theory_arithmetic": "Check positivity of moduli and compatibility of congruences before applying modular arithmetic rules.",
        "finite_field_generator_count": "The extension field order must be a proper integer power of the base field order.",
        "cyclic_group_generator_count": "A cyclic group of order n has exactly phi(n) generators.",
        "zn_unit_count": "The unit group of Z/nZ has exactly phi(n) elements.",
    }
    result["solution_summary"] = summaries.get(rule_name, result.get("solution_summary", ""))
    result["learning_hint"] = hints.get(rule_name, result.get("learning_hint", ""))
    return result


def _is_prime_power(value: int) -> bool:
    return value >= 2 and len(sympy.factorint(value)) == 1


def rule_number_theory_arithmetic(
    problem: str,
) -> dict[str, Any] | None:
    """Description:
    Use this tool whenever one short explicit text request asks for exactly one supported integer-arithmetic operation: gcd, modular inverse, CRT, Euler's totient, or modular exponentiation. Do not manually parse or solve the arithmetic, and do not pass multi-step or ambiguous problems. Treat a returned final_answer as authoritative for the parsed operation; a missing result means the text was not safely recognized.

    Args:
        problem: A short textual calculation using a supported explicit form such as gcd(a,b), modular inverse of a mod m, x congruent to r mod m, varphi(n), or base^exponent mod modulus.

    Returns:
        A StructuredResult object whose final_answer is the normalized integer, residue, or no-solution text; None when no supported unambiguous pattern is parsed.
    """

    return _run_rule(problem, "number_theory_arithmetic", "abstract_algebra")


def rule_finite_field_generator_count(
    base_field_order: int,
    extension_field_order: int,
) -> dict[str, Any] | None:
    """Description:
    Use this tool whenever the exact number of elements generating a stated finite-field extension F_Q over F_q is required. Do not manually apply Mobius inversion, count candidate elements, or infer the extension degree before calling this tool. Treat the returned final_answer as the authoritative generator count when the two field orders define a valid proper extension.

    Args:
        base_field_order: The prime-power order q of the base field F_q, for example 2 for F_2.
        extension_field_order: The prime-power order Q of the extension field F_Q; Q must equal q^n for an integer n > 1.

    Returns:
        A StructuredResult object whose final_answer is the number of elements of degree n over F_q; None when the orders do not define a proper finite-field extension.
    """

    if not _is_prime_power(base_field_order) or not _is_prime_power(extension_field_order):
        return None
    problem = (
        f"finite field F_{extension_field_order} over F_{base_field_order}; "
        f"count alpha that generate F_{extension_field_order} over F_{base_field_order}"
    )
    return _run_rule(problem, "finite_field_generator_count", "abstract_algebra")


def rule_cyclic_group_generator_count(
    order: int,
) -> dict[str, Any] | None:
    """Description:
    Use this tool whenever the exact number of generators of a finite cyclic group with a stated positive order is required. Do not manually compute Euler's totient or enumerate group elements before calling this tool. Treat the returned final_answer as the authoritative generator count for the stated cyclic-group order.

    Args:
        order: The positive integer order n of the finite cyclic group C_n.

    Returns:
        A StructuredResult object whose final_answer is phi(order); None when order is not positive.
    """

    if order < 1:
        return None
    return _run_rule(
        f"cyclic group C_{order}; count generators",
        "cyclic_group_generator_count",
        "abstract_algebra",
    )


def rule_zn_unit_count(
    modulus: int,
) -> dict[str, Any] | None:
    """Description:
    Use this tool whenever the exact number of units in the quotient ring Z/nZ is required for a stated positive modulus. Do not manually compute Euler's totient or enumerate residue classes before calling this tool. Treat the returned final_answer as the authoritative unit count for the stated modulus.

    Args:
        modulus: The positive integer modulus n defining the quotient ring Z/nZ.

    Returns:
        A StructuredResult object whose final_answer is phi(modulus); None when modulus is not positive.
    """

    if modulus < 1:
        return None
    return _run_rule(
        f"units in Z/{modulus}Z",
        "zn_unit_count",
        "abstract_algebra",
    )
