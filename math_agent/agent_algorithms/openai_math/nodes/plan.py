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
    ADVISORY_CODES,
    HARD_REJECT_CODES,
    build_plan_critic_prompt,
    normalize_plan_issue_code,
    parse_plan_critic_response,
)
from math_agent.agent_algorithms.openai_math.solve_graph import SolveGraphManager

from ..reasoning import progress_context
from ..state import NodeResult, merge_solve_state


# The planner should prefer a short horizon, but a relevant executable plan
# must not be discarded merely because the problem needs a few more stages.
MAX_PLAN_STEPS = 8


def plan_node(agent: Any, state: dict[str, Any]) -> NodeResult:
    """Generate, validate, and commit one staged-solving plan."""

    solve_state = _solve_state(state)
    previous_plan = plan_state_from_dict(solve_state.get("plan_state"))
    accepted_plan = plan_state_from_dict(solve_state.get("accepted_plan"))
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
    repair_base_payload: dict[str, Any] | None = None
    repair_step_ids: list[str] = []
    recheck_issues: list[dict[str, Any]] = []
    critic_blocked = False
    advisory_plan_issue_codes = set(ADVISORY_CODES)
    try:
        prompt = progress_context.build_planner_context(state)
        planner_llm = getattr(agent, "openai_planner_llm", None)
        if planner_llm is None:
            raise AttributeError("planner LLM is not configured")
        max_plan_steps = max(
            1,
            int(getattr(agent.config, "planner_max_steps", MAX_PLAN_STEPS)),
        )
        planner_context = _planner_context_payload(prompt)
        base_prompt = _planner_prompt(prompt, max_steps=max_plan_steps)
        max_attempts = min(2, max(1, int(getattr(agent.config, "planner_max_attempts", 2))))
        request_prompt = base_prompt
        for attempt in range(1, max_attempts + 1):
            attempt_raw_response = ""
            critic_review: dict[str, Any] | None = None
            try:
                response = planner_llm(
                    request_prompt,
                    # Planning and repair requests are independent sessions.
                    # The repair prompt carries only the frozen plan contract
                    # and localized Critic issues, never hidden model history.
                    conversation_messages=None,
                    temperature=float(agent.config.planner_temperature),
                    max_tokens=int(agent.config.planner_max_tokens),
                    thinking_mode=bool(getattr(agent.config, "planner_thinking_mode", False)),
                )
                if bool(getattr(response, "was_truncated", False)):
                    raise ValueError("PLAN_RESPONSE_TRUNCATED")
                attempt_raw_response = str(getattr(response, "content", "") or "")
                raw_response = attempt_raw_response
                candidate_payload = _parse_plan_payload(
                    raw_response,
                    problem=str(state.get("problem") or solve_state.get("problem") or ""),
                    mode=(
                        "repair"
                        if repair_base_payload is not None
                        else "replan"
                        if previous_plan.steps and bool(solve_state.get("replan_requested"))
                        else "initial"
                    ),
                    max_steps=max_plan_steps,
                )
                payload = (
                    _merge_local_plan_repair(
                        repair_base_payload,
                        candidate_payload,
                        repair_step_ids,
                    )
                    if repair_base_payload is not None and repair_step_ids
                    else candidate_payload
                )
                if previous_plan.steps and bool(solve_state.get("replan_requested")):
                    old_fingerprint = plan_fingerprint(plan_state_to_dict(previous_plan))
                    new_fingerprint = plan_fingerprint(payload)
                    if old_fingerprint == new_fingerprint:
                        critic_blocked = True
                        rejected_payload = payload
                        raise ValueError("NO_MATERIAL_PLAN_CHANGE")
                if not bool(getattr(agent.config, "enable_plan_critic", True)):
                    # Coverage-first planning gate: a parseable candidate with
                    # at least one non-empty Step is executable. Quality
                    # warnings remain diagnostic and cannot trigger repair.
                    critic_review = {
                        "status": "accept",
                        "issues": [],
                        "issue_objects": [],
                        "repair_scope": "",
                        "parse_error": "",
                        "review_mode": "deterministic_nonempty",
                        "planner_quality_warnings": list(
                            payload.get("planner_quality_warnings", []) or []
                        ),
                    }
                    critic_reviews.append(critic_review)
                    planner_attempts.append(
                        {
                            "attempt": attempt,
                            "accepted": True,
                            "error": "",
                            "critic_status": "disabled",
                            "critic_issues": [],
                            "critic_issue_objects": [],
                            "review_mode": "deterministic_nonempty",
                        }
                    )
                    parse_error = ""
                    critic_blocked = False
                    break
                critic_review = _review_candidate_plan(
                    agent,
                    state,
                    payload,
                    recheck_issues=recheck_issues,
                )
                critic_issue_codes = {
                    str(item.get("code") or "").strip().upper()
                    for item in list(critic_review.get("issue_objects", []) or [])
                }
                static_warnings = list(payload.get("planner_quality_warnings", []) or [])
                static_warning_codes = {
                    normalize_plan_issue_code(
                        str(warning).split(":", 2)[1]
                        if str(warning).count(":") >= 2 else ""
                    )
                    for warning in static_warnings
                }
                all_plan_issue_codes = {
                    code for code in {*(critic_issue_codes or set()), *(static_warning_codes or set())}
                    if code
                }
                only_advisory_issues = bool(all_plan_issue_codes) and all(
                    code in advisory_plan_issue_codes for code in all_plan_issue_codes
                )
                # Deterministic contract findings are authoritative for
                # planner overreach.  The LLM Critic still sees the complete
                # candidate and may add semantic issues, but it cannot
                # approve a step that already contains a leaked result,
                # locked method, or oversized obligation.
                if critic_review.get("status") == "accept" and static_warnings:
                    if only_advisory_issues:
                        critic_review = {
                            **critic_review,
                            "issues": [
                                *list(critic_review.get("issues", []) or []),
                                *static_warnings,
                            ],
                            "issue_objects": [
                                *list(critic_review.get("issue_objects", []) or []),
                                *[
                                    {
                                        "code": normalize_plan_issue_code(
                                            warning.split(":", 2)[1]
                                            if warning.count(":") >= 2 else "STATIC_PLAN_QUALITY"
                                        ),
                                        "step_id": warning.rsplit(":", 1)[-1],
                                        "severity": "advisory",
                                        "concrete_issue": warning,
                                        "test_or_counterexample": "deterministic planner contract check",
                                        "repair_scope": warning.rsplit(":", 1)[-1],
                                        "minimal_repair": "remove the unverified assertion or split the obligation",
                                        "blocks_execution": False,
                                    }
                                    for warning in static_warnings
                                ],
                            ],
                        }
                    else:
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
                                        "code": normalize_plan_issue_code(
                                            warning.split(":", 2)[1]
                                            if warning.count(":") >= 2 else "STATIC_PLAN_QUALITY"
                                        ),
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
                elif critic_review.get("status") == "repair" and only_advisory_issues:
                    critic_review = {
                        **critic_review,
                        "status": "accept",
                    }
                critic_reviews.append(critic_review)
                if critic_review["status"] == "deferred":
                    if accepted_plan.steps:
                        payload = None
                    parse_error = critic_review.get("parse_error", "critic_deferred")
                    planner_attempts.append(
                        {
                            "attempt": attempt,
                            "accepted": not bool(accepted_plan.steps),
                            "error": "",
                            "critic_status": "deferred",
                            "critic_issues": [],
                            "critic_issue_objects": [],
                        }
                    )
                    # A Critic protocol/runtime failure is not mathematical
                    # evidence against the candidate plan. Execute a
                    # structurally valid first plan provisionally, or restore
                    # the last accepted plan when one already exists.
                    critic_blocked = False
                    break
                if critic_review["status"] != "accept":
                    critic_blocked = True
                    issue_text = "; ".join(critic_review.get("issues", []))
                    rejected_payload = payload
                    if critic_review["status"] == "repair":
                        repair_base_payload = payload
                        repair_step_ids = _critic_repair_step_ids(
                            critic_review,
                            payload,
                        )
                        recheck_issues = list(
                            critic_review.get("issue_objects", []) or []
                        )
                    else:
                        repair_base_payload = None
                        repair_step_ids = []
                        recheck_issues = []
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
                request_prompt = _planner_retry_prompt(
                    parse_error,
                    repair_scope=(critic_review or {}).get("repair_scope", ""),
                    candidate_payload=rejected_payload,
                    repair_step_ids=repair_step_ids,
                    issue_objects=(critic_review or {}).get("issue_objects", []),
                    planner_context=planner_context,
                    max_steps=max_plan_steps,
                )
    except Exception as exc:
        category = str(getattr(exc, "error_category", "") or "").strip()
        parse_error = f"{category + ': ' if category else ''}{type(exc).__name__}: {exc}"

    infrastructure_failure = _is_infrastructure_error(parse_error)
    preserved_plan = accepted_plan if accepted_plan.steps else previous_plan
    preserve_reason = ""
    can_restore_accepted = not (
        critic_blocked
        and bool(solve_state.get("replan_requested"))
    )
    if payload is None and preserved_plan.steps and can_restore_accepted:
        if infrastructure_failure:
            preserve_reason = "infrastructure_failure"
        elif critic_blocked and accepted_plan.steps:
            preserve_reason = "repair_or_review_failed"
        elif accepted_plan.steps and not bool(solve_state.get("replan_requested")):
            preserve_reason = "candidate_or_review_failure"
    if preserve_reason:
        # A failed request or repair cannot erase an already accepted plan.
        # This is a plan-bank rollback, not a mathematical replan.
        planning_metrics = _update_planning_metrics(
            solve_state,
            preserved_plan,
            has_existing_plan=True,
        )
        preserved_dict = plan_state_to_dict(preserved_plan)
        solve_state = merge_solve_state(
            solve_state,
            current_phase="planning_restored",
            planning_enabled=True,
            replan_requested=False,
            planning_metrics=planning_metrics,
            plan_status="success",
            plan_state=preserved_dict,
            active_plan=preserved_dict,
            active_plan_id=preserved_plan.plan_id,
            planning_diagnostics={
                "parse_ok": False,
                "fallback_used": False,
                "parse_error": parse_error,
                "error_category": classify_error(RuntimeError(parse_error)),
                "attempts": planner_attempts,
                "critic_reviews": critic_reviews,
                "preserved_plan": preserved_plan.plan_id,
                "preserve_reason": preserve_reason,
            },
        )
        return {
            "solve_state": solve_state,
            "trace": [{
                "step": "plan",
                "event_type": "accepted_plan_restored",
                "content": {
                    "plan_id": preserved_plan.plan_id,
                    "reason": preserve_reason,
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
    graph_manager = SolveGraphManager(
        solve_state.get("solution_graph"),
        problem=str(state.get("problem") or solve_state.get("problem") or ""),
        problem_id=str(state.get("metadata", {}).get("idx") or ""),
    )
    solution_graph = graph_manager.compile_plan(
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
    graph_manager = SolveGraphManager(solution_graph)
    graph_signature = graph_manager.signature(
        failed_method_fingerprints=[
            str(item.get("claim_fingerprint") or item.get("method_family") or "")
            for item in list(solve_state.get("failed_strategy_ledger", []) or [])
            if isinstance(item, dict)
        ]
    )
    plan_dict = plan_state_to_dict(plan)
    critic_accepted = bool(
        not critic_blocked
        and not fallback_used
        and critic_reviews
        and critic_reviews[-1].get("status") == "accept"
    )
    accepted_plan_dict = (
        plan_dict
        if critic_accepted
        else dict(solve_state.get("accepted_plan", {}) or {})
    )
    review_mode = str(
        (critic_reviews[-1] if critic_reviews else {}).get("review_mode")
        or "llm_critic"
    )
    critic_llm_enabled = bool(
        getattr(agent.config, "enable_plan_critic", False)
        and getattr(agent, "openai_plan_critic_llm", None) is not None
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
        plan_state=plan_dict,
        latest_plan=plan_dict,
        accepted_plan=accepted_plan_dict,
        active_plan=plan_dict,
        latest_plan_id=plan.plan_id,
        accepted_plan_id=(plan.plan_id if critic_accepted else str(solve_state.get("accepted_plan_id") or "")),
        active_plan_id=plan.plan_id,
        plan_version=plan.version,
        plan_status=("blocked" if critic_blocked else "fallback" if fallback_used else "success"),
        solution_graph=solution_graph,
        # ``graph_version`` belongs to the local State/Checkpoint protocol.
        # The mathematical Solve Graph has its own version under
        # ``solution_graph.version`` and must not reset the runtime version.
        graph_signature=graph_signature,
        graph_invariant_issues=graph_manager.validate(
            root_closed=bool(solve_state.get("root_obligation_closed"))
        ),
        current_step_id="",
        action_failure_streak=0,
        planning_diagnostics={
            "parse_ok": not bool(parse_error),
            "fallback_used": fallback_used,
            "parse_error": parse_error,
            "raw_response": raw_response,
            "attempts": planner_attempts,
            "critic_reviews": critic_reviews,
            "review_mode": review_mode,
            "critic_llm_enabled": critic_llm_enabled,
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
                    "review_mode": review_mode,
                    "critic_llm_enabled": critic_llm_enabled,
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
    solve_state = _solve_state(state)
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
    raw_step_ids = [
        str(item.get("id") or "").strip()
        for item in raw_steps
        if isinstance(item, dict)
    ]
    inherited_facts_by_step = _verified_fact_ids_by_step(solve_state, existing)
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
        inherited_dependency_fact_ids: list[str] = []
        if has_existing_plan:
            earlier_new_step_ids = set(raw_step_ids[: index - 1])
            retained_dependencies: list[str] = []
            for dependency in dependencies:
                inherited = inherited_facts_by_step.get(dependency, [])
                # A self/later dependency cannot refer to the new local DAG.
                # If the previous plan verified that Step, deterministically
                # bind its Fact instead of creating a false cycle.
                if inherited and dependency not in earlier_new_step_ids:
                    inherited_dependency_fact_ids.extend(inherited)
                else:
                    retained_dependencies.append(dependency)
            dependencies = retained_dependencies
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
        available_fact_ids = _fact_id_list(raw_step.get("available_fact_ids"))
        allowed_fact_ids = list(dict.fromkeys([
            *available_fact_ids,
            *_fact_id_list(raw_step.get("allowed_fact_ids")),
            *inherited_dependency_fact_ids,
        ]))
        available_fact_ids = list(dict.fromkeys([
            *available_fact_ids,
            *inherited_dependency_fact_ids,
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
        steps[step_id] = new_step

    _compile_final_step_contract(steps, solve_state)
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


def _parse_plan_payload(
    raw: str,
    *,
    problem: str = "",
    mode: str = "initial",
    max_steps: int = MAX_PLAN_STEPS,
) -> dict[str, Any]:
    # The planner is intentionally a text protocol. Do not ask the model for
    # JSON or silently accept a JSON-shaped answer as a second contract.
    parsed = parse_step_plan(raw, mode=mode, problem=problem)
    if not parsed.parse_ok or not parsed.steps:
        raise ValueError(f"planner returned an invalid plan protocol: {parsed.parse_error}")
    effective_max_steps = max(1, int(max_steps))
    if len(parsed.steps) > effective_max_steps:
        raise ValueError(
            f"planner returned {len(parsed.steps)} steps; maximum is {effective_max_steps}"
        )
    quality_warnings = list(parsed.quality_warnings)
    if mode == "replan":
        # Replan dependencies may intentionally reference a verified Step in
        # the previous plan. ``build_plan_state`` resolves those references
        # to Fact IDs and then validates the new local DAG.
        quality_warnings = [
            warning
            for warning in quality_warnings
            if not str(warning).startswith(
                ("invalid_dependency:", "dependency_not_earlier:")
            )
        ]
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
        "planner_quality_warnings": quality_warnings,
    }


def _critic_repair_step_ids(
    review: dict[str, Any],
    payload: dict[str, Any],
) -> list[str]:
    """Extract only the steps the Critic authorized for local modification."""

    known = {
        str(item.get("id") or "")
        for item in list(payload.get("steps", []) or [])
        if isinstance(item, dict)
    }
    ids: list[str] = []
    for issue in list(review.get("issue_objects", []) or []):
        if not isinstance(issue, dict):
            continue
        step_id = str(issue.get("step_id") or "").strip()
        if step_id in known:
            ids.append(step_id)
        scope = str(issue.get("repair_scope") or "").strip()
        if scope.startswith("suffix_from="):
            start = _step_number(scope.split("=", 1)[1])
            ids.extend(step_id for step_id in known if _step_number(step_id) >= start)
    if not ids:
        scope = str(review.get("repair_scope") or "").strip()
        if scope in known:
            ids.append(scope)
    return sorted(set(ids), key=_step_number)


def _merge_local_plan_repair(
    base_payload: dict[str, Any],
    patch_payload: dict[str, Any],
    repair_step_ids: list[str],
) -> dict[str, Any]:
    """Apply a Planner patch without allowing unaffected steps to drift."""

    base_steps = [
        dict(item)
        for item in list(base_payload.get("steps", []) or [])
        if isinstance(item, dict)
    ]
    patch_by_id = {
        str(item.get("id") or ""): dict(item)
        for item in list(patch_payload.get("steps", []) or [])
        if isinstance(item, dict)
    }
    missing = [step_id for step_id in repair_step_ids if step_id not in patch_by_id]
    if missing:
        raise ValueError(
            "local plan repair omitted required steps: " + ", ".join(missing)
        )
    allowed = set(repair_step_ids)
    base_ids = {str(item.get("id") or "") for item in base_steps}
    merged_steps = [
        patch_by_id.get(str(item.get("id") or ""), item)
        if str(item.get("id") or "") in allowed
        else item
        for item in base_steps
    ]
    # A malformed first draft may omit later steps entirely. In that case the
    # repair response may restore missing IDs, but it still cannot alter any
    # existing unaffected step.
    merged_steps.extend(
        patch_by_id[step_id]
        for step_id in sorted(patch_by_id, key=_step_number)
        if step_id not in base_ids
    )
    merged = dict(base_payload)
    merged["steps"] = merged_steps
    merged["planner_quality_warnings"] = [
        warning
        for warning in list(patch_payload.get("planner_quality_warnings", []) or [])
        if not str(warning).startswith(("invalid_dependency:", "dependency_not_earlier:"))
    ]
    return merged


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
                "input": _fallback_step_input(state),
                "expected_output": "a complete mathematical solution artifact",
                "dependencies": [],
                "success_criteria": ["produce a complete, non-empty mathematical conclusion"],
                "method_hints": [],
            }
        ],
    }


def _fallback_step_input(state: dict[str, Any]) -> str:
    """Keep fallback solving self-contained without trusting extraction alone."""

    solve_state = _solve_state(state)
    parsed = solve_state.get("parsed", {}) or {}
    if not isinstance(parsed, dict):
        parsed = {}
    original = str(state.get("problem") or solve_state.get("problem") or "").strip()
    conditions = (
        _string_list(solve_state.get("hard_constraints"))
        or _string_list(parsed.get("hard_constraints"))
        or _string_list(parsed.get("conditions"))
    )[:24]
    summary_parts = []
    if conditions:
        summary_parts.append("Constraints: " + "; ".join(conditions))
    target = str(parsed.get("target") or "").strip()
    if target:
        summary_parts.append("Target: " + target)
    answer_type = str(parsed.get("answer_type") or "").strip()
    if answer_type:
        summary_parts.append("Answer type: " + answer_type)
    summary = " | ".join(summary_parts)
    if original and summary:
        return f"Original problem: {original}\nParsed boundary: {summary}"
    return original or summary or "Solve the current target from its stated conditions."


def _review_candidate_plan(
    agent: Any,
    state: dict[str, Any],
    payload: dict[str, Any],
    *,
    recheck_issues: list[dict[str, Any]] | None = None,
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
    critic_failures = [
        item
        for item in list(solve_state.get("failed_strategy_ledger", []) or [])
        if isinstance(item, dict)
        and bool(item.get("forbidden_until_replanned"))
        and str(item.get("counterexample") or "").strip()
    ]
    prompt = build_plan_critic_prompt(
        problem=str(state.get("problem") or solve_state.get("problem") or ""),
        candidate_plan=payload,
        verified_facts=solve_state.get("fact_ledger", {}),
        verified_artifacts=plan_state_to_dict(
            plan_state_from_dict(solve_state.get("plan_state"))
        ).get("artifacts", {}),
        failures=critic_failures,
        recheck_issues=recheck_issues,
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
        initial_raw_response = str(response_content or "")
        if bool(getattr(response, "was_truncated", False)):
            initial_raw_response = ""
        review = parse_plan_critic_response(initial_raw_response)
        protocol_repair_attempted = False
        if not review.parse_ok:
            protocol_repair_attempted = True
            repair_response = critic_llm(
                _critic_protocol_repair_prompt(
                    prompt,
                    initial_raw_response,
                    review.parse_error,
                ),
                temperature=0.0,
                max_tokens=min(
                    512,
                    int(getattr(agent.config, "plan_critic_max_tokens", 2048)),
                ),
                thinking_mode=False,
            )
            repair_content = getattr(repair_response, "content", "")
            if isinstance(repair_response, dict):
                repair_content = repair_response.get("content", repair_content)
            repair_text = str(repair_content or "")
            if bool(getattr(repair_response, "was_truncated", False)):
                repair_text = ""
            review = parse_plan_critic_response(repair_text)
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
            "protocol_repair_attempted": bool(
                locals().get("protocol_repair_attempted", False)
            ),
        }
    if not review.parse_ok:
        return {
            "status": "deferred",
            "issues": [],
            "issue_objects": [],
            "discarded_issue_objects": [],
            "parse_ok": False,
            "parse_error": review.parse_error,
            "raw_response": review.raw_response,
            "initial_raw_response": initial_raw_response,
            "repair_scope": "",
            "recheck": bool(recheck_issues),
            "skipped": False,
            "protocol_repair_attempted": protocol_repair_attempted,
        }
    issue_objects = [issue.to_dict() for issue in review.issue_objects]
    supported_issue_objects = _supported_critic_issues(
        payload,
        issue_objects,
        verified_facts=solve_state.get("fact_ledger", {}),
        failures=critic_failures,
    )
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
    blocking_codes = {
        str(item.get("code") or "").upper()
        for item in supported_issue_objects
        if bool(item.get("blocks_execution", True))
    }
    hard_reject = bool(blocking_codes.intersection(HARD_REJECT_CODES))
    if hard_reject:
        status = "reject"
    if status == "reject" and not hard_reject:
        # Critic has no absolute mathematical veto. Non-fatal concerns are a
        # local repair request, or a warning when the plan remains executable.
        status = "repair" if supported_issue_objects else "accept"
    if status in {"repair", "reject"} and supported_issue_objects:
        nonblocking_only = all(
            not bool(item.get("blocks_execution", True))
            for item in supported_issue_objects
        )
        if nonblocking_only:
            status = "accept"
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
        "recheck": bool(recheck_issues),
        "skipped": False,
        "protocol_repair_attempted": protocol_repair_attempted,
    }


def _critic_protocol_repair_prompt(
    original_prompt: str,
    raw_response: str,
    parse_error: str,
) -> str:
    """Request one bounded Critic protocol repair without changing the plan."""

    return (
        "Your previous Plan Critic response could not be parsed. Repair only "
        "the response protocol; do not modify the candidate plan, solve the "
        "problem, or add a new critique. Return exactly the required "
        "PLAN_CRITIC_STATUS and PLAN_CRITIC_ISSUES marker blocks.\n"
        f"Parse error: {parse_error}\n"
        f"Original review request:\n{original_prompt}\n"
        f"Previous response:\n{raw_response}"
    )


def _supported_critic_issues(
    payload: dict[str, Any],
    issues: list[dict[str, Any]],
    *,
    verified_facts: Any = None,
    failures: Any = None,
) -> list[dict[str, Any]]:
    """Keep only Critic findings supported by the supplied plan state."""

    steps = {
        str(step.get("id") or step.get("step_id") or ""): step
        for step in list(payload.get("steps", []) or [])
        if isinstance(step, dict)
    }
    fact_items = verified_facts if isinstance(verified_facts, dict) else {}
    active_fact_ids = {
        str(raw.get("fact_id") or fallback_id)
        for fallback_id, raw in fact_items.items()
        if isinstance(raw, dict)
        and str(raw.get("status") or "verified").casefold() == "verified"
        and bool(raw.get("active", True))
    }
    deterministic_warning_codes = {
        normalize_plan_issue_code(
            str(warning).split(":", 2)[1]
            if str(warning).count(":") >= 2 else str(warning)
        )
        for warning in list(payload.get("planner_quality_warnings", []) or [])
    }
    failure_items = [
        item for item in list(failures or []) if isinstance(item, dict)
    ]
    issues = _promote_global_irrelevance(steps, issues)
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
            if any(
                re.search(
                    rf"(?<![A-Za-z0-9_.-]){re.escape(fact_id.casefold())}(?![A-Za-z0-9_.-])",
                    text,
                )
                for fact_id in active_fact_ids
            ):
                continue
            if dependencies and all(
                dependency.casefold() in input_text
                or dependency.casefold().replace("_", " ") in input_text
                for dependency in dependencies
            ):
                continue
        code = str(issue.get("code") or "").upper()
        evidence_text = " ".join(
            str(issue.get(key) or "")
            for key in (
                "concrete_issue",
                "test_or_counterexample",
                "minimal_repair",
            )
        ).casefold()
        if code == "CONFLICT_WITH_FACT":
            cited_fact = any(
                re.search(rf"(?<![A-Za-z0-9_.-]){re.escape(fact_id.casefold())}(?![A-Za-z0-9_.-])", evidence_text)
                for fact_id in active_fact_ids
            )
            if not cited_fact:
                continue
        if code == "FAILED_STRATEGY_REPLAY":
            matching_failure = any(
                _critic_failure_matches_step(failure, evidence_text, step)
                for failure in failure_items
            )
            if not matching_failure:
                continue
        if (
            code == "ROOT_COVERAGE_GAP"
            and code not in deterministic_warning_codes
            and str(issue.get("deterministic_support") or "") != "global_irrelevance"
        ):
            continue
        if code == "COUNTEREXAMPLE_FOUND":
            recorded_counterexample = any(
                str(failure.get("counterexample") or "").strip()
                and str(failure.get("counterexample") or "").casefold() in evidence_text
                for failure in failure_items
            )
            if not recorded_counterexample:
                continue
        supported.append(issue)
    return supported


def _promote_global_irrelevance(
    steps: dict[str, dict[str, Any]],
    issues: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Treat an entirely unrelated plan as a supported root coverage failure."""

    markers = (
        "unrelated to the original problem",
        "not related to the original problem",
        "does not address the original problem",
        "addresses a different problem",
        "与原题无关",
        "没有回答原题",
    )
    invalid_by_step = {
        str(issue.get("step_id") or ""): issue
        for issue in issues
        if str(issue.get("code") or "").upper() == "INVALID_GOAL"
        and any(
            marker in str(issue.get("concrete_issue") or "").casefold()
            for marker in markers
        )
    }
    if not steps or not set(steps).issubset(invalid_by_step):
        return issues

    promoted: list[dict[str, Any]] = []
    for issue in issues:
        step_id = str(issue.get("step_id") or "")
        if step_id not in invalid_by_step:
            promoted.append(issue)
            continue
        promoted.append(
            {
                **issue,
                "code": "ROOT_COVERAGE_GAP",
                "severity": "fatal",
                "repair_scope": "plan",
                "blocks_execution": True,
                "deterministic_support": "global_irrelevance",
            }
        )
    return promoted


def _critic_failure_matches_step(
    failure: dict[str, Any],
    evidence_text: str,
    step: dict[str, Any] | None,
) -> bool:
    """Require the cited failed method to also occur in the candidate step."""

    if (
        not bool(failure.get("forbidden_until_replanned"))
        or not str(failure.get("counterexample") or "").strip()
    ):
        return False
    identifiers = [
        str(failure.get(key) or "").strip().casefold()
        for key in (
            "method_fingerprint",
            "method_family",
            "method",
        )
    ]
    identifiers = [item for item in identifiers if len(item) >= 3]
    if not identifiers or not isinstance(step, dict):
        return False
    step_text = " ".join(
        str(step.get(key) or "")
        for key in (
            "goal",
            "input",
            "method_hints",
            "method_hypotheses",
            "success_criteria",
        )
    ).casefold()
    return any(
        identifier in evidence_text and identifier in step_text
        for identifier in identifiers
    )


def _planner_context_payload(context: dict[str, Any]) -> dict[str, Any]:
    original = context.get("Q_original", {}) if isinstance(context, dict) else {}
    parsed = original.get("parsed", {}) if isinstance(original, dict) else {}
    parsed = parsed if isinstance(parsed, dict) else {}
    route = context.get("S_route", {}) if isinstance(context, dict) else {}
    skill = context.get("S_skill", {}) if isinstance(context, dict) else {}
    skill = skill if isinstance(skill, dict) else {}
    failures = context.get("F_failures", []) if isinstance(context, dict) else []
    failed_methods = context.get("F_failed_strategy_ledger", []) if isinstance(context, dict) else []
    return {
        "problem": original.get("problem", ""),
        "problem_type": parsed.get("problem_type", ""),
        "subfield_candidates": list(parsed.get("subfield_candidates", []) or []),
        "variables": list(parsed.get("variables", []) or []),
        "conditions": list(parsed.get("conditions", []) or []),
        "hard_constraints": list(
            parsed.get("hard_constraints", [])
            or original.get("hard_constraints", [])
            or []
        ),
        "final_target": parsed.get("target", ""),
        "subject": route.get("subject", ""),
        "subfield": route.get("subfield", ""),
        "root_requirements": (
            original.get("root_goal_spec", {}).get("required_obligations", [])
            if isinstance(original.get("root_goal_spec", {}), dict)
            else []
        ) or original.get("hard_constraints", []),
        "verified_facts": context.get("K_verified_facts", []),
        "failed_methods": [
            item for item in list(failed_methods or [])[-12:]
            if isinstance(item, dict)
        ],
        "recent_failures": [
            item for item in list(failures or [])[-8:]
            if isinstance(item, dict)
        ],
        "available_capabilities": list(
            route.get("tools", []) or route.get("active_tools", []) or []
        ),
        "skill_guidance": {
            "skill_name": skill.get("skill_name") or route.get("skill_name", ""),
            "reference_files": list(skill.get("reference_files", []) or route.get("reference_files", []) or []),
            "reference_text": str(skill.get("reference_text") or "")[:7000],
        },
    }


def _planner_prompt(
    context: dict[str, Any],
    *,
    max_steps: int = MAX_PLAN_STEPS,
) -> str:
    compact_context = _planner_context_payload(context)
    effective_max_steps = max(1, int(max_steps))
    return (
        "Create a staged plan with an executable route for the problem using the "
        "Step N line protocol defined in the system instruction. "
        "Use only the supplied problem, root requirements, active verified facts, "
        "failed methods, and available capabilities. Do not use hidden history. "
        "Give the Solver enough mathematical direction to make progress. Concrete "
        "candidate formulas, lemmas, constructions, and methods are allowed, but "
        "treat them as hypotheses to verify rather than established facts. "
        "Make every Step INPUT self-contained and usable, and distinguish verified "
        "facts from candidates. "
        "Plan progressively: intermediate Steps establish reusable results, while "
        "the final Step must be the supplied final_target itself and must use the "
        "required predecessor results to produce the complete mathematical answer. "
        "The final Step must depend on all earlier required Steps and put all root "
        "requirements in CLOSURE_TARGETS. No later Integrator or Formatter will solve "
        "missing mathematics. "
        "Do not output JSON or add prose outside the Step lines. "
        "Treat F_failed_strategy_ledger as a prohibition list: do not repeat a "
        "method family marked forbidden_until_replanned=true. A counterexample "
        "is control feedback, not a premise and not a replacement solution. "
        f"Use between 1 and {effective_max_steps} useful Step N lines. Choose the "
        "number and granularity that make the route easiest to execute; do not add "
        "ceremonial restatement or redundant verification steps. "
        "Write one Step N line containing GOAL, INPUT, EXPECTED_OUTPUT, "
        "SUCCESS_CRITERIA, DEPENDENCIES, TASK_TYPE, OUTPUT_SCHEMA, RISK_TAGS, "
        "CLOSURE_TARGETS, "
        "and optional METHOD_HINTS. "
        "For proof-like problems, optionally include GOAL_CLAIM, OBLIGATION_TYPE, "
        "LOCAL_ASSUMPTIONS, AVAILABLE_FACT_IDS, and BRANCH_ID; these describe "
        "scope and may include clearly labelled candidate claims. "
        "Use ALLOWED_FACT_IDS for the exact active verified Fact Ledger entries, "
        "ROOT_OBLIGATION_ID to connect the local task to its top-level obligation, "
        "and VERIFIER_PROFILE to describe the appropriate checking mode. "
        "EXPECTED_OUTPUT and METHOD_HINTS may describe a candidate target, but only "
        "execution may promote it to a Working or Verified Fact.\n"
        f"\nPlanner input:\n{json.dumps(compact_context, ensure_ascii=False, default=str)}"
    )


def _planner_retry_prompt(
    error: str,
    *,
    repair_scope: str = "",
    candidate_payload: dict[str, Any] | None = None,
    repair_step_ids: list[str] | None = None,
    issue_objects: list[dict[str, Any]] | None = None,
    planner_context: dict[str, Any] | None = None,
    max_steps: int = MAX_PLAN_STEPS,
) -> str:
    authoritative_context = json.dumps(
        planner_context or {},
        ensure_ascii=False,
        default=str,
    )
    context_suffix = (
        "\nAuthoritative planner input (use this problem; do not infer a task "
        "from the rejection text):\n"
        f"{authoritative_context}"
    )
    repair_ids = list(dict.fromkeys(
        str(item) for item in (repair_step_ids or []) if str(item).strip()
    ))
    if repair_ids:
        target_steps = [
            item
            for item in list((candidate_payload or {}).get("steps", []) or [])
            if isinstance(item, dict)
            and str(item.get("id") or "") in set(repair_ids)
        ]
        return (
            "The independent Critic requested a local repair. Return only the "
            "modified Step N lines for these exact step IDs: "
            f"{', '.join(repair_ids)}. Do not return unchanged steps, a full plan, "
            "a solution, or an explanation. Generate a new complete plan from "
            "Step 1 is not permitted for this local repair. Preserve all steps "
            "outside this set. "
            "Remove only the identified planning defect and keep the task local.\n"
            f"Critic issues:\n{json.dumps(issue_objects or [], ensure_ascii=False, default=str)}\n"
            f"Original target contracts:\n{json.dumps(target_steps, ensure_ascii=False, default=str)}\n"
            f"Frozen unaffected contracts:\n{json.dumps((candidate_payload or {}).get('steps', []), ensure_ascii=False, default=str)}\n"
            f"Protocol or contract error, if any: {str(error or 'none')}\n"
            f"Required correction: {planner_quality_feedback(error)}"
            f"{context_suffix}"
        )
    base = (
        "The previous complete plan was rejected for a hard planning defect. "
        "Generate one materially different complete plan from Step 1. Do not "
        "patch or explain the old plan. Replace the affected route or dependency "
        "structure while preserving only verified facts. "
        "Prefer 2 to 4 effective steps, but use as many as needed up to "
        f"{max(1, int(max_steps))} rather than omitting a required obligation. "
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
    return base + context_suffix


def _step_number(value: Any) -> int:
    match = re.search(r"(\d+)$", str(value or ""))
    return int(match.group(1)) if match else 10**9


def _compile_final_step_contract(
    steps: dict[str, StepState],
    solve_state: dict[str, Any],
) -> None:
    """Bind the final planned Step to the extracted root target.

    The planner chooses the mathematical route. The harness makes its final-step
    responsibility explicit and deterministic: every earlier required Step is a
    dependency, every required root obligation is a closure target, and the
    extracted target becomes the final Step's only main problem.
    """

    if not steps:
        return
    ordered = sorted(steps.values(), key=lambda item: _step_number(item.step_id))
    final_step = ordered[-1]
    predecessor_ids = [
        item.step_id for item in ordered[:-1] if bool(item.required)
    ]
    final_step.dependencies = list(dict.fromkeys([
        *final_step.dependencies,
        *predecessor_ids,
    ]))

    obligation_ids = _required_root_obligation_ids(solve_state)
    final_step.closure_targets = list(dict.fromkeys([
        *final_step.closure_targets,
        *obligation_ids,
    ]))
    if obligation_ids and final_step.root_obligation_id not in set(obligation_ids):
        final_step.root_obligation_id = obligation_ids[-1]

    parsed = solve_state.get("parsed", {})
    parsed = parsed if isinstance(parsed, dict) else {}
    target = str(parsed.get("target") or "").strip()
    if target and target.casefold() not in {"unknown", "none"}:
        prior_goal = str(final_step.goal or "").strip()
        if prior_goal and prior_goal.casefold() != target.casefold():
            detail = f"Planner route detail for the final target: {prior_goal}"
            if detail.casefold() not in final_step.input.casefold():
                final_step.input = f"{final_step.input.rstrip()} {detail}.".strip()
        final_step.goal = target
        final_step.goal_claim = target

    if final_step.task_type == "unknown":
        final_step.task_type = _final_task_type(parsed.get("answer_type"))
    final_step.expected_output = _append_contract_text(
        final_step.expected_output,
        "a complete mathematical answer to the final target",
    )
    final_step.success_criteria = list(dict.fromkeys([
        *final_step.success_criteria,
        "Directly answer the final Step goal using the required predecessor results.",
        "Cover every required root obligation without leaving mathematics for the formatter.",
    ]))
    final_step.risk_tags = list(dict.fromkeys([
        *final_step.risk_tags,
        "final_root_closure",
    ]))


def _required_root_obligation_ids(solve_state: dict[str, Any]) -> list[str]:
    obligations = solve_state.get("root_obligations", []) or []
    result = [
        str(item.get("obligation_id") or item.get("id") or "").strip()
        for item in obligations
        if isinstance(item, dict) and bool(item.get("required", True))
    ]
    return list(dict.fromkeys(item for item in result if item)) or ["root_1"]


def _final_task_type(answer_type: Any) -> str:
    normalized = str(answer_type or "").strip().lower()
    return {
        "proof": "prove",
        "construction": "construct",
        "counterexample": "counterexample",
        "bound": "bound",
        "classification_or_points": "classify",
    }.get(normalized, "compute")


def _append_contract_text(existing: str, required: str) -> str:
    text = str(existing or "").strip()
    if required.casefold() in text.casefold():
        return text
    return f"{text}; {required}" if text else required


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
            "protocol_error",
            "critic_markers_missing",
            "critic_status_invalid",
            "critic_rejection_without_issue",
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


def _verified_fact_ids_by_step(
    solve_state: dict[str, Any],
    existing: PlanState,
) -> dict[str, list[str]]:
    """Index durable Facts from the verified prefix by their source Step."""

    result: dict[str, list[str]] = {}
    facts = solve_state.get("fact_ledger", {}) or {}
    if isinstance(facts, dict):
        for fact_id, fact in facts.items():
            if not isinstance(fact, dict):
                continue
            if str(fact.get("status") or "").lower() != "verified":
                continue
            if not bool(fact.get("active", True)):
                continue
            step_id = str(fact.get("step_id") or fact.get("source_step") or "").strip()
            if step_id:
                result.setdefault(step_id, []).append(str(fact_id))
    for step_id, step in existing.steps.items():
        artifact_id = str(step.current_verified_artifact_id or "").strip()
        if artifact_id and artifact_id in _verified_fact_ids(solve_state):
            result.setdefault(str(step_id), []).append(artifact_id)
    return {
        step_id: list(dict.fromkeys(fact_ids))
        for step_id, fact_ids in result.items()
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
        if re.sub(r"\s+", "", item) in {"[]", "{}", "()"}:
            return []
        return [item] if item else []
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(str(item).strip() for item in value if str(item).strip()))


def _fact_id_list(value: Any) -> list[str]:
    """Normalize Fact references without turning empty collection markers into IDs."""

    values = _string_list(value)
    return list(dict.fromkeys(
        item
        for item in values
        if re.sub(r"\s+", "", item).casefold() not in {
            "[]", "{}", "()", "none", "null", "n/a", "-"
        }
    ))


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
