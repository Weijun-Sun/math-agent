"""分阶段数学求解的规划节点。"""

from __future__ import annotations

import json
import re
from typing import Any

from math_agent.agent_algorithms.nodes.plan_models import (
    PlanState,
    StepState,
    StrategyState,
    plan_state_from_dict,
    plan_state_to_dict,
)
from math_agent.agent_algorithms.nodes.plan_step_planner import (
    parse_step_plan,
    plan_fingerprint,
    planner_quality_feedback,
    validate_plan_contract,
)
from math_agent.agent_algorithms.nodes.plan_critic import (
    ADVISORY_CODES,
    HARD_REJECT_CODES,
    build_plan_critic_prompt,
    normalize_plan_issue_code,
    parse_plan_critic_response,
)
from math_agent.agent_algorithms.solve_graph import SolveGraphManager

from . import reason_progress_context as progress_context
from ..state import NodeResult, merge_solve_state


# 规划器应优先采用短视野，但不能仅因问题需要更多阶段就丢弃相关且可执行的计划。
MAX_PLAN_STEPS = 8


def plan_node(agent: Any, state: dict[str, Any]) -> NodeResult:
    """生成、校验并提交一个分阶段求解计划。"""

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
        planner_llm = getattr(agent, "intern_planner_llm", None)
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
                    # 规划请求和修复请求属于独立会话。修复提示词只携带冻结的计划契约和
                    # 局部审查问题，绝不携带隐藏模型历史。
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
                    # 覆盖优先的规划关卡：可解析且至少含一个非空步骤的候选计划即可执行。
                    # 质量警告仅用于诊断，不能触发修复。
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
                # 确定性契约检查对规划器越权具有最终裁决权。LLM 审查器仍能看到完整候选计划
                # 并补充语义问题，但不能批准已经泄露结果、锁定方法或义务过大的步骤。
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
                    # 审查器协议或运行时故障并不是反对候选计划的数学证据。可以暂时执行结构有效的
                    # 首个计划；若已有获准计划，则恢复最近一次获准计划。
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
        # 失败的请求或修复不能抹除已经获准的计划。这是计划库回滚，不是数学重新规划。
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
                "parse_error": parse_error,
                "error_category": _classify_planning_error(parse_error),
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
                    "error_category": _classify_planning_error(parse_error),
                    "parse_error": parse_error,
                },
            }],
        }
    if payload is None and critic_blocked:
        # 不要把独立审查器拒绝的计划变成单步回退，否则会执行审查器本应阻止的计划级缺陷。
        # 已验证事实继续留在独立账本中，工作流可以使用直接推理路径。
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
    else:
        if payload is None:  # 协议重试耗尽，或未配置规划器。
            parse_error = parse_error or "planner_payload_missing"
            plan = _blocked_plan_state(
                state,
                previous_plan,
                reason=parse_error,
            )
            critic_blocked = True
        else:
            try:
                plan = build_plan_state(
                    payload,
                    state=state,
                )
            except ValueError as exc:
                parse_error = parse_error or str(exc)
                plan = _blocked_plan_state(
                    state,
                    previous_plan,
                    reason=parse_error,
                )
                critic_blocked = True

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
        status=("blocked" if critic_blocked else "active"),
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
        and getattr(agent, "intern_plan_critic_llm", None) is not None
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
        plan_status=("blocked" if critic_blocked else "success"),
        solution_graph=solution_graph,
        # ``graph_version`` 属于本地状态/检查点协议。数学求解图在
        # ``solution_graph.version`` 中维护自身版本，不得重置运行时版本。
        graph_signature=graph_signature,
        graph_invariant_issues=graph_manager.validate(
            root_closed=bool(solve_state.get("root_obligation_closed"))
        ),
        current_step_id="",
        action_failure_streak=0,
        planning_diagnostics={
            "parse_ok": not bool(parse_error),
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
    """每道题都在数学执行前进入分阶段规划器。"""

    return True


def build_plan_state(
    payload: dict[str, Any],
    *,
    state: dict[str, Any],
) -> PlanState:
    """校验模型载荷并将其转换为带类型的 PlanState。"""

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
                # 自依赖或后序依赖不能指向新的局部有向无环图。若前一计划已经验证该步骤，
                # 则确定性绑定其事实，而不是制造伪循环。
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
        strategy_name = "unspecified"
    strategy_status = "active"
    if has_existing_plan and existing.failure_events and strategy_name == existing.strategy.name:
        strategy_status = "replanned"

    return PlanState(
        version=version,
        plan_id=plan_id,
        parent_plan_id=parent_plan_id,
        created_from="replan" if has_existing_plan else "initial",
        creation_reason=creation_reason,
        status="active",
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
            recovery_hints=_string_list(strategy_payload.get("recovery_hints"))[:8],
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
    # 规划器刻意采用文本协议。不要要求模型输出 JSON，也不要静默接受 JSON 形态答案作为第二契约。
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
        # 重新规划的依赖可以有意引用前一计划中已验证的步骤。``build_plan_state`` 会将这些
        # 引用解析为事实标识，再校验新的局部有向无环图。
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
    """只抽取审查器允许局部修改的步骤。"""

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
    """应用规划器补丁，同时不允许未受影响的步骤发生漂移。"""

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
    # 格式错误的初稿可能完全遗漏后续步骤。此时修复响应可以恢复缺失标识，
    # 但仍不能改变任何现有且未受影响的步骤。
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


def _blocked_plan_state(
    state: dict[str, Any],
    previous_plan: PlanState,
    *,
    reason: str,
) -> PlanState:
    solve_state = _solve_state(state)
    version = max(1, int(previous_plan.version or 0) + 1)
    return PlanState(
        version=version,
        plan_id=f"plan_v{version}",
        parent_plan_id=previous_plan.plan_id
        or (f"plan_v{previous_plan.version}" if previous_plan.version else ""),
        created_from="planner_error",
        creation_reason=str(reason or "planner_failed").strip(),
        status="blocked",
        global_goal=str(
            previous_plan.global_goal
            or state.get("problem")
            or solve_state.get("problem")
            or ""
        ).strip(),
        strategy=StrategyState(name="planner_blocked", status="blocked"),
        artifacts={
            artifact_id: artifact
            for artifact_id, artifact in previous_plan.artifacts.items()
            if artifact.status == "verified"
        },
        failure_events=list(previous_plan.failure_events),
        replan_count=previous_plan.replan_count + 1,
    )


def _review_candidate_plan(
    agent: Any,
    state: dict[str, Any],
    payload: dict[str, Any],
    *,
    recheck_issues: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    critic_llm = getattr(agent, "intern_plan_critic_llm", None)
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
        # 审查器没有绝对数学否决权。非致命问题应形成局部修复请求；若计划仍可执行，则形成警告。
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
    """请求一次有界的审查协议修复，不修改计划内容。"""

    return (
        "上一次计划审查响应无法解析。只能修复响应协议，不得修改候选计划、求解题目或新增审查意见。"
        "严格返回要求的 PLAN_CRITIC_STATUS 和 PLAN_CRITIC_ISSUES 标记块。\n"
        f"解析错误：{parse_error}\n"
        f"原始审查请求：\n{original_prompt}\n"
        f"上一次响应：\n{raw_response}"
    )


def _supported_critic_issues(
    payload: dict[str, Any],
    issues: list[dict[str, Any]],
    *,
    verified_facts: Any = None,
    failures: Any = None,
) -> list[dict[str, Any]]:
    """只保留由给定计划状态支持的审查发现。"""

    steps = {
        str(step.get("id") or step.get("step_id") or ""): step
        for step in list(payload.get("steps", []) or [])
        if isinstance(step, dict)
    }
    fact_items = verified_facts if isinstance(verified_facts, dict) else {}
    active_fact_ids = {
        str(raw.get("fact_id") or generated_id)
        for generated_id, raw in fact_items.items()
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
    """将完全无关的计划视为有依据的根目标覆盖失败。"""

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
    """要求所引用的失败方法也确实出现在候选步骤中。"""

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
        "subject": parsed.get("subject", ""),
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
        "按照系统指令定义的 Step N 行协议，为题目建立一条可执行的分阶段计划。"
        "只能使用给定题目、根要求、当前已验证事实、失败方法和可用能力，不得利用隐藏历史。"
        "计划必须给下游求解器足够的数学方向；可以提出具体候选公式、引理、构造和方法，但只能把它们"
        "视为待验证假设，不得当作既定事实。每个 Step 的 INPUT 必须自包含且可用，并明确区分已验证事实"
        "和候选内容。采用渐进计划：中间步骤建立可复用结果，最后一个 Step 必须直接对应给定的 "
        "final_target，并使用必需的前置结果产出完整数学答案。最后一步必须依赖所有更早的必需步骤，"
        "并把全部根要求写入 CLOSURE_TARGETS；后续整合器和整理器不会补做缺失数学内容。"
        "不得输出 JSON，也不得在 Step 行之外添加正文。把 F_failed_strategy_ledger 当作禁止列表："
        "不得重复 forbidden_until_replanned=true 的方法族。反例属于控制反馈，不是前提，也不是替代解答。"
        f"输出 1 至 {effective_max_steps} 条有用的 Step N 行。选择最便于执行的步骤数量和粒度，"
        "不得添加仪式化复述或重复验证步骤。每条 Step N 行包含 GOAL、INPUT、EXPECTED_OUTPUT、"
        "SUCCESS_CRITERIA、DEPENDENCIES、TASK_TYPE、OUTPUT_SCHEMA、RISK_TAGS、CLOSURE_TARGETS，"
        "并可选包含 METHOD_HINTS。证明类问题还可选包含 GOAL_CLAIM、OBLIGATION_TYPE、LOCAL_ASSUMPTIONS、"
        "AVAILABLE_FACT_IDS 和 BRANCH_ID；这些字段用于描述作用域，可包含明确标注的候选命题。"
        "ALLOWED_FACT_IDS 只能填写当前已验证事实账本中的准确条目；ROOT_OBLIGATION_ID 用于连接局部任务"
        "与顶层义务；VERIFIER_PROFILE 用于说明合适的检查方式。EXPECTED_OUTPUT 和 METHOD_HINTS 可以描述"
        "候选目标，但只有执行阶段才能把它提升为工作事实或已验证事实。\n"
        f"\n规划器输入：\n{json.dumps(compact_context, ensure_ascii=False, default=str)}"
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
        "\n权威规划输入（必须求解这里给出的题目，不得根据拒绝文本推测任务）：\n"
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
            "独立审查器要求局部修复。只能返回以下准确步骤编号对应的已修改 Step N 行："
            f"{', '.join(repair_ids)}。不得返回未修改步骤、完整计划、解答或解释。"
            "本次局部修复不允许从 Step 1 重新生成完整计划；必须保留集合之外的全部步骤。"
            "只消除指出的规划缺陷，并保持任务局部。\n"
            f"审查问题：\n{json.dumps(issue_objects or [], ensure_ascii=False, default=str)}\n"
            f"原始目标契约：\n{json.dumps(target_steps, ensure_ascii=False, default=str)}\n"
            f"冻结且不受影响的契约：\n{json.dumps((candidate_payload or {}).get('steps', []), ensure_ascii=False, default=str)}\n"
            f"协议或契约错误（如有）：{str(error or 'none')}\n"
            f"必须完成的修正：{planner_quality_feedback(error)}"
            f"{context_suffix}"
        )
    base = (
        "上一个完整计划因严重规划缺陷被拒绝。请从 Step 1 开始生成一份路线实质不同的完整计划，"
        "不要修补或解释旧计划。只保留已验证事实，并替换受影响的路线或依赖结构。"
        "优先采用 2 至 4 个有效步骤；若完整覆盖义务需要更多步骤，可以增加，但最多为 "
        f"{max(1, int(max_steps))} 个，不得遗漏必需要求。"
        f"拒绝原因：{str(error or '规划器输出无效')}。"
        f"必须完成的修正：{planner_quality_feedback(error)}"
    )
    if "plan_critic_reject" in str(error).casefold():
        base += (
            " 上一条路线不可用。必须替换受影响的方法族或依赖结构；只改措辞而不实质改变路线，"
            "不算有效修复。"
        )
    elif "plan_critic_repair" in str(error).casefold():
        base += (
            " 保持所有不受影响的步骤不变，只应用审查器要求的最小修改。"
        )
    return base + context_suffix


def _step_number(value: Any) -> int:
    match = re.search(r"(\d+)$", str(value or ""))
    return int(match.group(1)) if match else 10**9


def _compile_final_step_contract(
    steps: dict[str, StepState],
    solve_state: dict[str, Any],
) -> None:
    """将最终规划步骤绑定到抽取出的根目标。

    规划器负责选择数学路线，执行框架则以明确且确定的方式规定最终步骤责任：此前每个
    必需步骤都是依赖项，每个必需根义务都是闭合目标，而抽取出的目标成为最终步骤唯一的
    主问题。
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
            detail = f"规划器为最终目标给出的路线细节：{prior_goal}"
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
        "使用必需的前置步骤结果，直接回答最后一个 Step 的目标。",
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
        "证明": "prove",
        "构造": "construct",
        "反例": "counterexample",
        "界": "bound",
        "分类或点": "classify",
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


def _classify_planning_error(error: str) -> str:
    """不导入具体接口客户端，对规划器故障进行分类。"""

    text = str(error or "").lower()
    if any(token in text for token in ("-20048", "request too frequent", "rate limit", "ratelimit")):
        return "rate_limit"
    if any(token in text for token in ("timeout", "timed out", "read timed out")):
        return "timeout"
    if any(
        token in text
        for token in (
            "-20133",
            "tool_calls.function.arguments",
            "function.arguments",
            "strict json",
            "protocol",
            "invalid response",
            "malformed",
        )
    ):
        return "protocol_error"
    return "transport_error"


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
    """按来源步骤索引已验证前缀中的持久事实。"""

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
    # 即使模式要求数组，模型有时仍会把单个依赖或标准输出为标量。将标量视为单元素列表，
    # 避免整份有效多步计划被丢弃。
    if isinstance(value, str):
        item = value.strip()
        if re.sub(r"\s+", "", item) in {"[]", "{}", "()"}:
            return []
        return [item] if item else []
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(str(item).strip() for item in value if str(item).strip()))


def _fact_id_list(value: Any) -> list[str]:
    """规范化事实引用，不把空集合标记转换成标识。"""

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
