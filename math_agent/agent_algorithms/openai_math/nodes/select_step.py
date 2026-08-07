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
from math_agent.agent_algorithms.openai_math.planning.step_routing import classify_step
from math_agent.agent_algorithms.openai_math.solve_graph import SolveGraphManager

from ..state import NodeResult, merge_solve_state, plan_bank_updates


def select_step_node(agent: Any, state: dict[str, Any]) -> NodeResult:
    """Select one ready step without asking the model to choose the graph edge."""

    del agent
    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    selected = _select_ready_step(plan)
    step_route = None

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
        step_route = classify_step(selected)
        decision = "execute_step"
        content = {
            "step_id": selected.step_id,
            "goal": selected.goal,
            "status": selected.status,
            "attempts": selected.attempts,
            "step_route": step_route.to_dict(),
        }
    elif plan.steps and all(step.status == "completed" for step in plan.steps.values()):
        plan.current_step_id = ""
        if _has_open_required_obligations(solve_state):
            decision = "replan"
            content = {
                "step_id": "",
                "goal": "",
                "status": "plan_completed_root_open",
                "attempts": 0,
            }
        else:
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

    graph_manager = SolveGraphManager(solve_state.get("solution_graph", {}))
    solution_graph = graph_manager.reconcile_plan_step_statuses(
        plan_version=plan.version,
        statuses={step_id: step.status for step_id, step in plan.steps.items()},
    )
    graph_manager = SolveGraphManager(solution_graph)
    if selected is not None:
        solution_graph = graph_manager.activate_step(
            plan_version=plan.version,
            step_id=selected.step_id,
        )
        graph_manager = SolveGraphManager(solution_graph)
        solution_graph = graph_manager.add_attempt(
            attempt_id=selected.current_attempt_id,
            step_id=selected.step_id,
            plan_version=plan.version,
            plan_id=selected.plan_id,
            method=plan.attempts[selected.current_attempt_id].method,
            status="active",
        )
    graph_signature = SolveGraphManager(solution_graph).signature(
        failed_method_fingerprints=[
            str(item.get("claim_fingerprint") or item.get("method_family") or "")
            for item in list(solve_state.get("failed_strategy_ledger", []) or [])
            if isinstance(item, dict)
        ]
    )

    plan_dict = plan_state_to_dict(plan)
    updated = merge_solve_state(
        solve_state,
        current_phase="step_selected",
        plan_state=plan_dict,
        current_step_id=plan.current_step_id,
        working_memory=working_memory,
        planning_decision=decision,
        replan_requested=(decision == "replan"),
        solution_graph=solution_graph,
        graph_version=int(solution_graph.get("version", 0) or 0),
        graph_signature=graph_signature,
        active_step_route=step_route.to_dict() if step_route is not None else {},
        **plan_bank_updates(solve_state, plan_dict),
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


def _has_open_required_obligations(solve_state: dict[str, Any]) -> bool:
    if bool(solve_state.get("root_obligation_closed")):
        return False
    root_obligations = list(solve_state.get("root_obligations", []) or [])
    if root_obligations:
        return any(
            isinstance(item, dict)
            and bool(item.get("required", True))
            and str(item.get("status") or "open").lower() != "closed"
            for item in root_obligations
        )
    return any(
        isinstance(item, dict)
        and str(item.get("status") or "open").lower() != "closed"
        for item in list(solve_state.get("unresolved_obligations", []) or [])
    )


def _solve_state(state: dict[str, Any]) -> dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


__all__ = ["select_step_node"]
