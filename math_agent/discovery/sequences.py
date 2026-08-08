from __future__ import annotations

"""Exact finite-sequence pattern discovery and falsification utilities.

All candidates produced here are labelled as finite-range evidence.  Even a
formula matching every supplied term is a conjecture until a separate proof
discharges the corresponding proof obligation.
"""

from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from typing import Any, Callable, Iterable, List, Optional, Sequence, Tuple, Union

import sympy as sp
from sympy.concrete.guess import guess as sympy_guess

from .spec import DiscoveryProfile


ExactInput = Union[int, Fraction, sp.Expr]


class SequencePatternKind(str, Enum):
    """Kinds of exact finite-range patterns currently recognized."""

    FINITE_DIFFERENCE = "finite_difference"
    RATIONAL_RATIO = "rational_ratio"
    SYMPY_GUESS = "sympy_guess"


@dataclass(frozen=True)
class FormulaCounterexample:
    """First supplied index at which a candidate formula fails."""

    index: int
    actual: sp.Expr
    predicted: sp.Expr


@dataclass(frozen=True)
class FormulaVerificationResult:
    """Finite-range verification result for a callable or symbolic formula."""

    holds_on_tested_range: bool
    tested_count: int
    start_index: int
    end_index: Optional[int]
    counterexample: Optional[FormulaCounterexample]


@dataclass(frozen=True)
class SequenceCandidate:
    """One exact conjecture supported by, but not proved by, finite data."""

    kind: SequencePatternKind
    formula: sp.Expr
    index_symbol: sp.Symbol
    source: str
    fit_term_count: int
    validation_term_count: int
    verification: FormulaVerificationResult
    ratio: Optional[sp.Expr] = None
    recurrence: Optional[sp.Expr] = None


@dataclass(frozen=True)
class SequenceDiscoveryResult:
    """Exact input data plus deduplicated finite-range candidate formulas."""

    values: Tuple[sp.Expr, ...]
    start_index: int
    candidates: Tuple[SequenceCandidate, ...]
    diagnostics: Tuple[str, ...] = ()


def _to_exact_expr(value: Any, *, label: str = "value") -> sp.Expr:
    if isinstance(value, (float, complex)):
        raise TypeError("{} must be exact, not {}".format(label, type(value).__name__))
    expression = sp.sympify(value)
    if expression.atoms(sp.Float):
        raise TypeError("{} contains an inexact SymPy Float".format(label))
    if expression.free_symbols or expression.is_number is False:
        raise TypeError("{} must be an exact numeric value".format(label))
    return expression


def _equal_exact(left: sp.Expr, right: sp.Expr) -> bool:
    difference = sp.simplify(left - right)
    return bool(difference == 0)


def verify_candidate_formula(
    values: Sequence[ExactInput],
    formula: Union[sp.Expr, Callable[[int], ExactInput]],
    *,
    start_index: int = 0,
    symbol: Optional[sp.Symbol] = None,
) -> FormulaVerificationResult:
    """Check a candidate on exact supplied terms and return its first failure.

    This function intentionally claims only ``holds_on_tested_range``.  It is a
    counterexample finder for finite data, not a proof of a universal formula.
    """

    exact_values = tuple(_to_exact_expr(item, label="sequence term") for item in values)
    expression: Optional[sp.Expr] = None
    active_symbol = symbol
    if not callable(formula):
        expression = sp.sympify(formula)
        if expression.atoms(sp.Float):
            raise TypeError("formula contains an inexact SymPy Float")
        free_symbols = tuple(expression.free_symbols)
        if active_symbol is None:
            if len(free_symbols) > 1:
                raise ValueError("symbol is required when a formula has multiple free symbols")
            active_symbol = free_symbols[0] if free_symbols else sp.Symbol("n", integer=True)

    tested = 0
    for offset, actual in enumerate(exact_values):
        index = start_index + offset
        if callable(formula):
            predicted = _to_exact_expr(formula(index), label="predicted term")
        else:
            assert expression is not None and active_symbol is not None
            predicted = sp.simplify(expression.subs(active_symbol, index))
            predicted = _to_exact_expr(predicted, label="predicted term")
        tested += 1
        if not _equal_exact(actual, predicted):
            return FormulaVerificationResult(
                holds_on_tested_range=False,
                tested_count=tested,
                start_index=start_index,
                end_index=index,
                counterexample=FormulaCounterexample(index, actual, predicted),
            )

    end_index = start_index + len(exact_values) - 1 if exact_values else None
    return FormulaVerificationResult(
        holds_on_tested_range=True,
        tested_count=tested,
        start_index=start_index,
        end_index=end_index,
        counterexample=None,
    )


