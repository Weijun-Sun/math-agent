"""Planning node for staged mathematical problem solving."""

from __future__ import annotations

import json
import re
from typing import Any

from llm_client import classify_error

from math_agent.agent_algorithms.openai_math.planning.models import (
    PlanState,
    StepState,
    StrategyState,
    plan_state_from_dict,
    plan_state_to_dict,
)
from math_agent.agent_algorithms.openai_math.planning.step_planner import (
    parse_step_plan,
    plan_fingerprint,
    planner_quality_feedback,
    validate_plan_contract,
)
from math_agent.agent_algorithms.openai_math.planning.plan_critic import (
    build_plan_critic_prompt,
    parse_plan_critic_response,
)
from math_agent.agent_algorithms.openai_math.knowledge_state import record_plan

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
    planner_attempts: list[dict[str, Any]] = []
    critic_reviews: list[dict[str, Any]] = []
    payload: dict[str, Any] | None = None
    rejected_payload: dict[str, Any] | None = None
    critic_blocked = False
    try:
        prompt = progress_context.build_planner_context(state)
        planner_llm = getattr(agent, "openai_planner_llm", None)
        if planner_llm is None:
            raise AttributeError("planner LLM is not configured")
        base_prompt = _planner_prompt(prompt)
        max_attempts = min(2, max(1, int(getattr(agent.config, "planner_max_attempts", 2))))
        planner_history: list[dict[str, str]] = []
        request_prompt = base_prompt
        for attempt in range(1, max_attempts + 1):
            attempt_raw_response = ""
            critic_review: dict[str, Any] | None = None
            try:
                response = planner_llm(
                    request_prompt,
                    conversation_messages=planner_history or None,
                    temperature=float(agent.config.planner_temperature),
                    max_tokens=int(agent.config.planner_max_tokens),
                    thinking_mode=bool(getattr(agent.config, "planner_thinking_mode", False)),
                )
                attempt_raw_response = str(getattr(response, "content", "") or "")
                raw_response = attempt_raw_response
                payload = _parse_plan_payload(
                    raw_response,
                    problem=str(state.get("problem") or solve_state.get("problem") or ""),
                )
                if previous_plan.steps and bool(solve_state.get("replan_requested")):
                    old_fingerprint = plan_fingerprint(plan_state_to_dict(previous_plan))
                    new_fingerprint = plan_fingerprint(payload)
                    if old_fingerprint == new_fingerprint:
                        critic_blocked = True
                        rejected_payload = payload
                        raise ValueError("NO_MATERIAL_PLAN_CHANGE")
                critic_review = _review_candidate_plan(agent, state, payload)
                # Deterministic contract findings are authoritative for
                # planner overreach.  The LLM Critic still sees the complete
                # candidate and may add semantic issues, but it cannot
                # approve a step that already contains a leaked result,
                # locked method, or oversized obligation.
                static_warnings = list(payload.get("planner_quality_warnings", []) or [])
                if critic_review.get("status") == "accept" and static_warnings:
                    critic_review = {
                        **critic_review,
                        "status": "repair",
                        "repair_scope": static_warnings[0].rsplit(":", 1)[-1],
                        "issues": [
                            *list(critic_review.get("issues", []) or []),
                            *static_warnings,
                        ],
                        "issue_objects": [
                            *list(critic_review.get("issue_objects", []) or []),
                            *[
                                {
                                    "code": warning.split(":", 2)[1].upper()
                                    if warning.count(":") >= 2 else "STATIC_PLAN_QUALITY",
                                    "step_id": warning.rsplit(":", 1)[-1],
                                    "severity": "fatal",
                                    "concrete_issue": warning,
                                    "test_or_counterexample": "deterministic planner contract check",
                                    "repair_scope": warning.rsplit(":", 1)[-1],
                                    "minimal_repair": "remove the unverified assertion or split the obligation",
                                    "blocks_execution": True,
                                }
                                for warning in static_warnings
                            ],
                        ],
                    }
                critic_reviews.append(critic_review)
                if critic_review["status"] == "deferred":
                    planner_attempts.append(
                        {
                            "attempt": attempt,
                            "accepted": True,
                            "error": "",
                            "critic_status": "deferred",
                            "critic_issues": [],
                            "critic_issue_objects": [],
                        }
                    )
                    parse_error = ""
                    critic_blocked = False
                    break
                if critic_review["status"] != "accept":
                    critic_blocked = True
                    issue_text = "; ".join(critic_review.get("issues", []))
                    rejected_payload = payload
                    payload = None
                    raise ValueError(
                        f"plan_critic_{critic_review['status']}: "
                        + (issue_text or critic_review.get("parse_error", "uncertain review"))
                    )
                planner_attempts.append(
                    {
                        "attempt": attempt,
                        "accepted": True,
                        "error": "",
                        "critic_status": critic_review["status"],
                        "critic_issues": list(critic_review.get("issues", [])),
                        "critic_issue_objects": list(critic_review.get("issue_objects", [])),
                    }
                )
                parse_error = ""
                critic_blocked = False
                break
            except Exception as exc:
                category = str(getattr(exc, "error_category", "") or "").strip()
                parse_error = f"{category + ': ' if category else ''}{type(exc).__name__}: {exc}"
                planner_attempts.append(
                    {
                        "attempt": attempt,
                        "accepted": False,
                        "error": parse_error,
                        "critic_status": (
                            critic_review.get("status", "")
                            if critic_review is not None
                            else ""
                        ),
                        "critic_issues": (
                            list(critic_review.get("issues", []))
                            if critic_review is not None
                            else []
                        ),
                        "critic_issue_objects": (
                            list(critic_review.get("issue_objects", []))
                            if critic_review is not None
                            else []
                        ),
                    }
                )
                # Keep the original task and the retry turn, but do not feed a
                # rejected plan back as assistant context. Low-temperature
                # planners tend to copy that invalid plan verbatim.
                planner_history.extend(
                    [
                        {"role": "user", "content": request_prompt},
                        {
                            "role": "assistant",
                            "content": "The candidate plan was rejected; regenerate it from Step 1.",
                        },
                    ]
                )
                request_prompt = _planner_retry_prompt(
                    parse_error,
                    repair_scope=(critic_review or {}).get("repair_scope", ""),
                    candidate_payload=rejected_payload,
                )
    except Exception as exc:
        category = str(getattr(exc, "error_category", "") or "").strip()
        parse_error = f"{category + ': ' if category else ''}{type(exc).__name__}: {exc}"

    infrastructure_failure = _is_infrastructure_error(parse_error)
    if payload is None and infrastructure_failure and previous_plan.steps:
        # Preserve the active plan exactly. Infrastructure failures are not a
        # mathematical reason to create a new plan or a fallback step.
        planning_metrics = _update_planning_metrics(
            solve_state,
            previous_plan,
            has_existing_plan=True,
        )
        solve_state = merge_solve_state(
            solve_state,
            current_phase="planning_deferred",
            planning_enabled=True,
            replan_requested=False,
            planning_metrics=planning_metrics,
            plan_status=previous_plan.status,
            planning_diagnostics={
                "parse_ok": False,
                "fallback_used": False,
                "parse_error": parse_error,
                "error_category": classify_error(RuntimeError(parse_error)),
                "attempts": planner_attempts,
                "critic_reviews": critic_reviews,
                "preserved_plan": previous_plan.plan_id,
            },
        )
        return {
            "solve_state": solve_state,
            "trace": [{
                "step": "plan",
                "event_type": "planning_deferred_infrastructure_failure",
                "content": {
                    "plan_id": previous_plan.plan_id,
                    "error_category": classify_error(RuntimeError(parse_error)),
                    "parse_error": parse_error,
                    "fallback_used": False,
                },
            }],
        }
    if payload is None and critic_blocked:
        # Do not turn a plan rejected by the independent reviewer into a
        # one-step fallback.  That would execute exactly the plan-level defect
        # the Critic was supposed to stop.  Verified facts remain in the
        # separate ledger and the workflow can use its direct reasoning path.
        plan = PlanState(
            version=max(1, int(previous_plan.version) + 1),
            plan_id=f"plan_v{max(1, int(previous_plan.version) + 1)}",
            parent_plan_id=previous_plan.plan_id or (
                f"plan_v{previous_plan.version}" if previous_plan.version else ""
            ),
            created_from="replan",
            creation_reason=parse_error,
            status="blocked",
            global_goal=str(
                previous_plan.global_goal
                or state.get("problem")
                or solve_state.get("problem")
                or ""
            ).strip(),
            strategy=StrategyState(name="critic_blocked", status="blocked"),
            artifacts={
                artifact_id: artifact
                for artifact_id, artifact in previous_plan.artifacts.items()
                if artifact.status == "verified"
            },
            failure_events=list(previous_plan.failure_events),
            replan_count=previous_plan.replan_count + 1,
        )
        fallback_used = False
    else:
        if payload is None:  # Exhausted protocol retries or no planner configured.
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

    planning_metrics = _update_planning_metrics(
        solve_state,
        plan,
        has_existing_plan=bool(previous_plan.steps),
    )
    solution_graph = record_plan(
        solve_state.get("solution_graph"),
        plan_version=plan.version,
        strategy=plan.strategy.name,
        steps=plan.steps.values(),
        previous_plan_version=previous_plan.version if previous_plan.steps else 0,
        inherited_fact_ids=(solve_state.get("fact_ledger", {}) or {}).keys(),
        status=("blocked" if critic_blocked else "fallback" if fallback_used else "active"),
        problem=str(state.get("problem") or solve_state.get("problem") or ""),
        parent_plan_id=plan.parent_plan_id,
        created_from=plan.created_from,
        creation_reason=plan.creation_reason,
    )
    solve_state = merge_solve_state(
        solve_state,
        current_phase="planning",
        planning_enabled=not critic_blocked,
        replan_requested=False,
        verification_pending_step_id="",
        verification_pending_artifact_ids=[],
        step_verification_status="pending",
        final_verification_status="pending",
        final_submission_ready=False,
        final_verification_failures=0,
        final_verification_signature="",
        final_verification_stall_count=0,
        step_verification_failures={},
        step_failure_reason_types={},
        step_failure_counters={},
        planning_metrics=planning_metrics,
        step_verifier_protocol_failures={},
        step_reasoning_rounds={},
        plan_state=plan_state_to_dict(plan),
        plan_version=plan.version,
        plan_status=("blocked" if critic_blocked else "fallback" if fallback_used else "success"),
        solution_graph=solution_graph,
        current_step_id="",
        action_failure_streak=0,
        planning_diagnostics={
            "parse_ok": not bool(parse_error),
            "fallback_used": fallback_used,
            "parse_error": parse_error,
            "raw_response": raw_response,
            "attempts": planner_attempts,
            "critic_reviews": critic_reviews,
            "step_count": len(plan.steps),
            "strategy": plan.strategy.name,
            "contract_metrics": planning_metrics,
        },
    )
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
                    "planner_attempt_count": len(planner_attempts),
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
    existing = plan_state_from_dict(_solve_state(state).get("plan_state"))
    has_existing_plan = bool(existing.steps)
    version = max(0, int(existing.version)) + 1
    plan_id = f"plan_v{version}"
    parent_plan_id = str(
        existing.plan_id
        or (f"plan_v{existing.version}" if has_existing_plan else "")
    ).strip()
    creation_reason = ""
    if has_existing_plan and existing.failure_events:
        latest_failure = existing.failure_events[-1]
        if isinstance(latest_failure, dict):
            creation_reason = str(
                latest_failure.get("reason")
                or latest_failure.get("repair_hint")
                or latest_failure.get("reason_type")
                or "previous plan could not progress"
            ).strip()
    preserved_artifacts = {
        artifact_id: artifact
        for artifact_id, artifact in existing.artifacts.items()
        if artifact.status == "verified"
        and artifact.lifecycle_status not in {"archived", "superseded", "revoked"}
    }
    steps: dict[str, StepState] = {}
    for index, raw_step in enumerate(raw_steps, start=1):
        if not isinstance(raw_step, dict):
            raise ValueError(f"step {index} must be an object")
        step_id = str(raw_step.get("id") or "").strip()
        goal = str(raw_step.get("goal") or "").strip()
        root_obligation_id = str(
            raw_step.get("root_obligation_id") or "root_1"
        ).strip()
        task_type = str(raw_step.get("task_type") or "unknown").strip().lower()
        input_text = str(raw_step.get("input") or "").strip()
        expected_output = str(raw_step.get("expected_output") or "").strip()
        output_schema = str(
            raw_step.get("output_schema") or expected_output
        ).strip()
        dependencies = _string_list(raw_step.get("dependencies"))
        success_criteria = _string_list(raw_step.get("success_criteria"))
        required = _parse_bool(raw_step.get("required"), default=True)
        expected_evidence = _string_list(raw_step.get("expected_evidence"))
        closure_targets = _string_list(raw_step.get("closure_targets"))
        method_hints = _string_list(raw_step.get("method_hints"))
        method_hypotheses = [
            item if isinstance(item, dict)
            else {"method_family": str(item), "status": "unverified"}
            for item in list(raw_step.get("method_hypotheses") or [])
        ]
        goal_claim = str(raw_step.get("goal_claim") or goal).strip()
        obligation_type = str(raw_step.get("obligation_type") or "").strip().lower()
        local_assumptions = _string_list(raw_step.get("local_assumptions"))
        available_fact_ids = _string_list(raw_step.get("available_fact_ids"))
        allowed_fact_ids = list(dict.fromkeys([
            *available_fact_ids,
            *_string_list(raw_step.get("allowed_fact_ids")),
        ]))
        branch_id = str(raw_step.get("branch_id") or "").strip()
        risk_tags = _string_list(raw_step.get("risk_tags"))
        verifier_profile = str(
            raw_step.get("verifier_profile") or "llm_judge"
        ).strip().lower()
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
        if not expected_output:
            raise ValueError(f"step {step_id} is missing expected_output")
        if not success_criteria:
            raise ValueError(f"step {step_id} is missing success_criteria")
        if task_type not in {
            "compute", "derive", "prove", "construct", "verify", "search",
            "classify", "bound", "enumerate", "deterministic_batch", "counterexample", "formulate",
            "refine", "unknown",
        }:
            raise ValueError(f"step {step_id} has invalid task_type: {task_type}")
        known_facts = _verified_fact_ids(_solve_state(state))
        unknown_facts = [fact_id for fact_id in allowed_fact_ids if fact_id not in known_facts]
        if unknown_facts:
            raise ValueError(
                f"step {step_id} references unavailable verified facts: {unknown_facts}"
            )
        new_step = StepState(
            step_id=step_id,
            plan_id=plan_id,
            goal=goal,
            root_obligation_id=root_obligation_id,
            required=required,
            task_type=task_type,
            input=input_text,
            expected_output=expected_output,
            output_schema=output_schema,
            dependencies=dependencies,
            success_criteria=success_criteria,
            expected_evidence=expected_evidence,
            closure_targets=closure_targets,
            method_hints=method_hints,
            method_hypotheses=method_hypotheses,
            goal_claim=goal_claim,
            obligation_type=obligation_type,
            local_assumptions=local_assumptions,
            available_fact_ids=available_fact_ids,
            allowed_fact_ids=allowed_fact_ids,
            branch_id=branch_id,
            risk_tags=risk_tags,
            verifier_profile=verifier_profile,
        )
        prior_step = existing.steps.get(step_id)
        if prior_step is not None and prior_step.status == "completed":
            prior_verified = str(prior_step.current_verified_artifact_id or "").strip()
            if prior_verified in preserved_artifacts:
                new_step.status = "completed"
                new_step.current_artifact_id = prior_verified
                new_step.current_verified_artifact_id = prior_verified
                new_step.artifact_ids = [prior_verified]
        steps[step_id] = new_step

    _validate_dependencies(steps)
    contract_errors = validate_plan_contract(
        steps.values(),
        verified_fact_ids=_verified_fact_ids(_solve_state(state)),
    )
    hard_contract_errors = [
        item for item in contract_errors
        if item.startswith(("invalid_fact_scope:", "invalid_dependency:", "dependency_not_earlier:"))
    ]
    if hard_contract_errors:
        raise ValueError("plan contract rejected: " + "; ".join(hard_contract_errors))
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
        plan_id=plan_id,
        parent_plan_id=parent_plan_id,
        created_from="replan" if has_existing_plan else "initial",
        creation_reason=creation_reason,
        status="fallback" if fallback_used else "active",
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
        attempts={},
        artifacts=preserved_artifacts,
        failure_events=list(existing.failure_events),
        replan_count=existing.replan_count + (1 if has_existing_plan else 0),
    )


