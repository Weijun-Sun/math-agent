"""Planning node for staged mathematical problem solving."""

from __future__ import annotations

from typing import Any

from math_agent.agent_algorithms.openai_math.planning.models import (
    PlanState,
    StepState,
    StrategyState,
    plan_state_from_dict,
    plan_state_to_dict,
)
from math_agent.agent_algorithms.openai_math.planning.step_planner import parse_step_plan
from math_agent.agent_algorithms.openai_math.knowledge_state import record_plan

from ..discovery_mode import (
    DISCOVERY_MODE,
    build_discovery_plan_payload,
    discovery_planner_addendum,
    initialize_discovery_tracking,
)
from ..reasoning import progress_context
from ..state import NodeResult, merge_solve_state


# Planning is not capped by a fixed number of steps.  The graph-level safety
# ceiling remains the responsibility of the workflow/runtime budget.
MAX_PLAN_STEPS: int | None = None


def plan_node(agent: Any, state: dict[str, Any]) -> NodeResult:
    """Generate, validate, and commit one staged-solving plan."""

    solve_state = _solve_state(state)
    previous_plan = plan_state_from_dict(solve_state.get("plan_state"))
    if not should_plan(state):
        return {
            "solve_state": merge_solve_state(
                solve_state,
                current_phase="planning_skipped",
                planning_enabled=False,
            ),
            "trace": [
                {
                    "step": "plan",
                    "event_type": "planning_skipped",
                    "content": {"reason": "complexity gate did not require planning"},
                }
            ],
        }

    raw_response = ""
    parse_error = ""
    fallback_used = False
    deterministic_discovery = bool(
        solve_state.get("problem_mode") == DISCOVERY_MODE
        and getattr(agent.config, "enable_deterministic_discovery_plan", True)
    )
    if deterministic_discovery:
        payload = build_discovery_plan_payload(state)
    else:
        try:
            prompt = progress_context.build_planner_context(state)
            planner_llm = getattr(agent, "openai_planner_llm", None)
            if planner_llm is None:
                raise AttributeError("planner LLM is not configured")
            response = planner_llm(
                _planner_prompt(prompt, solve_state=solve_state),
                temperature=float(agent.config.planner_temperature),
                max_tokens=int(agent.config.planner_max_tokens),
                thinking_mode=bool(getattr(agent.config, "planner_thinking_mode", False)),
            )
            raw_response = str(response.content or "")
            payload = _parse_plan_payload(raw_response)
        except Exception as exc:  # Planning failure must degrade to a valid one-step plan.
            parse_error = f"{type(exc).__name__}: {exc}"
            payload = _fallback_plan_payload(state)
            fallback_used = True

    try:
        plan = build_plan_state(
            payload,
            state=state,
            fallback_used=fallback_used,
        )
    except ValueError as exc:
        parse_error = parse_error or str(exc)
        payload = _fallback_plan_payload(state)
        plan = build_plan_state(payload, state=state, fallback_used=True)
        fallback_used = True

    solution_graph = record_plan(
        solve_state.get("solution_graph"),
        plan_version=plan.version,
        strategy=plan.strategy.name,
        steps=plan.steps.values(),
        previous_plan_version=previous_plan.version if previous_plan.steps else 0,
        inherited_fact_ids=(solve_state.get("fact_ledger", {}) or {}).keys(),
        status="fallback" if fallback_used else "active",
        problem=str(state.get("problem") or solve_state.get("problem") or ""),
    )
    solve_state = merge_solve_state(
        solve_state,
        current_phase="planning",
        planning_enabled=True,
        replan_requested=False,
        verification_pending_step_id="",
        verification_pending_artifact_ids=[],
        step_verification_status="pending",
        final_verification_status="pending",
        final_submission_ready=False,
        final_verification_failures=0,
        step_verification_failures={},
        step_verifier_protocol_failures={},
        step_reasoning_rounds={},
        plan_state=plan_state_to_dict(plan),
        plan_version=plan.version,
        plan_status="fallback" if fallback_used else "success",
        solution_graph=solution_graph,
        current_step_id="",
        action_failure_streak=0,
        planning_diagnostics={
            "parse_ok": not bool(parse_error),
            "fallback_used": fallback_used,
            "parse_error": parse_error,
            "raw_response": raw_response,
            "step_count": len(plan.steps),
            "strategy": plan.strategy.name,
            "source": "deterministic_discovery" if deterministic_discovery else "model",
        },
    )
    if solve_state.get("problem_mode") == DISCOVERY_MODE:
        solve_state = initialize_discovery_tracking(solve_state)
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "plan",
                "event_type": "plan_created",
                "content": {
                    "plan_version": plan.version,
                    "strategy": plan.strategy.name,
                    "step_count": len(plan.steps),
                    "fallback_used": fallback_used,
                    "parse_error": parse_error,
                    "planner_response_length": len(raw_response),
                    "planner_response_preview": raw_response[:4000],
                    "problem_mode": solve_state.get("problem_mode", "direct"),
                    "plan_source": "deterministic_discovery" if deterministic_discovery else "model",
                },
            }
        ],
    }


