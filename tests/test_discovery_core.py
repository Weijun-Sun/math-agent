from fractions import Fraction

import pytest
import sympy as sp

from math_agent.discovery import (
    DiscoveryProfile,
    LocalOperationProblemSpec,
    ObjectiveSense,
    ProofObligationKind,
    ProofObligationSet,
    ProofObligationStatus,
    SearchTerminationReason,
    SequencePatternKind,
    Transition,
    discover_exact_sequence,
    exact_finite_state_search,
    sympy_guess_exact,
    verify_candidate_formula,
)


def test_structured_problem_spec_and_profile_validate_inputs() -> None:
    spec = LocalOperationProblemSpec(
        name="symmetric token transfer",
        initial_state={"left": 0, "right": 0},
        transition_guard="the selected coordinate is below the cap",
        transition_update="increase the selected coordinate by one",
        objective="maximize the coordinate sum",
        parameters={"cap": 3},
        object_types=("coordinate",),
        symmetries=("swap coordinates",),
    )
    profile = DiscoveryProfile(
        traversal="depth_first",
        objective_sense="minimize",
        max_states=20,
    )

    assert spec.parameters["cap"] == 3
    assert profile.traversal.value == "depth_first"
    assert profile.objective_sense == ObjectiveSense.MINIMIZE

    with pytest.raises(ValueError, match="max_states"):
        DiscoveryProfile(max_states=0)


def test_exact_search_supports_fraction_states_symmetry_and_witnesses() -> None:
    half = Fraction(1, 2)

    def expand(state):
        if sum(state) >= Fraction(3, 2):
            return []
        return [
            Transition((state[0] + half, state[1]), "increment left"),
            Transition((state[0], state[1] + half), "increment right"),
        ]

    result = exact_finite_state_search(
        (Fraction(0), Fraction(0)),
        expand,
        canonicalize=lambda state: tuple(sorted(state)),
        objective=sum,
    )

    assert result.complete is True
    assert result.termination_reason == SearchTerminationReason.EXHAUSTED
    assert result.states_discovered == 6
    assert result.best_score == Fraction(3, 2)
    assert result.best_witness is not None
    assert len(result.best_witness.actions) == 3
    assert sum(result.best_witness.states[-1]) == Fraction(3, 2)


def test_search_reports_budget_truncation_instead_of_claiming_completeness() -> None:
    result = exact_finite_state_search(
        0,
        lambda state: [Transition(state + 1, "increment")] if state < 10 else [],
        profile=DiscoveryProfile(max_states=3),
        objective=lambda state: state,
    )

    assert result.complete is False
    assert result.termination_reason == SearchTerminationReason.STATE_BUDGET
    assert result.states_discovered == 3
    assert result.best_score == 2


def test_reachability_search_returns_certificate_without_exhaustiveness_claim() -> None:
    result = exact_finite_state_search(
        0,
        lambda state: [Transition(state + 1, "increment")] if state < 8 else [],
        profile=DiscoveryProfile(stop_on_goal=True),
        is_goal=lambda state: state == 3,
    )

    assert result.complete is False
    assert result.goal_found is True
    assert result.termination_reason == SearchTerminationReason.GOAL_FOUND
    assert result.goal_witness is not None
    assert result.goal_witness.states == (0, 1, 2, 3)


def test_exact_search_rejects_floating_point_state_values() -> None:
    with pytest.raises(TypeError, match="inexact"):
        exact_finite_state_search(
            (0.0,),
            lambda state: [],
            profile=DiscoveryProfile(require_exact=True),
        )


def test_finite_differences_discover_polynomial_with_holdout_terms() -> None:
    values = [index * index + 2 * index + 3 for index in range(8)]
    result = discover_exact_sequence(
        values,
        start_index=0,
        profile=DiscoveryProfile(enable_sympy_guess=False),
    )

    candidates = [
        item for item in result.candidates if item.kind == SequencePatternKind.FINITE_DIFFERENCE
    ]
    assert candidates
    candidate = candidates[0]
    n = candidate.index_symbol
    assert sp.simplify(candidate.formula - (n ** 2 + 2 * n + 3)) == 0
    assert candidate.validation_term_count >= 2
    assert candidate.verification.holds_on_tested_range is True


def test_adjacent_ratio_discovers_exact_rational_recurrence() -> None:
    values = [sp.factorial(index) for index in range(1, 10)]
    result = discover_exact_sequence(
        values,
        start_index=1,
        profile=DiscoveryProfile(enable_sympy_guess=False, max_ratio_degree=2),
    )

    candidates = [
        item for item in result.candidates if item.kind == SequencePatternKind.RATIONAL_RATIO
    ]
    assert candidates
    candidate = candidates[0]
    n = candidate.index_symbol
    assert candidate.ratio is not None
    assert sp.simplify(candidate.ratio - (n + 1)) == 0
    assert candidate.verification.holds_on_tested_range is True


def test_sympy_guess_wrapper_translates_index_and_rechecks_formula() -> None:
    candidates = sympy_guess_exact(
        [3 * 2 ** index for index in range(8)],
        start_index=0,
    )

    assert candidates
    assert all(candidate.verification.holds_on_tested_range for candidate in candidates)
    assert any(
        sp.simplify(candidate.formula.subs(candidate.index_symbol, 6) - 192) == 0
        for candidate in candidates
    )


def test_formula_verifier_returns_first_exact_counterexample() -> None:
    n = sp.Symbol("n", integer=True)
    result = verify_candidate_formula(
        [0, 1, 4, 10, 16],
        n ** 2,
        start_index=0,
        symbol=n,
    )

    assert result.holds_on_tested_range is False
    assert result.counterexample is not None
    assert result.counterexample.index == 3
    assert result.counterexample.actual == 10
    assert result.counterexample.predicted == 9


def test_extremal_proof_obligations_keep_experiment_distinct_from_proof() -> None:
    obligations = ProofObligationSet.for_extremal_problem(
        objective_name="reachable score",
        target_relation="the score exceeds the target",
    )
    by_id = obligations.by_id()

    assert {item.kind for item in obligations.obligations} == {
        ProofObligationKind.LOWER_BOUND,
        ProofObligationKind.UPPER_BOUND,
        ProofObligationKind.CONSTRUCTION,
        ProofObligationKind.CLOSED_FORM,
        ProofObligationKind.THRESHOLD,
    }
    assert by_id["lower_bound"].dependencies == ("construction",)
    checked = by_id["closed_form"].with_status(
        ProofObligationStatus.VERIFIED_ON_RANGE,
        evidence=("checked parameters 1 through 12",),
    )
    assert checked.resolved is False
    assert obligations.all_proved is False

    with pytest.raises(ValueError, match="counterexample"):
        by_id["upper_bound"].with_status(ProofObligationStatus.REJECTED)
