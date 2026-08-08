from __future__ import annotations

"""Proof-obligation records for extremal and reachability discovery tasks."""

from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Dict, Iterable, Optional, Tuple


class ProofObligationKind(str, Enum):
    """Reusable proof components for local-operation problems."""

    LOWER_BOUND = "lower_bound"
    UPPER_BOUND = "upper_bound"
    CONSTRUCTION = "construction"
    CLOSED_FORM = "closed_form"
    THRESHOLD = "threshold"
    REACHABILITY = "reachability"
    OPTIMALITY = "optimality"


class ProofObligationStatus(str, Enum):
    """Evidence maturity; finite experiments are deliberately not proofs."""

    PENDING = "pending"
    EXPERIMENTAL = "experimental"
    VERIFIED_ON_RANGE = "verified_on_range"
    PROOF_PENDING = "proof_pending"
    PROVED = "proved"
    REJECTED = "rejected"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class ProofObligation:
    """One auditable claim that must be discharged before final submission."""

    obligation_id: str
    kind: ProofObligationKind
    claim: str
    status: ProofObligationStatus = ProofObligationStatus.PENDING
    dependencies: Tuple[str, ...] = field(default_factory=tuple)
    evidence: Tuple[str, ...] = field(default_factory=tuple)
    requires_witness: bool = False
    counterexample: Optional[str] = None

    @property
    def resolved(self) -> bool:
        """Whether the obligation has a terminal mathematical disposition."""

        return self.status in {
            ProofObligationStatus.PROVED,
            ProofObligationStatus.REJECTED,
        }

    def with_status(
        self,
        status: ProofObligationStatus,
        *,
        evidence: Iterable[str] = (),
        counterexample: Optional[str] = None,
    ) -> "ProofObligation":
        """Return an updated immutable obligation without conflating evidence levels."""

        if isinstance(status, str):
            status = ProofObligationStatus(status)
        if status == ProofObligationStatus.PROVED and counterexample:
            raise ValueError("a proved obligation cannot retain a counterexample")
        if status == ProofObligationStatus.REJECTED and not counterexample:
            raise ValueError("a rejected obligation requires a counterexample")
        return replace(
            self,
            status=status,
            evidence=self.evidence + tuple(evidence),
            counterexample=counterexample,
        )


@dataclass(frozen=True)
class ProofObligationSet:
    """Dependency-aware collection of proof obligations."""

    obligations: Tuple[ProofObligation, ...]

    def __post_init__(self) -> None:
        identifiers = [item.obligation_id for item in self.obligations]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("proof obligation ids must be unique")
        known = set(identifiers)
        unknown = {
            dependency
            for item in self.obligations
            for dependency in item.dependencies
            if dependency not in known
        }
        if unknown:
            raise ValueError("unknown proof obligation dependencies: {}".format(sorted(unknown)))

    def by_id(self) -> Dict[str, ProofObligation]:
        """Return a fresh identifier-to-obligation mapping."""

        return {item.obligation_id: item for item in self.obligations}

    @property
    def all_proved(self) -> bool:
        """True only when every obligation has a proof, not finite evidence."""

        return bool(self.obligations) and all(
            item.status == ProofObligationStatus.PROVED for item in self.obligations
        )

    @classmethod
    def for_extremal_problem(
        cls,
        *,
        objective_name: str = "the objective",
        target_relation: str = "the requested threshold relation",
    ) -> "ProofObligationSet":
        """Create the standard lower/upper/construction/closed-form checklist."""

        return cls(
            (
                ProofObligation(
                    "construction",
                    ProofObligationKind.CONSTRUCTION,
                    "Give a legal finite construction attaining or approaching {}.".format(
                        objective_name
                    ),
                    requires_witness=True,
                ),
                ProofObligation(
                    "lower_bound",
                    ProofObligationKind.LOWER_BOUND,
                    "Derive a constructive lower bound for {}.".format(objective_name),
                    dependencies=("construction",),
                    requires_witness=True,
                ),
                ProofObligation(
                    "upper_bound",
                    ProofObligationKind.UPPER_BOUND,
                    "Prove that every legal operation sequence respects the upper bound for {}.".format(
                        objective_name
                    ),
                ),
                ProofObligation(
                    "closed_form",
                    ProofObligationKind.CLOSED_FORM,
                    "Prove the proposed recurrence or closed form for {}.".format(objective_name),
                    dependencies=("lower_bound", "upper_bound"),
                ),
                ProofObligation(
                    "threshold",
                    ProofObligationKind.THRESHOLD,
                    "Verify exactly where {} first holds.".format(target_relation),
                    dependencies=("closed_form",),
                ),
            )
        )


__all__ = [
    "ProofObligation",
    "ProofObligationKind",
    "ProofObligationSet",
    "ProofObligationStatus",
]