def _finite_difference_candidate(
    values: Tuple[sp.Expr, ...],
    *,
    start_index: int,
    profile: DiscoveryProfile,
) -> Optional[SequenceCandidate]:
    if not values:
        return None
    n = sp.Symbol("n", integer=True)
    row = list(values)
    first_entries: List[sp.Expr] = [row[0]]

    for order in range(profile.max_difference_order + 1):
        fit_terms = order + 1
        if (
            len(row) >= 2
            and len(values) >= fit_terms + profile.min_validation_terms
            and all(_equal_exact(item, row[0]) for item in row[1:])
        ):
            formula = sp.simplify(
                sum(
                    first_entries[degree] * sp.binomial(n - start_index, degree)
                    for degree in range(order + 1)
                )
            )
            verification = verify_candidate_formula(
                values, formula, start_index=start_index, symbol=n
            )
            return SequenceCandidate(
                kind=SequencePatternKind.FINITE_DIFFERENCE,
                formula=formula,
                index_symbol=n,
                source="exact finite differences",
                fit_term_count=fit_terms,
                validation_term_count=len(values) - fit_terms,
                verification=verification,
            )
        if order >= profile.max_difference_order or len(row) <= 1:
            break
        row = [sp.simplify(row[index + 1] - row[index]) for index in range(len(row) - 1)]
        if row:
            first_entries.append(row[0])
    return None


def _fit_rational_function(
    points: Sequence[Tuple[int, sp.Expr]], degree_numerator: int, degree_denominator: int
) -> Optional[sp.Expr]:
    """Fit a unique rational function using exact homogeneous linear algebra."""

    rows = []
    for index, value in points:
        rows.append(
            [sp.Integer(index) ** power for power in range(degree_numerator + 1)]
            + [
                -value * sp.Integer(index) ** power
                for power in range(degree_denominator + 1)
            ]
        )
    nullspace = sp.Matrix(rows).nullspace()
    if len(nullspace) != 1:
        return None
    vector = nullspace[0]
    n = sp.Symbol("n", integer=True)
    numerator = sum(vector[power] * n ** power for power in range(degree_numerator + 1))
    denominator = sum(
        vector[degree_numerator + 1 + power] * n ** power
        for power in range(degree_denominator + 1)
    )
    if sp.simplify(denominator) == 0:
        return None
    return sp.cancel(numerator / denominator)


def _rational_ratio_candidates(
    values: Tuple[sp.Expr, ...],
    *,
    start_index: int,
    profile: DiscoveryProfile,
) -> List[SequenceCandidate]:
    if len(values) < 2 or any(value == 0 for value in values[:-1]):
        return []
    n = sp.Symbol("n", integer=True)
    ratios = [sp.cancel(values[index + 1] / values[index]) for index in range(len(values) - 1)]
    points = [(start_index + index, value) for index, value in enumerate(ratios)]
    candidates: List[SequenceCandidate] = []

    for total_degree in range(profile.max_ratio_degree + 1):
        for numerator_degree in range(total_degree + 1):
            denominator_degree = total_degree - numerator_degree
            fit_points = numerator_degree + denominator_degree + 1
            if len(points) < fit_points + profile.min_validation_terms:
                continue
            ratio = _fit_rational_function(
                points[:fit_points], numerator_degree, denominator_degree
            )
            if ratio is None:
                continue
            valid = True
            for index, actual_ratio in points:
                denominator = sp.denom(ratio)
                if sp.simplify(denominator.subs(n, index)) == 0:
                    valid = False
                    break
                if not _equal_exact(actual_ratio, sp.simplify(ratio.subs(n, index))):
                    valid = False
                    break
            if not valid:
                continue

            product_index = sp.Symbol("k", integer=True)
            product_ratio = ratio.subs(n, product_index)
            # Keep the product symbolic.  Eager ``simplify`` may rewrite a
            # perfectly exact rational product through Gamma functions whose
            # complex roots trigger invalid ordering comparisons in SymPy.
            # Substitution at a concrete integer index still evaluates the
            # finite product exactly in ``verify_candidate_formula``.
            formula = values[0] * sp.Product(
                product_ratio, (product_index, start_index, n - 1)
            )
            verification = verify_candidate_formula(
                values, formula, start_index=start_index, symbol=n
            )
            if not verification.holds_on_tested_range:
                continue
            sequence_function = sp.Function("a")
            recurrence = sp.Eq(sequence_function(n + 1), ratio * sequence_function(n))
            candidates.append(
                SequenceCandidate(
                    kind=SequencePatternKind.RATIONAL_RATIO,
                    formula=formula,
                    index_symbol=n,
                    source="exact rational interpolation of adjacent ratios",
                    fit_term_count=fit_points + 1,
                    validation_term_count=len(points) - fit_points,
                    verification=verification,
                    ratio=ratio,
                    recurrence=recurrence,
                )
            )
        if candidates:
            break
    return candidates


