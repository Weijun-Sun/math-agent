"""Deterministic selection of the next executable plan step."""

from __future__ import annotations

from typing import Any

from math_agent.agent_algorithms.openai_math.planning.models import (
    PlanState,
    StepState,
    plan_state_from_dict,
    plan_state_to_dict,
)
from math_agent.agent_algorithms.openai_math.knowledge_state import mark_step_status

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
                "success_criteria": list(selected.success_criteria),
                "dependency_step_ids": list(selected.dependencies),
                "current_step_id": selected.step_id,
            }
        )
    else:
        working_memory.pop("current_goal", None)
        working_memory.pop("success_criteria", None)
        working_memory["current_step_id"] = ""

    updated = merge_solve_state(
        solve_state,
        current_phase="step_selected",
        plan_state=plan_state_to_dict(plan),
        current_step_id=plan.current_step_id,
        working_memory=working_memory,
        planning_decision=decision,
        solution_graph=(
            mark_step_status(
                solve_state.get("solution_graph"),
                step_id=selected.step_id,
                plan_version=plan.version,
                status="active",
            )
            if selected is not None
            else solve_state.get("solution_graph", {})
        ),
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


def _solve_state(state: dict[str, Any]) -> dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


__all__ = ["select_step_node"]
