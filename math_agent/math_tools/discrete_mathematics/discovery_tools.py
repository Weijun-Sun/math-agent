"""JSON-safe adapters for exact finite-sequence discovery.

These adapters expose only exact numeric arrays and symbolic formulas.  The
callable-based state-search engine remains internal because arbitrary transition
callables are not a safe native-tool contract.
"""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_agent.discovery import (
    DiscoveryProfile,
    discover_exact_sequence as _discover_exact_sequence,
    verify_candidate_formula as _verify_candidate_formula,
)


def discover_exact_sequence(
    values: list[Any],
    start_index: int = 0,
    max_difference_order: int = 5,
    max_ratio_degree: int = 4,
    min_validation_terms: int = 2,
    enable_sympy_guess: bool = True,
) -> dict[str, Any]:
    """Description:
    Generate finite-range conjectures from an explicitly supplied exact sequence. Every result is labelled as experimental and must not be treated as a universal proof.

    Args:
        values: Exact integer or rational sequence terms; rational strings such as "33/16" are accepted and floating-point values are rejected.
        start_index: Integer index assigned to the first supplied term.
        max_difference_order: Maximum exact finite-difference order to inspect.
        max_ratio_degree: Maximum total degree for an adjacent rational-ratio fit.
        min_validation_terms: Minimum number of holdout terms not needed to fit a candidate.
        enable_sympy_guess: Whether to add candidates from SymPy's exact sequence guesser.

    Returns:
        A JSON-safe finite-range evidence object containing exact terms, candidate formulas and recurrences, holdout counts, diagnostics, and an explicit universal_proof=false marker.
    """

    profile = DiscoveryProfile(
        max_difference_order=int(max_difference_order),
        max_ratio_degree=int(max_ratio_degree),
        min_validation_terms=int(min_validation_terms),
        enable_sympy_guess=bool(enable_sympy_guess),
    )
    result = _discover_exact_sequence(
        values,
        start_index=int(start_index),
        profile=profile,
    )
    candidates = []
    for index, candidate in enumerate(result.candidates, start=1):
        candidates.append(
            {
                "candidate_id": f"sequence_candidate_{index}",
                "kind": candidate.kind.value,
                "formula": str(candidate.formula),
                "index_symbol": str(candidate.index_symbol),
                "ratio": str(candidate.ratio) if candidate.ratio is not None else "",
                "recurrence": str(candidate.recurrence) if candidate.recurrence is not None else "",
                "source": candidate.source,
                "status": "verified_on_range",
                "fit_term_count": candidate.fit_term_count,
                "validation_term_count": candidate.validation_term_count,
                "verification": _verification_dict(candidate.verification),
            }
        )
    end_index = result.start_index + len(result.values) - 1 if result.values else None
    return {
        "status": "experimental",
        "evidence_scope": {
            "kind": "finite_range",
            "start_index": result.start_index,
            "end_index": end_index,
            "term_count": len(result.values),
            "universal_proof": False,
        },
        "exact_values": [str(value) for value in result.values],
        "candidates": candidates,
        "diagnostics": list(result.diagnostics),
    }


def verify_discovery_formula(
    values: list[Any],
    formula: str,
    start_index: int = 0,
    index_symbol: str = "n",
) -> dict[str, Any]:
    """Description:
    Test one explicit symbolic sequence formula on supplied exact terms and return the first exact counterexample. Passing all supplied terms is finite-range evidence, not proof.

    Args:
        values: Exact integer or rational sequence terms; use rational strings instead of floating-point approximations.
        formula: SymPy-compatible expression in the stated index symbol.
        start_index: Integer index assigned to the first supplied term.
        index_symbol: Valid symbol name used by formula, normally n.

    Returns:
        A JSON-safe finite-range verification report with the tested interval, pass/fail status, first exact counterexample when present, and universal_proof=false.
    """

    symbol_name = str(index_symbol or "n").strip()
    if not symbol_name.isidentifier():
        raise ValueError("index_symbol must be a valid identifier")
    symbol = sp.Symbol(symbol_name, integer=True)
    expression = sp.sympify(str(formula or ""), locals={symbol_name: symbol})
    result = _verify_candidate_formula(
        values,
        expression,
        start_index=int(start_index),
        symbol=symbol,
    )
    return {
        "status": "verified_on_range" if result.holds_on_tested_range else "rejected",
        "formula": str(expression),
        "index_symbol": symbol_name,
        "universal_proof": False,
        "verification": _verification_dict(result),
    }


def _verification_dict(result: Any) -> dict[str, Any]:
    counterexample = result.counterexample
    return {
        "holds_on_tested_range": bool(result.holds_on_tested_range),
        "tested_count": int(result.tested_count),
        "start_index": int(result.start_index),
        "end_index": result.end_index,
        "counterexample": (
            {
                "index": int(counterexample.index),
                "actual": str(counterexample.actual),
                "predicted": str(counterexample.predicted),
            }
            if counterexample is not None
            else None
        ),
    }


__all__ = ["discover_exact_sequence", "verify_discovery_formula"]
