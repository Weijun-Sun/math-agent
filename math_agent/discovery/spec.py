from __future__ import annotations

"""Structured descriptions and execution profiles for mathematical discovery.

The classes in this module describe a *family* of local-operation problems.
They deliberately contain no solver-specific or benchmark-specific rules.  A
natural-language compiler may populate :class:`LocalOperationProblemSpec`,
while deterministic discovery engines consume :class:`DiscoveryProfile`.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional, Tuple


class TraversalStrategy(str, Enum):
    """Supported traversal orders for finite-state exploration."""

    BREADTH_FIRST = "breadth_first"
    DEPTH_FIRST = "depth_first"


class ObjectiveSense(str, Enum):
    """Whether an objective value should be maximized or minimized."""

    MAXIMIZE = "maximize"
    MINIMIZE = "minimize"


@dataclass
class LocalOperationProblemSpec:
    """A solver-neutral description of a local-operation mathematics problem.

    ``initial_state`` may be a serializable state template or a symbolic
    description produced by a problem compiler.  Executable Python callables
    are intentionally supplied to the search API separately, so this object
    remains suitable for logging, review, and dataset storage.

    Attributes:
        name: Human-readable problem identifier, not an answer lookup key.
        initial_state: Exact initial state or a symbolic state template.
        transition_guard: Mathematical condition under which an operation is
            legal.
        transition_update: Mathematical description of the state update.
        objective: Quantity, reachability predicate, or extremal target.
        parameters: Named parameters such as a size or target threshold.
        object_types: Kinds of objects present in the state.
        target_relation: Optional final comparison or reachability condition.
        answer_type: For example ``minimum_parameter`` or ``maximum_value``.
        arithmetic_domain: Domain in which computation must take place.
        symmetries: Declared symmetries available for state canonicalization.
        assumptions: Additional mathematical assumptions.
        metadata: Non-semantic provenance or routing information.
    """

    name: str
    initial_state: Any
    transition_guard: str
    transition_update: str
    objective: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    object_types: Tuple[str, ...] = field(default_factory=tuple)
    target_relation: str = ""
    answer_type: str = "extremal_value"
    arithmetic_domain: str = "exact_rational"
    symmetries: Tuple[str, ...] = field(default_factory=tuple)
    assumptions: Tuple[str, ...] = field(default_factory=tuple)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        required_text = {
            "name": self.name,
            "transition_guard": self.transition_guard,
            "transition_update": self.transition_update,
            "objective": self.objective,
            "arithmetic_domain": self.arithmetic_domain,
        }
        missing = [key for key, value in required_text.items() if not str(value).strip()]
        if missing:
            raise ValueError("empty required problem fields: " + ", ".join(missing))


@dataclass(frozen=True)
class DiscoveryProfile:
    """Resource and inference limits shared by deterministic discovery tools.

    Every limit is explicit so a caller can distinguish a complete proof-by-
    exhaustion from a truncated experiment.  Defaults are conservative enough
    for unit tests and interactive exploration, not a claim that every state
    space of this size is inexpensive.
    """

    max_states: int = 10_000
    max_transitions: int = 100_000
    max_depth: Optional[int] = None
    traversal: TraversalStrategy = TraversalStrategy.BREADTH_FIRST
    objective_sense: ObjectiveSense = ObjectiveSense.MAXIMIZE
    stop_on_goal: bool = False
    require_exact: bool = True
    max_difference_order: int = 5
    max_ratio_degree: int = 4
    min_validation_terms: int = 2
    enable_sympy_guess: bool = True
    sympy_guess_iterations: int = 2
    max_sympy_candidates: int = 8

    def __post_init__(self) -> None:
        if isinstance(self.traversal, str):
            object.__setattr__(self, "traversal", TraversalStrategy(self.traversal))
        if isinstance(self.objective_sense, str):
            object.__setattr__(self, "objective_sense", ObjectiveSense(self.objective_sense))
        if self.max_states < 1:
            raise ValueError("max_states must be at least 1")
        if self.max_transitions < 1:
            raise ValueError("max_transitions must be at least 1")
        if self.max_depth is not None and self.max_depth < 0:
            raise ValueError("max_depth must be non-negative or None")
        if self.max_difference_order < 0:
            raise ValueError("max_difference_order must be non-negative")
        if self.max_ratio_degree < 0:
            raise ValueError("max_ratio_degree must be non-negative")
        if self.min_validation_terms < 1:
            raise ValueError("min_validation_terms must be at least 1")
        if self.sympy_guess_iterations < 1:
            raise ValueError("sympy_guess_iterations must be at least 1")
        if self.max_sympy_candidates < 0:
            raise ValueError("max_sympy_candidates must be non-negative")


__all__ = [
    "DiscoveryProfile",
    "LocalOperationProblemSpec",
    "ObjectiveSense",
    "TraversalStrategy",
]