def should_plan(state: dict[str, Any]) -> bool:
    """Use deterministic signals to avoid a planner call for simple problems."""

    solve_state = _solve_state(state)
    parsed = solve_state.get("parsed", {}) or {}
    route = solve_state.get("route", {}) or {}
    if not isinstance(parsed, dict):
        parsed = {}
    if not isinstance(route, dict):
        route = {}

    answer_type = str(parsed.get("answer_type") or "").strip().lower()
    return any(
        (
            bool(solve_state.get("planning_enabled")),
            str(solve_state.get("problem_mode") or "") == DISCOVERY_MODE,
            bool(solve_state.get("planning_requested")),
            bool(solve_state.get("replan_requested")),
            bool(plan_state_from_dict(solve_state.get("plan_state")).steps),
            answer_type in {"proof", "construction", "counterexample"},
            len(list(route.get("methods", []) or [])) >= 3,
            bool(route.get("skill_review_required")),
            len(str(state.get("problem") or "")) >= 1200,
            bool(solve_state.get("planning_requested")),
        )
    )


def build_plan_state(
    payload: dict[str, Any],
    *,
    state: dict[str, Any],
    fallback_used: bool = False,
) -> PlanState:
    """Validate a model payload and convert it into a typed PlanState."""

    if not isinstance(payload, dict):
        raise ValueError("planner payload must be an object")

    raw_steps = payload.get("steps")
    if not isinstance(raw_steps, list) or not raw_steps:
        raise ValueError("planner must return at least one step")
    steps: dict[str, StepState] = {}
    for index, raw_step in enumerate(raw_steps, start=1):
        if not isinstance(raw_step, dict):
            raise ValueError(f"step {index} must be an object")
        step_id = str(raw_step.get("id") or "").strip()
        goal = str(raw_step.get("goal") or "").strip()
        input_text = str(raw_step.get("input") or "").strip()
        dependencies = _string_list(raw_step.get("dependencies"))
        success_criteria = _string_list(raw_step.get("success_criteria"))
        if not step_id:
            raise ValueError(f"step {index} is missing id")
        expected_step_id = f"step_{index}"
        if step_id != expected_step_id:
            raise ValueError(
                f"step {index} must use canonical id {expected_step_id}, got {step_id}"
            )
        if step_id in steps:
            raise ValueError(f"duplicate step id: {step_id}")
        if not goal:
            raise ValueError(f"step {step_id} is missing goal")
        if not input_text:
            raise ValueError(f"step {step_id} is missing input")
        if not success_criteria:
            raise ValueError(f"step {step_id} is missing success_criteria")
        steps[step_id] = StepState(
            step_id=step_id,
            goal=goal,
            input=input_text,
            dependencies=dependencies,
            success_criteria=success_criteria,
        )

    _validate_dependencies(steps)
    existing = plan_state_from_dict(_solve_state(state).get("plan_state"))
    has_existing_plan = bool(existing.steps)
    version = max(0, int(existing.version)) + 1
    preserved_artifacts = {
        artifact_id: artifact
        for artifact_id, artifact in existing.artifacts.items()
        if artifact.status == "verified"
    }
    strategy_payload = payload.get("strategy", {})
    if not isinstance(strategy_payload, dict):
        strategy_payload = {}
    strategy_name = str(strategy_payload.get("name") or "").strip()
    if not strategy_name:
        strategy_name = "fallback_direct_reasoning" if fallback_used else "unspecified"
    strategy_status = "fallback" if fallback_used else "active"
    if has_existing_plan and existing.failure_events and strategy_name == existing.strategy.name:
        strategy_status = "replanned"

    return PlanState(
        version=version,
        global_goal=str(
            payload.get("global_goal")
            or _solve_state(state).get("problem")
            or state.get("problem")
            or ""
        ).strip(),
        strategy=StrategyState(
            name=strategy_name,
            status=strategy_status,
            confidence=_safe_float(strategy_payload.get("confidence"), 0.0),
            fallback_hints=_string_list(strategy_payload.get("fallback_hints"))[:8],
            failure_conditions=_string_list(strategy_payload.get("failure_conditions"))[:8],
        ),
        steps=steps,
        artifacts=preserved_artifacts,
        failure_events=list(existing.failure_events),
        replan_count=existing.replan_count + (1 if has_existing_plan else 0),
    )