def sympy_guess_exact(
    values: Sequence[ExactInput],
    *,
    start_index: int = 0,
    max_candidates: int = 8,
    iterations: int = 2,
) -> Tuple[SequenceCandidate, ...]:
    """Wrap ``sympy.concrete.guess`` with exactness and range verification.

    SymPy numbers terms from one internally.  Returned formulas are translated
    to the caller's ``start_index`` and independently checked against every
    supplied value before being exposed as candidates.
    """

    exact_values = tuple(_to_exact_expr(item, label="sequence term") for item in values)
    if not exact_values or max_candidates <= 0:
        return ()
    raw_candidates = sympy_guess(
        list(exact_values), all=True, evaluate=True, niter=iterations
    )
    n = sp.Symbol("n", integer=True)
    results: List[SequenceCandidate] = []
    seen = set()
    for raw_formula in raw_candidates:
        formula = sp.sympify(raw_formula)
        free_symbols = tuple(formula.free_symbols)
        if len(free_symbols) > 1:
            continue
        if free_symbols:
            formula = formula.subs(free_symbols[0], n - start_index + 1)
        formula = sp.simplify(formula)
        key = sp.srepr(formula)
        if key in seen:
            continue
        seen.add(key)
        verification = verify_candidate_formula(
            exact_values, formula, start_index=start_index, symbol=n
        )
        if not verification.holds_on_tested_range:
            continue
        results.append(
            SequenceCandidate(
                kind=SequencePatternKind.SYMPY_GUESS,
                formula=formula,
                index_symbol=n,
                source="sympy.concrete.guess",
                fit_term_count=len(exact_values),
                validation_term_count=0,
                verification=verification,
            )
        )
        if len(results) >= max_candidates:
            break
    return tuple(results)


def discover_exact_sequence(
    values: Sequence[ExactInput],
    *,
    start_index: int = 0,
    profile: Optional[DiscoveryProfile] = None,
) -> SequenceDiscoveryResult:
    """Discover several exact candidate descriptions for a finite sequence."""

    active_profile = profile or DiscoveryProfile()
    exact_values = tuple(_to_exact_expr(item, label="sequence term") for item in values)
    candidates: List[SequenceCandidate] = []
    diagnostics: List[str] = []

    difference = _finite_difference_candidate(
        exact_values, start_index=start_index, profile=active_profile
    )
    if difference is not None:
        candidates.append(difference)
    candidates.extend(
        _rational_ratio_candidates(
            exact_values, start_index=start_index, profile=active_profile
        )
    )
    if active_profile.enable_sympy_guess:
        try:
            candidates.extend(
                sympy_guess_exact(
                    exact_values,
                    start_index=start_index,
                    max_candidates=active_profile.max_sympy_candidates,
                    iterations=active_profile.sympy_guess_iterations,
                )
            )
        except (ArithmeticError, TypeError, ValueError, ZeroDivisionError) as exc:
            diagnostics.append("SymPy guess failed: {}".format(exc))

    deduplicated: List[SequenceCandidate] = []
    seen_formulas = set()
    for candidate in candidates:
        # ``srepr`` is deliberately taken without global simplification; see
        # the exact-product note in ``_rational_ratio_candidates``.
        key = sp.srepr(candidate.formula)
        if key in seen_formulas:
            continue
        seen_formulas.add(key)
        deduplicated.append(candidate)
    return SequenceDiscoveryResult(
        values=exact_values,
        start_index=start_index,
        candidates=tuple(deduplicated),
        diagnostics=tuple(diagnostics),
    )


__all__ = [
    "FormulaCounterexample",
    "FormulaVerificationResult",
    "SequenceCandidate",
    "SequenceDiscoveryResult",
    "SequencePatternKind",
    "discover_exact_sequence",
    "sympy_guess_exact",
    "verify_candidate_formula",
]
