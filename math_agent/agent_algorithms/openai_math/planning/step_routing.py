"""Deterministic routing for one active mathematical plan step.

The planner describes the task, but it does not control workflow edges. This
module reduces ``task_type`` and ``obligation_type`` to a small execution kind
that the harness can route without another model call.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


PROOF_OBLIGATION_TYPES = {
    "implication",
    "necessity",
    "sufficiency",
    "existence",
    "uniqueness",
    "bound",
    "attainability",
    "base_case",
    "inductive_step",
    "case",
    "lemma",
    "termination",
    "contradiction",
}

CALCULATION_TASK_TYPES = {"compute", "enumerate", "deterministic_batch"}
PROOF_TASK_TYPES = {"prove", "bound", "classify"}
CONSTRUCTION_TASK_TYPES = {"construct"}
FALSIFICATION_TASK_TYPES = {"counterexample"}
EXPLORATION_TASK_TYPES = {"search", "formulate", "refine"}
VERIFICATION_TASK_TYPES = {"verify"}


@dataclass(frozen=True)
class StepRoute:
    """The harness-owned execution classification for one Step."""

    kind: str
    reasoner: str
    task_type: str
    obligation_type: str
    source: str

    def to_dict(self) -> dict[str, str]:
        return {
            "kind": self.kind,
            "reasoner": self.reasoner,
            "task_type": self.task_type,
            "obligation_type": self.obligation_type,
            "source": self.source,
        }


def classify_step(step: Any, *, unknown_reasoner: str = "reason") -> StepRoute:
    """Classify a Step without rejecting incomplete planner metadata.

    Explicit calculation tasks win over proof-looking obligation metadata. A
    proof obligation upgrades an otherwise ambiguous derive/verify/unknown Step
    to proof mode. Unknown metadata follows the caller's existing workflow so
    classification can never become a new blocking gate.
    """

    task_type = _field(step, "task_type").lower() or "unknown"
    obligation_type = _field(step, "obligation_type").lower()

    if task_type in CALCULATION_TASK_TYPES:
        return StepRoute("calculation", "reason", task_type, obligation_type, "task_type")
    if task_type in PROOF_TASK_TYPES:
        return StepRoute("proof", "proof_reason", task_type, obligation_type, "task_type")
    if obligation_type in PROOF_OBLIGATION_TYPES and task_type in {
        "unknown", "derive", "verify"
    }:
        return StepRoute(
            "proof", "proof_reason", task_type, obligation_type, "obligation_type"
        )
    if task_type == "derive":
        return StepRoute("calculation", "reason", task_type, obligation_type, "task_type")
    if task_type in CONSTRUCTION_TASK_TYPES:
        return StepRoute("construction", "reason", task_type, obligation_type, "task_type")
    if task_type in FALSIFICATION_TASK_TYPES:
        return StepRoute("falsification", "reason", task_type, obligation_type, "task_type")
    if task_type in VERIFICATION_TASK_TYPES:
        return StepRoute("verification", "reason", task_type, obligation_type, "task_type")
    if task_type in EXPLORATION_TASK_TYPES:
        return StepRoute("exploration", "reason", task_type, obligation_type, "task_type")

    fallback = "proof_reason" if unknown_reasoner == "proof_reason" else "reason"
    return StepRoute("unknown", fallback, task_type, obligation_type, "workflow_fallback")


def active_step_route(
    solve_state: Mapping[str, Any] | None,
    *,
    unknown_reasoner: str = "reason",
) -> StepRoute:
    """Return the route for the current Step in a serialized SolveState."""

    state = solve_state if isinstance(solve_state, Mapping) else {}
    plan = state.get("plan_state", {})
    plan = plan if isinstance(plan, Mapping) else {}
    step_id = str(state.get("current_step_id") or plan.get("current_step_id") or "").strip()
    steps = plan.get("steps", {})
    steps = steps if isinstance(steps, Mapping) else {}
    step = steps.get(step_id, {}) if step_id else {}
    return classify_step(step, unknown_reasoner=unknown_reasoner)


def _field(step: Any, name: str) -> str:
    if isinstance(step, Mapping):
        value = step.get(name)
    else:
        value = getattr(step, name, "")
    return str(value or "").strip()


__all__ = [
    "CALCULATION_TASK_TYPES",
    "PROOF_OBLIGATION_TYPES",
    "PROOF_TASK_TYPES",
    "StepRoute",
    "active_step_route",
    "classify_step",
]