def _parse_plan_payload(raw: str) -> dict[str, Any]:
    # The planner is intentionally a text protocol. Do not ask the model for
    # JSON or silently accept a JSON-shaped answer as a second contract.
    parsed = parse_step_plan(raw)
    if not parsed.parse_ok or not parsed.steps:
        raise ValueError(f"planner returned an invalid plan protocol: {parsed.parse_error}")
    return {
        "global_goal": "",
        "strategy": {"name": "strict_step_plan", "confidence": 0.0},
        "steps": [
            {
                "id": step.step_id,
                "goal": step.goal,
                "input": step.input,
                "dependencies": list(step.dependencies),
                "success_criteria": [step.expected_output],
            }
            for step in parsed.steps
        ],
    }


def _fallback_plan_payload(state: dict[str, Any]) -> dict[str, Any]:
    solve_state = _solve_state(state)
    parsed = solve_state.get("parsed", {}) or {}
    target = parsed.get("target") if isinstance(parsed, dict) else ""
    goal = str(target or state.get("problem") or "solve the original problem").strip()
    return {
        "global_goal": goal,
        "strategy": {
            "name": "fallback_direct_reasoning",
            "confidence": 0.0,
            "fallback_hints": [],
            "failure_conditions": ["the direct local goal cannot be completed"],
        },
        "steps": [
            {
                "id": "step_1",
                "goal": goal,
                "input": str(state.get("problem") or solve_state.get("problem") or goal).strip(),
                "dependencies": [],
                "success_criteria": ["produce a complete, non-empty mathematical conclusion"],
            }
        ],
    }


def _planner_prompt(
    context: dict[str, Any],
    *,
    solve_state: dict[str, Any] | None = None,
) -> str:
    addendum = discovery_planner_addendum(solve_state or {})
    return (
        "Create a staged plan for the problem using the Step N line protocol "
        "defined in the system instruction. "
        "Use only the supplied problem and verified artifacts. "
        "Do not output JSON, solve any step, or add explanations. "
        "Write one complete Step N line containing GOAL, INPUT, "
        "EXPECTED_OUTPUT, and DEPENDENCIES.\n"
        f"{addendum}\n"
        f"{context}"
    )


def _validate_dependencies(steps: dict[str, StepState]) -> None:
    for step in steps.values():
        unknown = [dep for dep in step.dependencies if dep not in steps]
        if unknown:
            raise ValueError(
                f"step {step.step_id} references unknown dependencies: {unknown}"
            )

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(step_id: str) -> None:
        if step_id in visiting:
            raise ValueError("planner dependencies contain a cycle")
        if step_id in visited:
            return
        visiting.add(step_id)
        for dependency in steps[step_id].dependencies:
            visit(dependency)
        visiting.remove(step_id)
        visited.add(step_id)

    for step_id in steps:
        visit(step_id)


def _solve_state(state: dict[str, Any]) -> dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _string_list(value: Any) -> list[str]:
    # Models sometimes emit one dependency/criterion as a scalar even though
    # the schema describes an array. Treat a scalar as a one-item list so a
    # valid multi-step plan is not discarded wholesale.
    if isinstance(value, str):
        item = value.strip()
        return [item] if item else []
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(str(item).strip() for item in value if str(item).strip()))


def _safe_float(value: Any, default: float) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return default


__all__ = [
    "MAX_PLAN_STEPS",
    "build_plan_state",
    "plan_node",
    "should_plan",
]
