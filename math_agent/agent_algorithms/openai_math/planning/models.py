"""Serializable state models for staged mathematical problem solving."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable


STEP_EXECUTION_STATUSES = {
    "pending", "ready", "active", "verifying", "completed", "blocked",
    "failed", "abandoned",
}
ARTIFACT_STATUSES = {
    "candidate", "verified", "rejected", "incomplete", "uncertain",
    "superseded", "archived", "revoked",
}
REVIEW_STATUSES = {"passed", "rejected", "incomplete", "uncertain"}
CLAIM_STATUSES = {"candidate", "verified", "rejected", "incomplete", "uncertain", "pending_review"}
TRUST_STATUSES = {
    "verified",
    "established_in_step",
    "hypothesis",
    "failed_attempt",
    "pending_review",
    "evidence",
    "rejected",
}
PROOF_OBLIGATION_TYPES = {
    "",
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
    "construction",
}
STEP_TASK_TYPES = {
    "compute",
    "derive",
    "prove",
    "construct",
    "verify",
    "search",
    "classify",
    "bound",
    "enumerate",
    "counterexample",
    "formulate",
    "refine",
    "unknown",
    "deterministic_batch",
}


@dataclass
class StrategyState:
    """The current mathematical strategy and its controlled alternatives."""

    name: str = ""
    status: str = "active"
    confidence: float = 0.0
    fallback_hints: list[str] = field(default_factory=list)
    failure_conditions: list[str] = field(default_factory=list)


@dataclass
class StepState:
    """One executable step in a plan dependency graph.

    ``blocked`` is a step-level terminal state after repeated unsuccessful
    review attempts. The four review statuses belong to an artifact review,
    not to the step execution state.
    """

    step_id: str = ""
    plan_id: str = ""
    goal: str = ""
    root_obligation_id: str = ""
    required: bool = True
    task_type: str = "unknown"
    input: str = ""
    expected_output: str = ""
    output_schema: str = ""
    dependencies: list[str] = field(default_factory=list)
    success_criteria: list[str] = field(default_factory=list)
    expected_evidence: list[str] = field(default_factory=list)
    closure_targets: list[str] = field(default_factory=list)
    method_hints: list[str] = field(default_factory=list)
    method_hypotheses: list[Dict[str, Any]] = field(default_factory=list)
    # Proof-specific contract. These fields describe the obligation, not a
    # proposed proof method or result. They remain empty for computation steps.
    goal_claim: str = ""
    obligation_type: str = ""
    local_assumptions: list[str] = field(default_factory=list)
    available_fact_ids: list[str] = field(default_factory=list)
    allowed_fact_ids: list[str] = field(default_factory=list)
    branch_id: str = ""
    risk_tags: list[str] = field(default_factory=list)
    verifier_profile: str = "llm_judge"
    status: str = "pending"
    attempts: int = 0
    artifact_ids: list[str] = field(default_factory=list)
    attempt_ids: list[str] = field(default_factory=list)
    current_attempt_id: str = ""
    # Only these pointers define the artifact that participates in current
    # and final verification. ``artifact_ids`` remains an audit history.
    current_artifact_id: str = ""
    current_verified_artifact_id: str = ""
    failure_reason: str = ""


@dataclass
class Attempt:
    """One solver exploration of one step; it is not a verified fact."""

    attempt_id: str = ""
    plan_id: str = ""
    step_id: str = ""
    method: str = ""
    model: str = ""
    status: str = "active"
    candidate_artifact_ids: list[str] = field(default_factory=list)
    verification_status: str = "pending"
    failure_reason: str = ""


@dataclass
class Artifact:
    """A candidate or verified mathematical fact produced by one step."""

    artifact_id: str = ""
    artifact_uid: str = ""
    attempt_id: str = ""
    plan_id: str = ""
    artifact_type: str = "fact"
    content: str = ""
    source_step: str = ""
    status: str = "candidate"
    evidence_ids: list[str] = field(default_factory=list)
    depends_on_steps: list[str] = field(default_factory=list)
    plan_version: int = 0
    # Atomic claims allow one submission to preserve verified progress while
    # leaving incomplete or rejected claims outside the global fact layer.
    claims: list[Dict[str, Any]] = field(default_factory=list)
    proof_artifact: Dict[str, Any] = field(default_factory=dict)
    verification: Dict[str, Any] = field(default_factory=dict)
    lifecycle_status: str = "current"
    superseded_by: str = ""


@dataclass
class PlanState:
    """The mutable staged-solving plan stored inside solve_state."""

    version: int = 0
    plan_id: str = ""
    parent_plan_id: str = ""
    created_from: str = "initial"
    creation_reason: str = ""
    status: str = "active"
    global_goal: str = ""
    strategy: StrategyState = field(default_factory=StrategyState)
    steps: Dict[str, StepState] = field(default_factory=dict)
    attempts: Dict[str, Attempt] = field(default_factory=dict)
    artifacts: Dict[str, Artifact] = field(default_factory=dict)
    current_step_id: str = ""
    failure_events: list[Dict[str, Any]] = field(default_factory=list)
    replan_count: int = 0


def empty_plan_state(global_goal: str = "") -> dict[str, Any]:
    """Return a JSON-serializable empty plan container."""

    return {
        "version": 0,
        "plan_id": "",
        "parent_plan_id": "",
        "created_from": "initial",
        "creation_reason": "",
        "status": "pending",
        "global_goal": str(global_goal or ""),
        "strategy": asdict(StrategyState()),
        "steps": {},
        "attempts": {},
        "artifacts": {},
        "current_step_id": "",
        "failure_events": [],
        "replan_count": 0,
    }


def plan_state_to_dict(plan: PlanState | dict[str, Any] | None) -> dict[str, Any]:
    """Normalize a plan object into the dict form used by graph state."""

    if plan is None:
        return empty_plan_state()
    if isinstance(plan, dict):
        return dict(plan)
    return asdict(plan)


def plan_state_from_dict(value: Any) -> PlanState:
    """Best-effort conversion from graph-state data to a typed plan object."""

    if isinstance(value, PlanState):
        return value
    if not isinstance(value, dict):
        return PlanState()

    raw_strategy = value.get("strategy", {})
    strategy = (
        raw_strategy
        if isinstance(raw_strategy, StrategyState)
        else StrategyState(**_known_fields(raw_strategy, StrategyState))
        if isinstance(raw_strategy, dict)
        else StrategyState()
    )

    raw_steps = value.get("steps", {})
    steps: dict[str, StepState] = {}
    if isinstance(raw_steps, dict):
        for step_id, raw_step in raw_steps.items():
            if isinstance(raw_step, StepState):
                step = raw_step
            elif isinstance(raw_step, dict):
                fields = _known_fields(raw_step, StepState)
                fields["step_id"] = str(raw_step.get("step_id") or step_id)
                step = StepState(**fields)
            else:
                continue
            steps[str(step.step_id or step_id)] = step

    raw_attempts = value.get("attempts", {})
    attempts: dict[str, Attempt] = {}
    if isinstance(raw_attempts, dict):
        for attempt_id, raw_attempt in raw_attempts.items():
            if isinstance(raw_attempt, Attempt):
                attempt = raw_attempt
            elif isinstance(raw_attempt, dict):
                fields = _known_fields(raw_attempt, Attempt)
                fields["attempt_id"] = str(raw_attempt.get("attempt_id") or attempt_id)
                attempt = Attempt(**fields)
            else:
                continue
            attempts[str(attempt.attempt_id or attempt_id)] = attempt

    raw_artifacts = value.get("artifacts", {})
    artifacts: dict[str, Artifact] = {}
    if isinstance(raw_artifacts, dict):
        for artifact_id, raw_artifact in raw_artifacts.items():
            if isinstance(raw_artifact, Artifact):
                artifact = raw_artifact
            elif isinstance(raw_artifact, dict):
                fields = _known_fields(raw_artifact, Artifact)
                fields["artifact_id"] = str(raw_artifact.get("artifact_id") or artifact_id)
                artifact = Artifact(**fields)
            else:
                continue
            artifacts[str(artifact.artifact_id or artifact_id)] = artifact

    return PlanState(
        version=_safe_int(value.get("version"), 0),
        plan_id=str(value.get("plan_id") or ""),
        parent_plan_id=str(value.get("parent_plan_id") or ""),
        created_from=str(value.get("created_from") or "initial"),
        creation_reason=str(value.get("creation_reason") or ""),
        status=str(value.get("status") or "active"),
        global_goal=str(value.get("global_goal") or ""),
        strategy=strategy,
        steps=steps,
        attempts=attempts,
        artifacts=artifacts,
        current_step_id=str(value.get("current_step_id") or ""),
        failure_events=[
            item for item in value.get("failure_events", [])
            if isinstance(item, dict)
        ],
        replan_count=_safe_int(value.get("replan_count"), 0),
    )


def _known_fields(value: Any, model: type[Any]) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    fields = set(model.__dataclass_fields__)
    return {key: item for key, item in value.items() if key in fields}


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


__all__ = [
    "ARTIFACT_STATUSES",
    "CLAIM_STATUSES",
    "Attempt",
    "Artifact",
    "PlanState",
    "PROOF_OBLIGATION_TYPES",
    "STEP_TASK_TYPES",
    "REVIEW_STATUSES",
    "STEP_EXECUTION_STATUSES",
    "StepState",
    "StrategyState",
    "TRUST_STATUSES",
    "empty_plan_state",
    "plan_state_from_dict",
    "plan_state_to_dict",
]
