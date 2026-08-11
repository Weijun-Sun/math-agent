# OpenAI-Math 证明推理节点：每轮生成一个工具动作或一份结构化完整证明。
from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.proof import proof_parts_from_conclusions
from math_agent.agent_algorithms.openai_math.reasoning import (
    action_parser,
    control_tools,
    progress_context,
    tool_transactions,
)
from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.schemas.model_response_adapter import ModelResponse

from .reason import final_submission_ready, model_response_trace
from .route import select_active_tools
from ..state import (
    NodeResult,
    merge_solve_state,
    parsed_problem_from_graph_state,
    route_from_graph_state,
    skill_context_from_graph_state,
    refresh_remaining_budget,
    safe_int,
    state_value,
)


def proof_reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Run one proof-search turn and commit its MathMCP action."""

    parsed = parsed_problem_from_graph_state(state)
    route = route_from_graph_state(state)
    skill_context = skill_context_from_graph_state(state)
    round_id = safe_int(state_value(state, "round_id", 0), 0)
    active_tools = list(state_value(state, "active_tools", []) or []) or select_active_tools(agent, route, parsed)
    active_tools = _ensure_helper_tool(agent, active_tools)
    planning_enabled = bool(state_value(state, "planning_enabled", False))
    current_step_id = str(state_value(state, "current_step_id", "") or "").strip()
    staged_reasoning = planning_enabled and bool(current_step_id)
    integrating = _is_integrating_state(state)
    final_submission = integrating and final_submission_ready(state)
    if final_submission:
        active_tools = []
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="proof_reasoning",
        active_tools=active_tools,
        loaded_tools=active_tools,
    )
    solve_state["used_reasoning_rounds"] = safe_int(solve_state.get("used_reasoning_rounds"), 0) + 1
    step_rounds = dict(solve_state.get("step_reasoning_rounds", {}) or {})
    if current_step_id:
        step_rounds[current_step_id] = safe_int(
            step_rounds.get(current_step_id), 0
        ) + 1
    solve_state["step_reasoning_rounds"] = step_rounds
    solve_state = refresh_remaining_budget(solve_state)
    max_step_tool_calls = int(getattr(agent.config, "max_step_tool_calls", -1))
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
        llm_context = progress_context.build_integrator_context({**state, "solve_state": solve_state})
    else:
        llm_context = progress_context.build_message_context(
            {**state, "solve_state": solve_state},
            parsed=parsed,
            route=route,
            skill_context=skill_context,
            active_tools=active_tools,
        )
    transaction_context = tool_transactions.unconsumed_transaction_context(solve_state)
    if transaction_context:
        llm_context["R_tool_transaction_results"] = transaction_context
        solve_state = tool_transactions.mark_transactions_consumed(
            solve_state,
            [str(item.get("transaction_id") or "") for item in transaction_context],
        )
    proof_cycle = _proof_cycle_context(
        solve_state,
        current_step_id=current_step_id,
        has_new_tool_results=bool(transaction_context),
    )
    if staged_reasoning:
        llm_context["P_proof_cycle"] = proof_cycle
        solve_state = merge_solve_state(
            solve_state,
            proof_cycle_phase=proof_cycle["phase"],
            proof_cycle_step_id=current_step_id,
        )
    _attach_proof_feedback(
        llm_context,
        str(state_value(state, "proof_repair_hint", "") or "").strip(),
    )
    prompt = _build_prompt(
        state,
        solve_state,
        parsed,
        route,
        skill_context,
        active_tools,
        llm_context=llm_context,
        staged_reasoning=staged_reasoning,
        integrating=integrating,
    )

    response: ModelResponse | None = None
    request_error = ""
    kwargs: Dict[str, Any] = {}
    tools: list[Dict[str, Any]] = []
    math_tools: list[Dict[str, Any]] = []
    control_names: list[str] = []
    try:
        kwargs = {
            "temperature": min(0.3, float(agent.config.policy_temperature)),
            "max_tokens": int(agent.config.reason_max_tokens),
            "thinking_mode": bool(getattr(agent.config, "reason_thinking_mode", False)),
        }
        if agent.config.enable_dynamic_tools and active_tools:
            math_tools = agent.tool_dispatcher.openai_tools_for_names(active_tools)
        # Fallback is controller-owned and is intentionally hidden from the
        # normal proof-reasoning turn.
        control_names = (
            ["submit_step_result"]
            if staged_reasoning
            else ["submit_answer"]
            if final_submission
            else []
        )
        tools = [*math_tools, *control_tools.control_tool_schemas(control_names)]
        if tools:
            kwargs["tools"] = tools
        if not tools:
            raise RuntimeError("proof reasoning turns require at least one native tool")
        response = agent.openai_proof_reason_llm(prompt, **kwargs)
        artifact = _response_artifact(response)
    except Exception as exc:
        request_error = f"{type(exc).__name__}: {exc}"
        artifact = _empty_artifact("model_request_failed")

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
    if action_error is not None and not request_error:
        protocol_repair_attempted = True
        initial_protocol_error = action_error.to_dict()
        try:
            repair_kwargs = dict(kwargs)
            repair_kwargs.update(
                temperature=0.0,
                max_tokens=min(512, int(kwargs.get("max_tokens", 512) or 512)),
                thinking_mode=False,
            )
            repair_response = agent.openai_proof_reason_llm(
                _protocol_repair_prompt(
                    initial_protocol_error,
                    tools,
                    raw_response=str(artifact.get("raw_response") or ""),
                ),
                **repair_kwargs,
            )
            repair_artifact = _response_artifact(repair_response)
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
        except Exception as exc:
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
    model_request_failures = (
        safe_int(solve_state.get("model_request_failures"), 0) + 1
        if request_error
        else 0
    )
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

    accepted_final_submission = bool(
        not protocol_error
        and policy_action == "submit_answer"
        and final_submission
    )
    proof_parts = (
        proof_parts_from_conclusions(action_request.conclusions)
        if accepted_final_submission
        else []
    )
    proof_candidate = {
        "round": round_id,
        "source": "proof_reason",
        "parts": [part.to_dict() for part in proof_parts],
        "part_count": len(proof_parts),
        "raw_response": artifact.get("raw_response", ""),
    } if proof_parts else {}

    solve_state = merge_solve_state(
        solve_state,
        policy_action=policy_action,
        action_request=action_data,
        action_request_error=protocol_error,
        action_failure_streak=action_failure_streak,
        policy_reroute_request=reroute_request,
        pending_tool_requests=pending_requests,
        proof_candidate=proof_candidate,
        proof_submissions=proof_candidate.get("parts", []),
        current_strategy=_current_strategy(route, action_data, protocol_error),
        active_hypothesis=_active_hypothesis(parsed, route, action_data),
        # Proof workflow follows the same compact previous-step state policy.
        conversation_messages=[],
        errors=[protocol_error] if protocol_error else [],
        model_request_error=request_error,
        model_request_failures=model_request_failures,
    )
    return {
        "solve_state": solve_state,
        "llm_context": llm_context,
        "trace": [
            {
                "step": f"proof_reason_{round_id}",
                "event_type": "action_rejected" if protocol_error else "proof_action_proposed",
                "content": {
                    "round": round_id,
                    "action": action_data.get("action", ""),
                    "proof_part_count": len(proof_parts),
                    "tool_call_count": len(action_data.get("tool_calls", []) or []),
                    "proof_cycle_phase": proof_cycle.get("phase", ""),
                    "error_code": error_code,
                    "protocol_repair_attempted": protocol_repair_attempted,
                    "deterministic_artifact_recovery": deterministic_artifact_recovery,
                    "initial_protocol_error": initial_protocol_error,
                    "model": model_response_trace(response),
                },
            }
        ],
    }


def after_proof_reason(agent: Any, state: Dict[str, Any]) -> str:
    remaining = dict(state_value(state, "remaining_budget", {}) or {})
    remaining_reroutes = safe_int(remaining.get("reroutes"), 0)
    action_error = state_value(state, "action_request_error", {}) or {}
    action = str(state_value(state, "policy_action", "") or "").strip().lower()
    request_error = str(
        state_value(state, "model_request_error", "")
        or state_value(state, "request_error", "")
        or ""
    ).strip()
    request_failures = safe_int(state_value(state, "model_request_failures", 0), 0)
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
        return "proof_reason"
    if request_error and request_failures >= max(1, max_request_failures):
        if not staged_reasoning and safe_int(state_value(state, "fallback_calls_used", 0), 0) < safe_int(
            getattr(agent.config, "max_fallback_calls", 1), 1
        ):
            return "proof_fallback"
        return "proof_finalize"
    max_rounds = safe_int(
        state_value(state, "max_reasoning_rounds", getattr(agent.config, "max_reasoning_rounds", 15)),
        getattr(agent.config, "max_reasoning_rounds", 15),
    )
    step_rounds = state_value(state, "step_reasoning_rounds", {}) or {}
    used_rounds = (
        safe_int(step_rounds.get(current_step_id), 0)
        if current_step_id and isinstance(step_rounds, dict)
        else safe_int(state_value(state, "used_reasoning_rounds", 0), 0)
    )
    if max_rounds > 0 and used_rounds >= max_rounds and action != "submit_answer":
        if not staged_reasoning and safe_int(state_value(state, "fallback_calls_used", 0), 0) < safe_int(
            getattr(agent.config, "max_fallback_calls", 1), 1
        ):
            return "proof_fallback"
        return "proof_finalize"

    if isinstance(action_error, dict) and action_error:
        if _protocol_failure_exhausted(
            action_error,
            safe_int(state_value(state, "action_failure_streak", 0), 0),
        ):
            # The short in-node repair already failed. Runtime protocol
            # errors must not trigger mathematical Replan or another action
            # loop.
            return "proof_finalize"
        if action_error.get("error_code") == "TOOL_NOT_ACTIVE" and remaining_reroutes > 0:
            return "reroute"
        if action_error.get("error_code") == "TOOL_NOT_FOUND":
            return "proof_recover"
        return "proof_recover"

    if action == "call_tools":
        pending = list(state_value(state, "pending_tool_requests", []) or [])
        return "execute" if pending else "proof_recover"
    if action == "submit_step_result":
        # Native step submission is the raw proof artifact. Verify that exact
        # text instead of allowing the intermediate formatter to compress it.
        return "commit_step" if str(state_value(state, "current_step_id", "") or "").strip() else "proof_recover"
    if action == "submit_answer":
        if final_submission_ready(state):
            return "integrate"
        return "proof_recover"
    if action == "request_reroute":
        request = state_value(state, "policy_reroute_request", {}) or {}
        if isinstance(request, dict) and not _reroute_has_global_tool(agent, request):
            return "proof_recover"
        return "reroute" if remaining_reroutes > 0 else "proof_recover"
    return "proof_recover"


def _reroute_has_global_tool(agent: Any, request: Dict[str, Any]) -> bool:
    tool_name = str(request.get("tool_name") or request.get("tool") or "").strip()
    if tool_name:
        return bool(agent.tool_dispatcher.has_available_tool(tool_name))
    capability = str(request.get("capability") or "").strip()
    if not capability:
        return False
    return bool(agent.tool_dispatcher.matching_tool_names([capability], limit=1))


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


def _ensure_helper_tool(agent: Any, active_tools: list[str]) -> list[str]:
    """Keep route tools and always expose the local LLM helper to proof reasoning."""

    names = list(dict.fromkeys(str(name).strip() for name in active_tools if str(name).strip()))
    helper_name = "solve_local_goal"
    if not agent.tool_dispatcher.has_available_tool(helper_name):
        return names
    if helper_name in names:
        return names
    return [*names[:7], helper_name]


def _build_prompt(
    state: Dict[str, Any],
    solve_state: Dict[str, Any],
    parsed: Any,
    route: Any,
    skill_context: Any,
    active_tools: list[str],
    llm_context: Dict[str, Any] | None = None,
    staged_reasoning: bool = False,
    integrating: bool = False,
) -> str:
    payload = llm_context or progress_context.build_message_context(
        {**state, "solve_state": solve_state},
        parsed=parsed,
        route=route,
        skill_context=skill_context,
        active_tools=active_tools,
    )
    _attach_proof_feedback(
        payload,
        str(state_value(state, "proof_repair_hint", "") or "").strip(),
    )
    if staged_reasoning:
        instruction = "完成当前 plan step 的局部证明目标，只提交当前步骤可复用的证明结论。"
    elif integrating:
        instruction = "整合所有已完成步骤与已验证产物，提交完整证明。"
    else:
        instruction = "根据当前证明状态推进最关键的未完成目标，并保留已经验证的工具结果和有效推导。"
    math_tools_available = any(
        str(name).strip() and str(name).strip() != "solve_local_goal"
        for name in active_tools
    )
    no_math_tool_instruction = (
        "This turn has no usable math tool. Do not request tools; submit the current proof result directly. "
        if staged_reasoning and not math_tools_available
        else ""
    )
    return (
        f"{instruction}\n"
        f"{no_math_tool_instruction}"
        "证明中的可执行计算优先调用本轮匹配工具；没有直接匹配的确定性工具，或此前工具失败且无法有效重试时，"
        "调用solve_local_goal处理自包含的局部引理或证明缺口。只有当前能力域明显错误时才请求重路由；"
        "证明完整时再提交statement与proof。本轮允许调用一个或多个互不依赖的必要工具。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def _proof_cycle_context(
    solve_state: Dict[str, Any],
    *,
    current_step_id: str,
    has_new_tool_results: bool,
) -> Dict[str, Any]:
    """Select one non-blocking Danus-style proof-search emphasis.

    The phase changes only the proof prompt. It never creates a new graph node,
    forces an extra model call, or prevents an already complete proof from being
    submitted immediately.
    """

    step_rounds = solve_state.get("step_reasoning_rounds", {}) or {}
    round_count = (
        safe_int(step_rounds.get(current_step_id), 1)
        if isinstance(step_rounds, dict) and current_step_id
        else 1
    )
    repair_hint = str(
        solve_state.get("proof_repair_hint")
        or solve_state.get("repair_hint")
        or ""
    ).strip()
    counterexamples = [
        item
        for item in list(solve_state.get("counterexamples", []) or [])
        if isinstance(item, dict)
    ]
    failed_methods = [
        item
        for item in list(
            solve_state.get("failed_strategy_ledger")
            or solve_state.get("failed_strategies")
            or []
        )
        if isinstance(item, dict)
    ]

    if has_new_tool_results:
        phase = "direct_prove_from_evidence"
        focus = "Use the returned evidence now; derive and submit the complete local proof if it closes the Step."
    elif repair_hint or counterexamples or failed_methods:
        phase = "failure_diagnosis_and_reprove"
        focus = (
            "Locate the first concrete gap or refuted claim, avoid the recorded failed method, "
            "then repair only that point and attempt the proof again."
        )
    elif round_count <= 1:
        phase = "direct_prove"
        focus = "Try a coherent direct proof of the current local claim before opening another branch."
    elif round_count == 2:
        phase = "counterexample_check"
        focus = (
            "Stress-test the fragile claim with a small example or counterexample; if it survives, "
            "use what the test reveals to complete the proof."
        )
    elif round_count == 3:
        phase = "local_decomposition"
        focus = (
            "Split only the unresolved local claim into the smallest useful lemma or case split, "
            "prove it, and return to the current Step. Do not replan the whole problem."
        )
    else:
        phase = "failure_diagnosis_and_reprove"
        focus = (
            "Identify why the previous attempts made no mathematical progress, change the method family, "
            "and make one focused proof attempt."
        )

    return {
        "phase": phase,
        "focus": focus,
        "completion_rule": (
            "Completion has priority over the phase: if a self-contained proof is already available, "
            "submit it immediately without performing ceremonial extra checks."
        ),
        "scope_rule": (
            "Stay inside the active Step. Toy examples, counterexamples, and decomposition are temporary "
            "proof-search aids, not verified facts unless included in the submitted result."
        ),
    }


def _attach_proof_feedback(payload: Dict[str, Any], feedback: str) -> None:
    """Attach repair feedback without assuming a legacy context shape."""

    if not feedback:
        return
    compact = payload.get("M_compact")
    if isinstance(compact, dict):
        compact["proof_feedback"] = feedback
        return
    working_memory = payload.get("W_working_memory")
    if isinstance(working_memory, dict):
        working_memory["proof_feedback"] = feedback
        return
    payload["proof_feedback"] = feedback


def _current_strategy(route: Any, action_data: Dict[str, Any], protocol_error: Dict[str, Any]) -> str:
    if protocol_error:
        error_code = str(protocol_error.get("error_code") or "").strip()
        if error_code:
            return f"recover_from_{error_code.lower()}"
    action = str(action_data.get("action") or "").strip().lower()
    parts = [str(route.subject or "").strip(), str(route.subfield or "").strip(), action]
    return ":".join(part for part in parts if part) or "proof_reasoning"


def _active_hypothesis(parsed: Any, route: Any, action_data: Dict[str, Any]) -> str:
    conclusions = list(action_data.get("conclusions", []) or [])
    if conclusions:
        first = conclusions[0]
        if isinstance(first, dict):
            text = str(first.get("statement") or first.get("proof") or first.get("content") or "").strip()
            if text:
                return text[:240]
    target = str(getattr(parsed, "target", "") or "").strip()
    if target:
        return target[:240]
    return f"{route.subject}:{route.subfield}"


def _is_integrating_state(state: Dict[str, Any]) -> bool:
    planning_enabled = bool(state_value(state, "planning_enabled", False))
    current_step_id = str(state_value(state, "current_step_id", "") or "").strip()
    if not planning_enabled or current_step_id:
        return False
    return str(state_value(state, "planning_decision", "") or "").strip().lower() == "integrate"


def _response_artifact(response: ModelResponse) -> Dict[str, Any]:
    if response.was_truncated:
        return _empty_artifact("model_response_truncated", response.content or "")
    if response.tool_calls:
        native_control_calls = [
            call for call in response.tool_calls if control_tools.is_control_tool(call.name)
        ]
        if native_control_calls:
            if len(response.tool_calls) != 1:
                return _empty_artifact("control_tool_must_be_called_alone", response.content or "")
            call = native_control_calls[0]
            if call.argument_parse_error is not None:
                return _empty_artifact("invalid_control_tool_arguments", response.content or "")
            try:
                data = control_tools.control_action_from_call(call.name, call.parsed_arguments)
            except ValueError as exc:
                return _empty_artifact(str(exc), response.content or "")
            return {
                **data,
                "action_explicit": True,
                "parse_ok": True,
                "raw_response": response.content or "",
                "control_tool_name": call.name,
                "control_tool_call_id": call.call_id,
            }
        return {
            "action": "call_tools",
            "action_explicit": True,
            "tool_calls": [
                {
                    "request_id": call.call_id or f"tool_{index}",
                    "tool_name": call.name,
                    "arguments": call.parsed_arguments,
                }
                for index, call in enumerate(response.tool_calls, start=1)
            ],
            "conclusions": [],
            "reroute": None,
            "parse_ok": not response.has_argument_errors,
            "raw_response": response.content or "",
        }
    return _empty_artifact("native_tool_call_required", response.content or "")


def _empty_artifact(error: str, raw: str = "") -> Dict[str, Any]:
    return {
        "action": "stop",
        "action_explicit": False,
        "tool_calls": [],
        "conclusions": [],
        "reroute": None,
        "parse_ok": False,
        "parse_error": error,
        "raw_response": raw,
    }


__all__ = ["after_proof_reason", "proof_reason_node"]