def _parse_plan_payload(raw: str, *, problem: str = "") -> dict[str, Any]:
    # The planner is intentionally a text protocol. Do not ask the model for
    # JSON or silently accept a JSON-shaped answer as a second contract.
    parsed = parse_step_plan(raw, problem=problem)
    if not parsed.parse_ok or not parsed.steps:
        raise ValueError(f"planner returned an invalid plan protocol: {parsed.parse_error}")
    return {
        "global_goal": "",
        "strategy": {"name": "strict_step_plan", "confidence": 0.0},
        "steps": [
            {
                "id": step.step_id,
                "goal": step.goal,
                "root_obligation_id": step.root_obligation_id,
                "required": step.required,
                "task_type": step.task_type,
                "input": step.input,
                "expected_output": step.expected_output,
                "output_schema": step.output_schema,
                "dependencies": list(step.dependencies),
                "success_criteria": [step.success_criteria],
                "expected_evidence": list(step.expected_evidence),
                "closure_targets": list(step.closure_targets),
                "method_hints": list(step.method_hints),
                "method_hypotheses": list(step.method_hypotheses),
                "goal_claim": step.goal_claim,
                "obligation_type": step.obligation_type,
                "local_assumptions": list(step.local_assumptions),
                "available_fact_ids": list(step.available_fact_ids),
                "allowed_fact_ids": list(step.allowed_fact_ids),
                "branch_id": step.branch_id,
                "risk_tags": list(step.risk_tags),
                "verifier_profile": step.verifier_profile,
            }
            for step in parsed.steps
        ],
        "planner_quality_warnings": list(parsed.quality_warnings),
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
                "expected_output": "a complete mathematical solution artifact",
                "dependencies": [],
                "success_criteria": ["produce a complete, non-empty mathematical conclusion"],
                "method_hints": [],
            }
        ],
    }


