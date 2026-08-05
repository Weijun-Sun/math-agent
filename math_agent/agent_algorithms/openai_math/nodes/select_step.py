"""Deterministic selection of the next executable plan step."""

from __future__ import annotations

from typing import Any

from math_agent.agent_algorithms.openai_math.planning.models import (
    Attempt,
    PlanState,
    StepState,
    plan_state_from_dict,
    plan_state_to_dict,
)
from math_agent.agent_algorithms.openai_math.knowledge_state import (
    mark_step_status,
    record_attempt,
)

from ..state import NodeResult, merge_solve_state


def select_step_node(agent: Any, state: dict[str, Any]) -> NodeResult:
    """Select one ready step without asking the model to choose the graph edge."""

    del agent
    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    selected = _select_ready_step(plan)

    if selected is not None:
        selected.status = "active"
        selected.attempts += 1
        plan_id = selected.plan_id or plan.plan_id or f"plan_v{plan.version}"
        selected.plan_id = plan_id
        attempt_id = _new_attempt_id(plan, selected)
        selected.current_attempt_id = attempt_id
        selected.attempt_ids = list(dict.fromkeys([*selected.attempt_ids, attempt_id]))
        plan.attempts[attempt_id] = Attempt(
            attempt_id=attempt_id,
            plan_id=plan_id,
            step_id=selected.step_id,
            method=selected.method_hints[0] if selected.method_hints else "",
            status="active",
        )
        plan.current_step_id = selected.step_id
        decision = "execute_step"
        content = {
            "step_id": selected.step_id,
            "goal": selected.goal,
            "status": selected.status,
            "attempts": selected.attempts,
        }
    elif plan.steps and all(step.status == "completed" for step in plan.steps.values()):
        plan.current_step_id = ""
        decision = "verify_complete"
        content = {
            "step_id": "",
            "goal": "",
            "status": "all_steps_completed",
            "attempts": 0,
        }
    else:
        plan.current_step_id = ""
        decision = "replan"
        content = {
            "step_id": "",
            "goal": "",
            "status": "no_ready_step",
            "attempts": 0,
        }

    working_memory = dict(solve_state.get("working_memory", {}) or {})
    if selected is not None:
        working_memory.update(
            {
                "current_goal": selected.goal,
                "expected_output": selected.expected_output,
                "success_criteria": list(selected.success_criteria),
                "method_hints": list(selected.method_hints),
                "dependency_step_ids": list(selected.dependencies),
                "current_step_id": selected.step_id,
            }
        )
    else:
        working_memory.pop("current_goal", None)
        working_memory.pop("expected_output", None)
        working_memory.pop("success_criteria", None)
        working_memory.pop("method_hints", None)
        working_memory["current_step_id"] = ""

    solution_graph = solve_state.get("solution_graph", {})
    if selected is not None:
        solution_graph = record_attempt(
            solution_graph,
            attempt_id=selected.current_attempt_id,
            step_id=selected.step_id,
            plan_version=plan.version,
            plan_id=selected.plan_id,
            method=plan.attempts[selected.current_attempt_id].method,
            status="active",
        )
        solution_graph = mark_step_status(
            solution_graph,
            step_id=selected.step_id,
            plan_version=plan.version,
            status="active",
        )

    updated = merge_solve_state(
        solve_state,
        current_phase="step_selected",
        plan_state=plan_state_to_dict(plan),
        current_step_id=plan.current_step_id,
        working_memory=working_memory,
        planning_decision=decision,
        solution_graph=solution_graph,
    )
    return {
        "solve_state": updated,
        "trace": [
            {
                "step": "select_step",
                "event_type": "plan_step_selected",
                "content": {**content, "decision": decision},
            }
        ],
    }


def _select_ready_step(plan: PlanState) -> StepState | None:
    for step in plan.steps.values():
        if step.status not in {"pending", "ready"}:
            continue
        if all(
            dependency in plan.steps
            and plan.steps[dependency].status == "completed"
            for dependency in step.dependencies
        ):
            step.status = "ready"
            return step
    return None


def _new_attempt_id(plan: PlanState, step: StepState) -> str:
    plan_id = plan.plan_id or f"plan_v{plan.version}"
    base = f"{plan_id}:{step.step_id}:attempt_{step.attempts}"
    if base not in plan.attempts:
        return base
    suffix = 2
    while f"{base}_{suffix}" in plan.attempts:
        suffix += 1
    return f"{base}_{suffix}"


def _solve_state(state: dict[str, Any]) -> dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


__all__ = ["select_step_node"]
