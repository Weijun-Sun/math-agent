# OpenAI-Math 推理节点：每次调用一次模型并生成一个受控 MathMCP 动作。
from __future__ import annotations

import json
import re
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.answering import compiler as answer_compiler
from math_agent.agent_algorithms.openai_math.reasoning import (
    action_parser,
    control_tools,
    progress_context,
    tool_transactions,
)
from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.schemas.model_response_adapter import ModelResponse
from .route import select_active_tools
from ..state import (
    NodeResult,
    merge_solve_state,
    parsed_problem_from_graph_state,
    route_from_graph_state,
    rule_context_from_graph_state,
    refresh_remaining_budget,
    safe_int,
    state_value,
)


def reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Run exactly one model turn and commit its proposed action."""

    parsed = parsed_problem_from_graph_state(state)
    route = route_from_graph_state(state)
    rule_context = rule_context_from_graph_state(state)
    round_id = safe_int(state_value(state, "round_id", 0), 0)
    active_tools = list(state_value(state, "active_tools", []) or []) or select_active_tools(agent, route, parsed)
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="reasoning",
        active_tools=active_tools,
        loaded_tools=active_tools,
    )
    solve_state["used_reasoning_rounds"] = safe_int(solve_state.get("used_reasoning_rounds"), 0) + 1
    step_rounds = dict(solve_state.get("step_reasoning_rounds", {}) or {})
    current_step_for_budget = str(state_value(state, "current_step_id", "") or "").strip()
    if current_step_for_budget:
        step_rounds[current_step_for_budget] = safe_int(step_rounds.get(current_step_for_budget), 0) + 1
    solve_state["step_reasoning_rounds"] = step_rounds
    solve_state = refresh_remaining_budget(solve_state)

    reasoning_context = progress_context.build({**state, "solve_state": solve_state})
    planning_enabled = bool(state_value(state, "planning_enabled", False))
    current_step_id = str(state_value(state, "current_step_id", "") or "").strip()
    staged_reasoning = planning_enabled and bool(current_step_id)
    max_step_tool_calls = int(getattr(agent.config, "max_step_tool_calls", -1))
    step_tool_counts = state_value(state, "step_tool_call_counts", {}) or {}
    current_step_tool_calls = (
        safe_int(step_tool_counts.get(current_step_id), 0)
        if isinstance(step_tool_counts, dict) and current_step_id
        else 0
    )
    step_tool_limited = staged_reasoning and (
        (max_step_tool_calls >= 0 and current_step_tool_calls >= max_step_tool_calls)
        or safe_int(
            (state_value(state, "stagnant_rounds", {}) or {}).get(current_step_id), 0
        ) >= int(getattr(agent.config, "max_stagnant_rounds", 2))
    )
    integrating = planning_enabled and not current_step_id and (
        str(state_value(state, "planning_decision", "") or "").strip().lower()
        == "integrate"
    )
    final_submission = integrating and final_submission_ready(state)
    active_tools = [] if (final_submission or step_tool_limited) else _ensure_helper_tool(agent, active_tools)
    active_tools = tool_transactions.allowed_tools_for_state(
        active_tools,
        solve_state,
        available_tools=agent.tool_dispatcher.available_tool_names(),
        max_step_tool_calls=max_step_tool_calls,
    )
    solve_state = merge_solve_state(
        solve_state,
        active_tools=active_tools,
        loaded_tools=active_tools,
    )
    if staged_reasoning:
        llm_context = progress_context.build_executor_context(
            {**state, "solve_state": solve_state},
            step_id=current_step_id,
            active_tools=active_tools,
        )
    elif integrating:
        llm_context = progress_context.build_integrator_context(
            {**state, "solve_state": solve_state},
        )
    else:
        llm_context = progress_context.build_message_context(
            {**state, "solve_state": solve_state},
            parsed=parsed,
            route=route,
            rule_context=rule_context,
            active_tools=active_tools,
        )
    transaction_context = tool_transactions.unconsumed_transaction_context(solve_state)
    if transaction_context:
        llm_context["R_tool_transaction_results"] = transaction_context
        solve_state = tool_transactions.mark_transactions_consumed(
            solve_state,
            [str(item.get("transaction_id") or "") for item in transaction_context],
        )
    prompt = _build_reason_prompt(
        state={**state, "solve_state": solve_state},
        parsed=parsed,
        route=route,
        rule_context=rule_context,
        active_tools=active_tools,
        llm_context=llm_context,
        staged_reasoning=staged_reasoning,
        integrating=integrating,
    )
    response: ModelResponse | None = None
    request_error = ""
    math_tools: list[Dict[str, Any]] = []
    request_kwargs: Dict[str, Any] = {}
    tools: list[Dict[str, Any]] = []
    reason_llm: Any = None
    deterministic_request = _deterministic_graph_request(state, active_tools)
    if staged_reasoning:
        control_names = ["submit_step_result"]
    elif final_submission:
        control_names = ["submit_answer"]
    else:
        control_names = []
    try:
        request_kwargs = {
            "temperature": agent.config.policy_temperature,
            "max_tokens": _max_tokens_for_route(agent, route),
            "thinking_mode": bool(getattr(agent.config, "reason_thinking_mode", False)),
        }
        if agent.config.enable_dynamic_tools:
            math_tools = agent.tool_dispatcher.openai_tools_for_names(active_tools)
        # Fallback is controller-owned and is intentionally hidden from the
        # normal reasoning turn. The main loop must use math tools or helper.
        if deterministic_request is not None:
            artifact = _artifact_from_data(
                {"action": "call_tools", "tool_calls": [deterministic_request]},
                route,
                raw_response="deterministic_graph_fast_path",
            )

        tools = [
            *math_tools,
            *control_tools.control_tool_schemas(control_names),
        ]
        if tools:
            request_kwargs["tools"] = tools
        if not tools:
            raise RuntimeError("reasoning turns require at least one native tool")
        if deterministic_request is not None:
            reason_llm = None
        else:
            reason_llm = (
            getattr(agent, "openai_step_reason_llm", None)
            if staged_reasoning
            else None
            ) or agent.openai_reason_llm
            response = reason_llm(prompt, **request_kwargs)
            artifact = _parse_model_action(response, route)
    except Exception as exc:  # A model transport failure is recoverable by the controller.
        request_error = f"{type(exc).__name__}: {exc}"
        artifact = _empty_artifact(route, parse_error="model_request_failed", raw_response="")

    if request_error:
        # A transport failure produced no mathematical action. Put the turn
        # back so transient API latency cannot exhaust the solving budget.
        solve_state["used_reasoning_rounds"] = max(
            0, safe_int(solve_state.get("used_reasoning_rounds"), 0) - 1
        )
        if current_step_for_budget:
            current_step_rounds = safe_int(
                step_rounds.get(current_step_for_budget), 0
            )
            if current_step_rounds <= 1:
                step_rounds.pop(current_step_for_budget, None)
            else:
                step_rounds[current_step_for_budget] = current_step_rounds - 1
        model_request_failures = safe_int(
            solve_state.get("model_request_failures"), 0
        ) + 1
    else:
        model_request_failures = 0

    artifact["active_tools"] = active_tools
    artifact["tool_feedback"] = list(state_value(state, "tool_feedback", []) or [])
    artifact["request_error"] = request_error
    action_request, action_error = action_parser.parse_action_request(
        artifact,
        session_id=str(solve_state.get("session_id") or state.get("session_id") or ""),
        active_tools=active_tools,
        available_tools=agent.tool_dispatcher.available_tool_names(),
        remaining_tool_calls=tool_transactions.remaining_tool_calls_for_state(
            solve_state,
            max_step_tool_calls=max_step_tool_calls,
        ),
        allowed_actions=(
            ({"call_tools"} if math_tools else set())
            | set(control_names)
        ),
        current_step_id=current_step_id,
    )
    protocol_repair_attempted = False
    deterministic_artifact_recovery = False
    initial_protocol_error: Dict[str, Any] = {}
    if action_error is not None and not request_error and reason_llm is not None:
        protocol_repair_attempted = True
        initial_protocol_error = action_error.to_dict()
        try:
            repair_kwargs = dict(request_kwargs)
            repair_kwargs.update(
                temperature=0.0,
                max_tokens=min(512, int(request_kwargs.get("max_tokens", 512) or 512)),
                thinking_mode=False,
            )
            repair_response = reason_llm(
                _protocol_repair_prompt(
                    initial_protocol_error,
                    tools,
                    raw_response=str(artifact.get("raw_response") or ""),
                ),
                **repair_kwargs,
            )
            repair_artifact = _parse_model_action(repair_response, route)
            repaired_request, repaired_error = action_parser.parse_action_request(
                repair_artifact,
                session_id=str(solve_state.get("session_id") or state.get("session_id") or ""),
                active_tools=active_tools,
                available_tools=agent.tool_dispatcher.available_tool_names(),
                remaining_tool_calls=tool_transactions.remaining_tool_calls_for_state(
                    solve_state,
                    max_step_tool_calls=max_step_tool_calls,
                ),
                allowed_actions=(
                    ({"call_tools"} if math_tools else set())
                    | set(control_names)
                ),
                current_step_id=current_step_id,
            )
            if repaired_error is None:
                response = repair_response
                artifact = repair_artifact
                action_request = repaired_request
                action_error = None
            else:
                action_error = repaired_error
        except Exception as exc:  # Keep the original typed protocol failure.
            initial_protocol_error.setdefault("details", {})["repair_error"] = (
                f"{type(exc).__name__}: {exc}"
            )
    if action_error is not None and current_step_id and not request_error:
        solve_state, recovered_step_result = (
            tool_transactions.recover_step_submission_from_latest_artifact(
                solve_state,
                step_id=current_step_id,
            )
        )
        if recovered_step_result:
            recovered_artifact = {
                "action": "submit_step_result",
                "action_explicit": True,
                "parse_ok": True,
                "raw_response": "",
                "tool_calls": [],
                "conclusions": [],
                "reroute": None,
                "step_result": recovered_step_result,
            }
            recovered_request, recovered_error = action_parser.parse_action_request(
                recovered_artifact,
                session_id=str(solve_state.get("session_id") or state.get("session_id") or ""),
                active_tools=active_tools,
                available_tools=agent.tool_dispatcher.available_tool_names(),
                remaining_tool_calls=tool_transactions.remaining_tool_calls_for_state(
                    solve_state,
                    max_step_tool_calls=max_step_tool_calls,
                ),
                allowed_actions={"submit_step_result"},
                current_step_id=current_step_id,
            )
            if recovered_error is None:
                artifact = recovered_artifact
                action_request = recovered_request
                action_error = None
                deterministic_artifact_recovery = True
    action_data = action_request.to_dict()
    protocol_error = action_error.to_dict() if action_error is not None else {}
    pending_requests = [
        {
            "id": call.get("request_id"),
            "tool_call_id": call.get("request_id"),
            "tool_name": call.get("tool_name"),
            "arguments": call.get("arguments"),
        }
        for call in action_request.tool_calls
    ] if not protocol_error else []
    if pending_requests:
        solve_state, pending_requests, intent_error = tool_transactions.register_tool_intents(
            solve_state,
            pending_requests,
            problem_id=tool_transactions.problem_id_from_state(state),
            step_id=current_step_id,
            attempt_id=tool_transactions.current_attempt_id(solve_state, current_step_id),
            allowed_tools=active_tools,
            remaining_tool_calls=tool_transactions.remaining_tool_calls_for_state(
                solve_state,
                max_step_tool_calls=max_step_tool_calls,
            ),
        )
        if intent_error:
            protocol_error = intent_error
            pending_requests = []
    action_failure_streak = (
        safe_int(state_value(state, "action_failure_streak", 0), 0) + 1
        if protocol_error and not request_error
        else 0
    )
    artifact["action_request"] = action_data
    if protocol_error:
        artifact["protocol_error"] = protocol_error

    error_code = str(protocol_error.get("error_code") or "")
    rejected_tool = str((protocol_error.get("details") or {}).get("tool_name") or "")
    reroute_request = action_request.reroute or {}
    if error_code == "TOOL_NOT_ACTIVE" and rejected_tool:
        policy_action = "request_reroute"
        reroute_request = {
            "reason": f"activate registered tool '{rejected_tool}'",
            "capability": rejected_tool,
            "tool_name": rejected_tool,
        }
    else:
        policy_action = action_request.action if not protocol_error else "stop"
    compiler_artifact, _ = answer_compiler.compile_answer(artifact, route, parsed)
    candidate = _candidate_from_artifact(
        artifact,
        compiler_artifact,
        round_id=round_id,
        route_subject=route.subject,
        route_subfield=route.subfield,
    )
    accepted_final_submission = bool(
        not protocol_error
        and policy_action == "submit_answer"
        and final_submission
        and artifact.get("conclusions")
    )
    candidates = [candidate] if accepted_final_submission else []

    solve_state = merge_solve_state(
        solve_state,
        policy_action=policy_action,
        model_request_error=request_error,
        model_request_failures=model_request_failures,
        pending_tool_requests=pending_requests,
        action_request=action_data,
        action_request_error=protocol_error,
        action_failure_streak=action_failure_streak,
        policy_artifact=artifact,
        policy_plan=[],
        policy_current_step=0,
        policy_decision_summary="",
        policy_candidate_answer=(
            compiler_artifact.get("answer", "")
            if accepted_final_submission
            else ""
        ),
        policy_reroute_request=reroute_request,
        current_strategy=_current_strategy(route, action_data, protocol_error),
        active_hypothesis=_active_hypothesis(parsed, route, action_data),
        compiled_candidates=candidates,
        policy_candidates=candidates,
        attempts=candidates,
        errors=[protocol_error] if protocol_error else [],
        # Only the compact solve-progress state is sent on the next turn.
        conversation_messages=[],
    )
    event_type = "action_rejected" if protocol_error else "action_proposed"
    diagnostic_response = response.to_dict() if response is not None else {}
    return {
        "solve_state": solve_state,
        "llm_context": llm_context,
        "trace": [
            {
                "step": f"reason_{round_id}",
                "event_type": event_type,
                "content": {
                    "round": round_id,
                    "action": action_data.get("action", ""),
                    "tool_call_count": len(action_data.get("tool_calls", []) or []),
                    "conclusion_count": len(action_data.get("conclusions", []) or []),
                    "error_code": protocol_error.get("error_code", ""),
                    "protocol_repair_attempted": protocol_repair_attempted,
                    "deterministic_artifact_recovery": deterministic_artifact_recovery,
                    "initial_protocol_error": initial_protocol_error,
                    "model": model_response_trace(response),
                    "context": progress_context.diagnostics(reasoning_context),
                    "diagnostics": {
                        "artifact_parse_ok": bool(artifact.get("parse_ok", False)),
                        "artifact_parse_error": str(artifact.get("parse_error") or ""),
                        "request_error": request_error,
                        "raw_response": str(artifact.get("raw_response") or ""),
                        "normalized_response": str(artifact.get("normalized_response") or ""),
                        "model_response": diagnostic_response,
                        "llm_context": llm_context,
                        "action_request": action_data,
                        "protocol_error": protocol_error,
                    },
                },
            }
        ],
    }


def after_reason(agent: Any, state: Dict[str, Any]) -> str:
    """Choose the next graph edge using state only; never perform business work."""

    action_error = state_value(state, "action_request_error", {})
    candidates = list(state_value(state, "compiled_candidates", []) or [])
    has_working_facts = any(
        isinstance(item, dict)
        and str(item.get("status") or "").lower() == "working"
        and bool(item.get("active", True))
        and str(item.get("statement") or item.get("result") or "").strip()
        for item in dict(state_value(state, "working_fact_ledger", {}) or {}).values()
    )
    remaining = dict(state_value(state, "remaining_budget", {}) or {})
    remaining_reroutes = safe_int(remaining.get("reroutes"), 0)
    action = str(state_value(state, "policy_action", "") or "").strip().lower()
    request_error = str(
        state_value(state, "model_request_error", "")
        or state_value(state, "request_error", "")
        or ""
    ).strip()
    request_failures = safe_int(
        state_value(state, "model_request_failures", 0), 0
    )
    current_step_id = str(state_value(state, "current_step_id", "") or "").strip()
    staged_reasoning = bool(state_value(state, "planning_enabled", False)) and bool(current_step_id)
    max_request_failures = safe_int(
        state_value(
            state,
            "max_model_request_failures",
            getattr(agent.config, "max_model_request_failures", 2),
        ),
        getattr(agent.config, "max_model_request_failures", 2),
    )
    if request_error and request_failures < max(1, max_request_failures):
        # Retry the same staged step directly. Recover/reroute is for a bad
        # route or protocol, not a transient model transport failure.
        return "reason"
    if request_error and request_failures >= max(1, max_request_failures):
        if has_working_facts:
            return _answer_destination(agent)
        if (
            not staged_reasoning
            and
            bool(agent.config.enable_fallback_reason)
            and safe_int(state_value(state, "fallback_calls_used", 0), 0)
            < safe_int(getattr(agent.config, "max_fallback_calls", 1), 1)
        ):
            return "fallback_reason"
        return "finalize"
    max_rounds = safe_int(
        state_value(state, "max_reasoning_rounds", getattr(agent.config, "max_reasoning_rounds", 15)),
        getattr(agent.config, "max_reasoning_rounds", 15),
    )
    step_rounds = state_value(state, "step_reasoning_rounds", {}) or {}
    used_rounds = safe_int(
        step_rounds.get(current_step_id), 0
    ) if staged_reasoning and isinstance(step_rounds, dict) else safe_int(
        state_value(state, "used_reasoning_rounds", 0), 0
    )
    total_limit = safe_int(state_value(state, "max_total_reasoning_rounds", 200), 0)
    total_used = safe_int(state_value(state, "used_reasoning_rounds", 0), 0)
    # The turn that reaches the budget may already contain the only valid
    # progress action. Execute/commit it before applying the stop policy.
    progress_action = action in {"call_tools", "submit_step_result", "submit_answer"}
    if (
        (max_rounds > 0 and used_rounds >= max_rounds)
        or (total_limit > 0 and total_used >= total_limit)
    ) and not progress_action:
        if candidates or has_working_facts:
            return _answer_destination(agent)
        if (
            not staged_reasoning
            and
            bool(agent.config.enable_fallback_reason)
            and safe_int(state_value(state, "fallback_calls_used", 0), 0)
            < safe_int(getattr(agent.config, "max_fallback_calls", 1), 1)
        ):
            return "fallback_reason"
        return "finalize"

    if action_error:
        if _protocol_failure_exhausted(
            action_error,
            safe_int(state_value(state, "action_failure_streak", 0), 0),
        ):
            # Runtime protocol failures stop at the active graph frontier.
            # They may not invoke an unverified whole-problem fallback.
            return _answer_destination(agent) if has_working_facts else "finalize"
        error_code = str(action_error.get("error_code") or "")
        if error_code == "TOOL_NOT_ACTIVE" and remaining_reroutes > 0:
            return "reroute"
        if error_code == "TOOL_NOT_FOUND":
            return "recover"
        return "recover"

    if action == "call_tools":
        pending = state_value(state, "pending_tool_requests", [])
        return "execute" if isinstance(pending, list) and pending else "recover"
    if action == "submit_step_result":
        if bool(str(state_value(state, "current_step_id", "") or "").strip()):
            # submit_step_result is already a validated native protocol. Keep
            # its exact mathematical content for verification; an
            # intermediate formatter must not shorten or rewrite a proof.
            return "commit_step"
        return "recover"
    if action == "submit_answer":
        return _answer_destination(agent) if final_submission_ready(state) else "recover"
    if action == "request_reroute":
        request = state_value(state, "policy_reroute_request", {}) or {}
        if isinstance(request, dict) and not _reroute_has_global_tool(agent, request):
            return "recover"
        return "reroute" if remaining_reroutes > 0 else "recover"
    if candidates:
        return _answer_destination(agent)
    return "recover"


def _answer_destination(agent: Any) -> str:
    if bool(agent.config.enable_answer_formatter):
        return "format_answer"
    return "finalize"


def _protocol_failure_exhausted(action_error: Any, failure_streak: int) -> bool:
    if not isinstance(action_error, dict):
        return False
    return (
        safe_int(failure_streak, 0) >= 2
        and str(action_error.get("error_code") or "").strip()
        in {
            "PROTOCOL_PARSE_ERROR",
            "SCHEMA_VALIDATION_FAILED",
            "INVALID_ACTION",
            "ACTION_NOT_ALLOWED",
            "INVALID_ARGUMENTS",
            "TOOL_EVIDENCE_INVALID",
            "DEPENDENCY_INVALID",
            "BUDGET_EXHAUSTED",
        }
    )


def _protocol_repair_prompt(
    error: Dict[str, Any],
    tools: list[Dict[str, Any]],
    *,
    raw_response: str,
) -> str:
    names = [
        str(item.get("function", {}).get("name") or "")
        for item in tools
        if isinstance(item, dict)
    ]
    return (
        "Protocol repair only. Return exactly one native function call and no prose. "
        f"Allowed function names: {names}. "
        f"Validation error: {json.dumps(error, ensure_ascii=False, default=str)}. "
        "Repair the intended call without adding mathematical claims. "
        f"Truncated prior response: {str(raw_response or '')[:2000]}"
    )


def _reroute_has_global_tool(agent: Any, request: Dict[str, Any]) -> bool:
    tool_name = str(request.get("tool_name") or request.get("tool") or "").strip()
    if tool_name:
        return bool(agent.tool_dispatcher.has_available_tool(tool_name))
    capability = str(request.get("capability") or "").strip()
    if not capability:
        return False
    return bool(agent.tool_dispatcher.matching_tool_names([capability], limit=1))


def _build_reason_prompt(
    *,
    state: Dict[str, Any],
    parsed: Any,
    route: Any,
    rule_context: Any,
    active_tools: list[str],
    llm_context: Dict[str, Any] | None = None,
    staged_reasoning: bool = False,
    integrating: bool = False,
) -> str:
    payload = llm_context or progress_context.build_message_context(
        state,
        parsed=parsed,
        route=route,
        rule_context=rule_context,
        active_tools=active_tools,
    )
    current_step = payload.get("P_current_step", {}) if isinstance(payload, dict) else {}
    current_task_type = str(
        current_step.get("task_type", "") if isinstance(current_step, dict) else ""
    ).strip().lower()
    proof_like_step = current_task_type in {
        "prove", "construct", "bound", "counterexample", "classify"
    }
    if staged_reasoning:
        instruction = "完成当前 plan step 的局部目标，只提交当前步骤可复用的结论。"
        if proof_like_step:
            instruction += (
                "当前是证明型步骤：submit_step_result.result 必须包含可独立审查的完整证明，"
                "包括定义、关键推导、必要分类和最终结论；不得只提交结论摘要。"
            )
        else:
            instruction += (
                "submit_step_result.result 必须包含 success_criteria 要求的计算或推导过程；"
                "除非已有可供验证器读取的确定性证据，否则不得只提交裸答案。"
            )
    elif integrating:
        instruction = "整合所有已完成步骤和它们的产物，形成并提交原题的完整最终答案。"
    else:
        instruction = "根据下面的当前求解状态推进当前最关键的未完成目标。"
    helper_available = "solve_local_goal" in active_tools
    deterministic_tools_available = any(
        str(name).strip() and str(name).strip() != "solve_local_goal"
        for name in active_tools
    )
    no_math_tool_instruction = (
        "This turn has no usable math tool. Do not request tools; submit the current step result directly. "
        if staged_reasoning and not active_tools
        else ""
    )
    tool_instruction = ""
    if deterministic_tools_available:
        tool_instruction += "优先调用本轮直接匹配的确定性工具。"
    if helper_available:
        tool_instruction += (
            "需要局部数学推理或没有直接匹配的确定性工具时，调用本轮已暴露的 "
            "solve_local_goal；成功的同一结果不要重复调用。"
        )
    return (
        instruction
        + no_math_tool_instruction
        + (
            "Context field contract: Q_problem contains extracted mathematics metadata, all variables, "
            "all conditions, and all hard constraints, but never the raw original problem or root demand; "
            "K_known_conditions contains the problem conditions and verified conditions from completed steps; "
            "use only its listed items as premises and do not treat unverified candidates as conditions; "
            "P_current_step is the only subproblem allowed in this turn; "
            "W_working_memory contains intermediate steps already obtained in the current step; reuse these contents in the next turn and do not repeat reasoning or calculations; "
            "R_recent contains only the two most recent tool-progress summaries and identifies the latest update. "
        )
        + tool_instruction
        + "工具失败时根据本轮返回的 error_code 修正参数或改换当前可用动作，不要原样重复失败请求。"
        "只有当前能力域或工具集合明显错误时才请求重路由；已有充分结论并完成全部要求时才提交答案。"
        "本轮可以调用一个工具，也可以并列调用多个互不依赖的必要工具。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def final_submission_ready(state: Dict[str, Any]) -> bool:
    """Return true only after the complete-plan verifier has passed."""

    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return bool(
        isinstance(solve_state, dict)
        and solve_state.get("final_submission_ready") is True
        and str(solve_state.get("final_verification_status") or "").lower() == "passed"
        and not str(state_value(state, "current_step_id", "") or "").strip()
    )


def _ensure_helper_tool(agent: Any, active_tools: list[str]) -> list[str]:
    """Keep route tools and always expose the local LLM helper to reasoning."""

    names = list(dict.fromkeys(str(name).strip() for name in active_tools if str(name).strip()))
    helper_name = "solve_local_goal"
    if not agent.tool_dispatcher.has_available_tool(helper_name):
        return names
    if helper_name in names:
        return names
    # Route selection reserves one slot for the helper; also repair stale states.
    return [*names[:7], helper_name]


def _parse_model_action(response: ModelResponse, route: Any) -> Dict[str, Any]:
    if response.was_truncated:
        artifact = _empty_artifact(
            route,
            parse_error="model_response_truncated",
            raw_response=response.content or "",
        )
        artifact["model_response"] = response.to_dict()
        return artifact
    if response.tool_calls:
        native_control_calls = [
            call for call in response.tool_calls if control_tools.is_control_tool(call.name)
        ]
        if native_control_calls:
            if len(response.tool_calls) != 1:
                artifact = _empty_artifact(
                    route,
                    parse_error="control_tool_must_be_called_alone",
                    raw_response=response.content or "",
                )
                artifact["model_response"] = response.to_dict()
                return artifact
            call = native_control_calls[0]
            if call.argument_parse_error is not None:
                artifact = _empty_artifact(
                    route,
                    parse_error="invalid_control_tool_arguments",
                    raw_response=response.content or "",
                )
                artifact["model_response"] = response.to_dict()
                return artifact
            try:
                data = control_tools.control_action_from_call(call.name, call.parsed_arguments)
            except ValueError as exc:
                artifact = _empty_artifact(
                    route,
                    parse_error=str(exc),
                    raw_response=response.content or "",
                )
                artifact["model_response"] = response.to_dict()
                return artifact
            artifact = _artifact_from_data(data, route, raw_response=response.content or "")
            artifact["control_tool_name"] = call.name
            artifact["control_tool_call_id"] = call.call_id
            artifact["model_response"] = response.to_dict()
            return artifact

        calls = [
            {
                "request_id": call.call_id or f"tool_{index}",
                "tool_name": call.name,
                "arguments": call.parsed_arguments,
            }
            for index, call in enumerate(response.tool_calls, start=1)
        ]
        data: Dict[str, Any] = {"action": "call_tools", "tool_calls": calls, "conclusions": [], "reroute": None}
        artifact = _artifact_from_data(data, route, raw_response=response.content or "")
        if response.has_argument_errors:
            artifact.update({"parse_ok": False, "parse_error": "invalid_tool_arguments"})
        artifact["model_response"] = response.to_dict()
        return artifact

    return _empty_artifact(
        route,
        parse_error="native_tool_call_required",
        raw_response=response.content or "",
    )


def _artifact_from_data(data: Dict[str, Any], route: Any, *, raw_response: str) -> Dict[str, Any]:
    request = mathmcp_protocol.build_action_request(data)
    conclusions = [
        {
            "conclusion_id": conclusion.get("conclusion_id", ""),
            "part_id": conclusion.get("part_id", 1),
            "role": conclusion.get("role", "") or "logical",
            "conclusion_type": _host_conclusion_type(conclusion, route),
            "conclusion": conclusion.get("content", ""),
            "content": conclusion.get("content", ""),
            "tool_ids": list(conclusion.get("tool_ids", []) or []),
            "depends_on": list(conclusion.get("depends_on", []) or []),
            "status": "proposed",
        }
        for conclusion in request.conclusions
    ]
    tool_requests = [
        {
            "id": call.get("request_id", ""),
            "request_id": call.get("request_id", ""),
            "tool_name": call.get("tool_name", ""),
            "arguments": call.get("arguments", {}),
        }
        for call in request.tool_calls
    ]
    return {
        "protocol_version": mathmcp_protocol.PROTOCOL_VERSION,
        "message_type": "action_request",
        "action": request.action,
        "action_explicit": bool(str(data.get("action") or "").strip()),
        "conclusions": conclusions,
        "step_result": dict(request.step_result) if isinstance(request.step_result, dict) else None,
        "tool_requests": tool_requests,
        "reroute_request": request.reroute,
        "parse_ok": True,
        "parse_error": "",
        "status": "complete" if request.action == "submit_answer" else "partial",
        "method": "tool_call" if request.action == "call_tools" else "model_reasoning",
        "route_subject": route.subject,
        "route_subfield": route.subfield,
        "part_count": 1,
        "is_multi_part": False,
        "raw_response": raw_response,
        "normalized_response": json.dumps(data, ensure_ascii=False, default=str),
    }


def _empty_artifact(route: Any, *, parse_error: str, raw_response: str) -> Dict[str, Any]:
    return {
        "action": "stop",
        "action_explicit": False,
        "conclusions": [],
        "tool_requests": [],
        "reroute_request": None,
        "parse_ok": False,
        "parse_error": parse_error,
        "status": "partial",
        "method": "unknown",
        "route_subject": route.subject,
        "route_subfield": route.subfield,
        "part_count": 1,
        "is_multi_part": False,
        "raw_response": raw_response,
        "normalized_response": "",
    }


def _candidate_from_artifact(
    artifact: Dict[str, Any],
    compiled: Dict[str, Any],
    *,
    round_id: int,
    route_subject: str,
    route_subfield: str,
) -> Dict[str, Any]:
    answer = str(compiled.get("answer") or "")
    valid = bool(compiled.get("answer_valid", False))
    return {
        "round": round_id,
        "candidate_id": 0,
        "source": "reason",
        "raw_response": artifact.get("raw_response", ""),
        "policy_artifact": artifact,
        "compiled_artifact": compiled,
        "tool_feedback": artifact.get("tool_feedback", []),
        "content": answer,
        "answer": answer,
        "answer_valid": valid,
        "precheck_valid": valid,
        "failure_type": "" if valid else "invalid_final_answer",
        "route_subject": route_subject,
        "route_subfield": route_subfield,
    }


def _current_strategy(route: Any, action_data: Dict[str, Any], protocol_error: Dict[str, Any]) -> str:
    if protocol_error:
        error_code = str(protocol_error.get("error_code") or "").strip()
        if error_code:
            return f"recover_from_{error_code.lower()}"
    action = str(action_data.get("action") or "").strip().lower()
    parts = [str(route.subject or "").strip(), str(route.subfield or "").strip(), action]
    return ":".join(part for part in parts if part) or "general_reasoning"


def _active_hypothesis(parsed: Any, route: Any, action_data: Dict[str, Any]) -> str:
    conclusions = list(action_data.get("conclusions", []) or [])
    if conclusions:
        first = conclusions[0]
        if isinstance(first, dict):
            text = str(first.get("content") or first.get("proof") or "").strip()
            if text:
                return text[:240]
    target = str(getattr(parsed, "target", "") or "").strip()
    if target:
        return target[:240]
    return f"{route.subject}:{route.subfield}"


def _host_conclusion_type(conclusion: Dict[str, Any], route: Any) -> str:
    declared = mathmcp_protocol.normalize_conclusion_type(conclusion.get("conclusion_type")) or "logical"
    route_hint = mathmcp_protocol.route_conclusion_type_hint(route.subfield)
    if declared == "logical" and route_hint in mathmcp_protocol.CONCLUSION_TYPES_REQUIRING_EVIDENCE:
        return route_hint
    return declared


def _tool_hints(route: Any, parsed: Any) -> list[str]:
    values = [
        *route.tools,
        *route.rules,
        *route.methods,
        parsed.problem_type,
    ]
    return [str(value) for value in values if str(value).strip()]


def _max_tokens_for_route(agent: Any, route: Any) -> int:
    return int(agent.config.reason_max_tokens)


def _deterministic_graph_request(
    state: Dict[str, Any],
    active_tools: list[str],
) -> Dict[str, Any] | None:
    """Create a tool request from explicit K_n/deleted-edge problem data."""

    if "graph_spanning_tree_count" not in set(active_tools):
        return None
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    evidence = solve_state.get("tool_evidence", {}) if isinstance(solve_state, dict) else {}
    if isinstance(evidence, dict) and any(
        isinstance(item, dict)
        and str(item.get("tool_name") or "") == "graph_spanning_tree_count"
        and str(item.get("status") or "") == "success"
        for item in evidence.values()
    ):
        return None
    problem = str(state.get("problem") or (solve_state or {}).get("problem") or "")
    lowered = problem.casefold()
    if not any(token in lowered for token in ("spanning", "生成树", "鐢熸垚鏍?")):
        return None
    match = re.search(r"K\s*_?\s*(\d+)", problem, flags=re.IGNORECASE)
    if match is None:
        match = re.search(r"K(\d+)", problem, flags=re.IGNORECASE)
    if match is None:
        return None
    vertex_count = int(match.group(1))
    edges = [
        [int(left), int(right)]
        for left, right in re.findall(
            r"[\{\[]\s*(\d+)\s*,\s*(\d+)\s*[\}\]]", problem
        )
        if int(left) != int(right)
    ]
    if not edges:
        return None
    step_id = str((solve_state or {}).get("current_step_id") or "step").strip()
    round_id = safe_int((solve_state or {}).get("round_id"), 0)
    return {
        "request_id": f"deterministic_graph:{step_id}:{round_id}",
        "tool_name": "graph_spanning_tree_count",
        "arguments": {"vertex_count": vertex_count, "removed_edges": edges},
    }


def model_response_trace(response: ModelResponse | None) -> Dict[str, Any]:
    if response is None:
        return {}
    return {
        "finish_reason": response.finish_reason or "",
        "content_length": len(response.content or ""),
        "tool_call_count": len(response.tool_calls),
        "argument_error_count": sum(
            1 for call in response.tool_calls if call.argument_parse_error is not None
        ),
        "usage": response.usage.to_dict(),
    }


__all__ = ["after_reason", "final_submission_ready", "model_response_trace", "reason_node"]