def _review_candidate_plan(
    agent: Any,
    state: dict[str, Any],
    payload: dict[str, Any],
) -> dict[str, Any]:
    critic_llm = getattr(agent, "openai_plan_critic_llm", None)
    if not bool(getattr(agent.config, "enable_plan_critic", True)) or critic_llm is None:
        return {
            "status": "accept",
            "issues": [],
            "issue_objects": [],
            "parse_ok": True,
            "parse_error": "",
            "raw_response": "",
            "repair_scope": "",
            "skipped": True,
        }

    solve_state = _solve_state(state)
    prompt = build_plan_critic_prompt(
        problem=str(state.get("problem") or solve_state.get("problem") or ""),
        candidate_plan=payload,
        verified_facts=solve_state.get("fact_ledger", {}),
        verified_artifacts=plan_state_to_dict(
            plan_state_from_dict(solve_state.get("plan_state"))
        ).get("artifacts", {}),
        failures=solve_state.get("failure_ledger", []),
    )
    try:
        response = critic_llm(
            prompt,
            temperature=float(getattr(agent.config, "plan_critic_temperature", 0.0)),
            max_tokens=int(getattr(agent.config, "plan_critic_max_tokens", 2048)),
            thinking_mode=bool(getattr(agent.config, "plan_critic_thinking_mode", False)),
        )
        response_content = getattr(response, "content", "")
        if isinstance(response, dict):
            response_content = response.get("content", response_content)
        review = parse_plan_critic_response(str(response_content or ""))
    except Exception as exc:
        return {
            "status": "deferred",
            "issues": [],
            "parse_ok": False,
            "parse_error": f"{type(exc).__name__}: {exc}",
            "error_category": str(getattr(exc, "error_category", "transport_error")),
            "raw_response": "",
            "repair_scope": "",
            "skipped": False,
        }
    issue_objects = [issue.to_dict() for issue in review.issue_objects]
    supported_issue_objects = _supported_critic_issues(payload, issue_objects)
    status = review.status if review.parse_ok else "uncertain"
    issues = list(review.issues)
    discarded_issues: list[dict[str, Any]] = []
    if status in {"repair", "reject"} and issue_objects:
        discarded_issues = [
            item for item in issue_objects if item not in supported_issue_objects
        ]
        if not supported_issue_objects:
            status = "accept"
            issues = []
        else:
            issues = [
                str(item.get("concrete_issue") or item.get("code") or "")
                for item in supported_issue_objects
            ]
    repair_scope = review.repair_scope
    if not repair_scope and supported_issue_objects:
        repair_scope = str(supported_issue_objects[0].get("step_id") or "")
    return {
        "status": status,
        "issues": issues,
        "issue_objects": supported_issue_objects,
        "discarded_issue_objects": discarded_issues,
        "parse_ok": review.parse_ok,
        "parse_error": review.parse_error,
        "raw_response": review.raw_response,
        "repair_scope": repair_scope,
        "skipped": False,
    }


