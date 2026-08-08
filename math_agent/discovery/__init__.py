from __future__ import annotations

"""Deterministic discovery primitives for local-operation mathematics.

The package separates finite experimental evidence from mathematical proof.
It contains no benchmark answer tables and no problem-specific transition
rules; callers provide exact states, transitions, objectives, and predicates.
"""

from .proof import (
    ProofObligation,
    ProofObligationKind,
    ProofObligationSet,
    ProofObligationStatus,
)
from .search import (
    ExactSearchResult,
    SearchTerminationReason,
    SearchWitness,
    Transition,
    exact_finite_state_search,
)
from .sequences import (
    FormulaCounterexample,
    FormulaVerificationResult,
    SequenceCandidate,
    SequenceDiscoveryResult,
    SequencePatternKind,
    discover_exact_sequence,
    sympy_guess_exact,
    verify_candidate_formula,
)
from .spec import (
    DiscoveryProfile,
    LocalOperationProblemSpec,
    ObjectiveSense,
    TraversalStrategy,
)


__all__ = [
    "DiscoveryProfile",
    "ExactSearchResult",
    "FormulaCounterexample",
    "FormulaVerificationResult",
    "LocalOperationProblemSpec",
    "ObjectiveSense",
    "ProofObligation",
    "ProofObligationKind",
    "ProofObligationSet",
    "ProofObligationStatus",
    "SearchTerminationReason",
    "SearchWitness",
    "SequenceCandidate",
    "SequenceDiscoveryResult",
    "SequencePatternKind",
    "Transition",
    "TraversalStrategy",
    "discover_exact_sequence",
    "exact_finite_state_search",
    "sympy_guess_exact",
    "verify_candidate_formula",
]