def _supported_critic_issues(
    payload: dict[str, Any],
    issues: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Discard dependency objections contradicted by the step contract."""

    steps = {
        str(step.get("id") or step.get("step_id") or ""): step
        for step in list(payload.get("steps", []) or [])
        if isinstance(step, dict)
    }
    supported: list[dict[str, Any]] = []
    for issue in issues:
        step = steps.get(str(issue.get("step_id") or ""))
        text = " ".join(
            str(issue.get(key) or "")
            for key in ("code", "concrete_issue", "test_or_counterexample")
        ).casefold()
        dependency_issue = (
            str(issue.get("code") or "").upper()
            in {"MISSING_DEPENDENCY", "DEPENDENCY_GAP", "INVALID_DEPENDENCY", "CODE"}
            and any(token in text for token in ("depend", "dependency", "verified result"))
        )
        if dependency_issue and isinstance(step, dict):
            dependencies = [
                str(item).strip() for item in step.get("dependencies", []) or []
            ]
            input_text = " ".join(str(step.get("input") or "").casefold().split())
            if dependencies and all(
                dependency.casefold() in input_text
                or dependency.casefold().replace("_", " ") in input_text
                for dependency in dependencies
            ):
                continue
        supported.append(issue)
    return supported


def _planner_prompt(context: dict[str, Any]) -> str:
    return (
        "Create a staged plan for the problem using the Step N line protocol "
        "defined in the system instruction. "
        "Use only the supplied problem and verified artifacts. "
        "Do not output JSON, solve any step, or add explanations. "
        "Treat F_failed_strategy_ledger as a prohibition list: do not repeat a "
        "method family marked forbidden_until_replanned=true. A counterexample "
        "is control feedback, not a premise and not a replacement solution. "
        "Write one complete Step N line containing GOAL, INPUT, EXPECTED_OUTPUT, "
        "SUCCESS_CRITERIA, DEPENDENCIES, TASK_TYPE, OUTPUT_SCHEMA, RISK_TAGS, "
        "and optional METHOD_HINTS. "
        "For proof-like problems, optionally include GOAL_CLAIM, OBLIGATION_TYPE, "
        "LOCAL_ASSUMPTIONS, AVAILABLE_FACT_IDS, and BRANCH_ID; these describe "
        "scope only and must not contain an unverified answer or forced method. "
        "Use ALLOWED_FACT_IDS for the exact active verified Fact Ledger entries, "
        "ROOT_OBLIGATION_ID to connect the local task to its top-level obligation, "
        "and VERIFIER_PROFILE to describe the appropriate checking mode. "
        "EXPECTED_OUTPUT names only the artifact type; SUCCESS_CRITERIA states "
        "only its acceptance standard. Neither may reveal an answer.\n"
        f"{context}"
    )


def _planner_retry_prompt(
    error: str,
    *,
    repair_scope: str = "",
    candidate_payload: dict[str, Any] | None = None,
) -> str:
    base = (
        "The previous complete plan was rejected by the planner quality gate. "
        "Generate a new complete plan from Step 1; do not patch or explain the "
        "old plan. Audit every step, not only the first reported failure. "
        f"Rejection: {str(error or 'invalid planner output')}. "
        f"Required correction: {planner_quality_feedback(error)}"
    )
    if "plan_critic_reject" in str(error).casefold():
        base += (
            " The previous route is unusable. Replace the affected method family "
            "or dependency structure; changing wording without a material route "
            "change is not a repair."
        )
    elif "plan_critic_repair" in str(error).casefold():
        base += (
            " Keep every unaffected step unchanged and apply only the Critic's "
            "minimal requested modification."
        )
    if not repair_scope:
        return base

    # A Critic repair scope is deliberately advisory: the model still returns
    # a complete plan, while the protected prefix prevents a local defect from
    # causing already-valid obligations to drift during regeneration.
    steps = (candidate_payload or {}).get("steps", [])
    prefix: list[dict[str, Any]] = []
    target_match = re.search(r"(\d+)$", str(repair_scope))
    target_number = int(target_match.group(1)) if target_match else 1
    if isinstance(steps, list):
        prefix = [
            item for item in steps
            if isinstance(item, dict)
            and _step_number(item.get("id")) < target_number
        ]
    return (
        f"{base}\n\nThe independent Critic identified a local repair scope: "
        f"suffix_from={repair_scope}. Preserve every step before that point "
        "including its IDs, goals, dependencies, and contract fields. "
        "Regenerate only the affected suffix, while still returning the full "
        "plan in the required Step N protocol. The response must begin with "
        "Step 1, include the repaired step at its original ID, and use contiguous "
        "step numbers. Never output only the suffix. Do not solve any step.\n"
        "Protected prefix:\n"
        f"{json.dumps(prefix, ensure_ascii=False, default=str)}"
    )


def _step_number(value: Any) -> int:
    match = re.search(r"(\d+)$", str(value or ""))
    return int(match.group(1)) if match else 10**9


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


def _is_infrastructure_error(error: str) -> bool:
    text = str(error or "").lower()
    return any(
        token in text
        for token in (
            "rate_limit",
            "transport_error",
            "timeout",
            "timed out",
            "connection",
            "request too frequent",
            "-20048",
            "-20014",
        )
    )


def _verified_fact_ids(solve_state: dict[str, Any]) -> set[str]:
    facts = solve_state.get("fact_ledger", {}) or {}
    if not isinstance(facts, dict):
        return set()
    return {
        str(fact_id)
        for fact_id, fact in facts.items()
        if isinstance(fact, dict)
        and str(fact.get("status") or "").lower() == "verified"
        and bool(fact.get("active", True))
    }


def _update_planning_metrics(
    solve_state: dict[str, Any],
    plan: PlanState,
    *,
    has_existing_plan: bool,
) -> dict[str, Any]:
    metrics = dict(solve_state.get("planning_metrics", {}) or {})
    numeric_keys = (
        "plans_generated", "plan_revisions", "steps_observed", "executable_steps",
        "oversized_steps", "unverified_assumption_steps", "dependency_checks",
        "accurate_dependency_checks", "step_refinement_attempts",
        "step_refinement_successes", "unknown_due_to_plan_error",
    )
    for key in numeric_keys:
        try:
            metrics[key] = int(metrics.get(key, 0) or 0)
        except (TypeError, ValueError):
            metrics[key] = 0
    metrics["plans_generated"] += 1
    metrics["plan_revisions"] += 1 if has_existing_plan else 0
    for step in plan.steps.values():
        metrics["steps_observed"] += 1
        executable = bool(
            step.goal
            and step.input
            and step.expected_output
            and step.output_schema
            and step.success_criteria
        )
        metrics["executable_steps"] += 1 if executable else 0
        text = " ".join(
            [step.goal, step.input, " ".join(step.success_criteria), " ".join(step.method_hints)]
        ).casefold()
        oversized = (
            "solve the whole problem" in text
            or "complete the proof" in text
            or text.count(" and ") >= 2
        )
        metrics["oversized_steps"] += 1 if oversized else 0
        unverified = bool(
            "using phi" in text
            or "must use" in text
            or "strictly decreases" in text
            or "is invariant" in text
        )
        metrics["unverified_assumption_steps"] += 1 if unverified else 0
        for dependency in step.dependencies:
            metrics["dependency_checks"] += 1
            if dependency.casefold() in step.input.casefold():
                metrics["accurate_dependency_checks"] += 1
    observed = max(1, metrics["steps_observed"])
    metrics["step_executability_rate"] = round(metrics["executable_steps"] / observed, 6)
    metrics["oversized_step_rate"] = round(metrics["oversized_steps"] / observed, 6)
    metrics["unverified_assumption_in_plan_rate"] = round(
        metrics["unverified_assumption_steps"] / observed, 6
    )
    dependency_checks = metrics["dependency_checks"]
    metrics["dependency_accuracy"] = round(
        metrics["accurate_dependency_checks"] / dependency_checks, 6
    ) if dependency_checks else 1.0
    plans = max(1, metrics["plans_generated"])
    metrics["plan_revision_rate"] = round(metrics["plan_revisions"] / plans, 6)
    refinements = metrics["step_refinement_attempts"]
    metrics["step_refinement_success_rate"] = round(
        metrics["step_refinement_successes"] / refinements, 6
    ) if refinements else 0.0
    return metrics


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


def _parse_bool(value: Any, *, default: bool = False) -> bool:
    text = str(value or "").strip().casefold()
    if not text:
        return default
    if text in {"true", "1", "yes", "required"}:
        return True
    if text in {"false", "0", "no", "optional"}:
        return False
    return default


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
