# OpenAI-Math 推理节点：每次调用一次模型并生成一个受控 MathMCP 动作。
from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.answering import compiler as answer_compiler
from math_agent.agent_algorithms.openai_math.reasoning import (
    action_parser,
    control_tools,
    conversation,
    progress_context,
)
from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.schemas.model_response_adapter import ModelResponse

from .route import select_active_tools
from ..state import (
    NodeResult,
    merge_solve_state,
    parsed_problem_from_graph_state,
    route_from_graph_state,
<<<<<<< HEAD
    skill_context_from_graph_state,
    refresh_remaining_budget,
=======
    rule_context_from_graph_state,
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
    safe_int,
    state_value,
)


def reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Run exactly one model turn and commit its proposed action."""

    parsed = parsed_problem_from_graph_state(state)
    route = route_from_graph_state(state)
    skill_context = skill_context_from_graph_state(state)
    round_id = safe_int(state_value(state, "round_id", 0), 0)
    active_tools = list(state_value(state, "active_tools", []) or []) or select_active_tools(agent, route, parsed)
    active_tools = _ensure_helper_tool(agent, active_tools)
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="reasoning",
        active_tools=active_tools,
        loaded_tools=active_tools,
    )
    solve_state["used_reasoning_rounds"] = safe_int(solve_state.get("used_reasoning_rounds"), 0) + 1

    reasoning_context = progress_context.build({**state, "solve_state": solve_state})
    llm_context = progress_context.build_message_context(
        {**state, "solve_state": solve_state},
        parsed=parsed,
        route=route,
        rule_context=rule_context,
        active_tools=active_tools,
    )
<<<<<<< HEAD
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
=======
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
    prompt = _build_reason_prompt(
        state={**state, "solve_state": solve_state},
        parsed=parsed,
        route=route,
        skill_context=skill_context,
        active_tools=active_tools,
        llm_context=llm_context,
    )
    response: ModelResponse | None = None
    request_error = ""
<<<<<<< HEAD
    math_tools: list[Dict[str, Any]] = []
    request_kwargs: Dict[str, Any] = {}
    tools: list[Dict[str, Any]] = []
    reason_llm: Any = None
    if staged_reasoning:
        control_names = ["submit_step_result"]
    elif final_submission:
        control_names = ["submit_answer"]
    else:
        control_names = []
=======
    native_tools = False
    native_history = list(state_value(state, "conversation_messages", []) or [])
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
    try:
        assistant_prefix = ""
        request_kwargs: Dict[str, Any] = {
            "temperature": agent.config.policy_temperature,
            "max_tokens": _max_tokens_for_route(agent, route),
            "top_p": 1.0,
            "top_k": 50,
            "min_p": 0.0,
            "enable_thinking": not bool(agent.config.intern_s_disable_thinking_for_tools),
        }
        math_tools: list[Dict[str, Any]] = []
        if agent.config.enable_dynamic_tools:
            math_tools = agent.tool_dispatcher.openai_tools_for_names(active_tools)
        # Fallback is controller-owned and is intentionally hidden from the
        # normal reasoning turn. The main loop must use math tools or helper.
        tools = [
            *math_tools,
            *control_tools.control_tool_schemas(["submit_answer", "request_reroute"]),
        ]
        native_tools = bool(agent.openai_reason_llm.supports_native_tools())
        if tools:
            request_kwargs["tools"] = tools
<<<<<<< HEAD
        if not tools:
            raise RuntimeError("reasoning turns require at least one native tool")
        reason_llm = (
            getattr(agent, "openai_step_reason_llm", None)
            if staged_reasoning
            else None
        ) or agent.openai_reason_llm
        response = reason_llm(prompt, **request_kwargs)
=======
            if native_tools:
                request_kwargs["tool_choice"] = "required"
        if not tools or not native_tools:
            assistant_prefix = "{\n"
            request_kwargs["assistant_prefix"] = assistant_prefix
        response = agent.openai_reason_llm(
            prompt,
            conversation_messages=native_history if native_tools else None,
            **request_kwargs,
        )
        if assistant_prefix and not response.tool_calls:
            response.content = complete_prefilled_json(response.content)
        if native_tools and response.tool_calls:
            native_history = conversation.append_turn(
                native_history,
                user_content="Advance the current compact solve state with one registered action.",
                response=response,
                max_messages=6,
                max_chars=min(16000, int(agent.config.max_conversation_chars)),
            )
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
        artifact = _parse_model_action(response, route)
    except Exception as exc:  # A model transport failure is recoverable by the controller.
        request_error = f"{type(exc).__name__}: {exc}"
        artifact = _empty_artifact(route, parse_error="model_request_failed", raw_response="")

    artifact["active_tools"] = active_tools
    artifact["tool_feedback"] = list(state_value(state, "tool_feedback", []) or [])
    artifact["request_error"] = request_error
    action_request, action_error = action_parser.parse_action_request(
        artifact,
        session_id=str(solve_state.get("session_id") or state.get("session_id") or ""),
        active_tools=active_tools,
        available_tools=agent.tool_dispatcher.available_tool_names(),
        remaining_tool_calls=None,
    )
    action_data = action_request.to_dict()
    protocol_error = action_error.to_dict() if action_error is not None else {}
    action_failure_streak = (
        safe_int(state_value(state, "action_failure_streak", 0), 0) + 1
        if protocol_error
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
    pending_requests = [
        {
            "id": call.get("request_id"),
            "tool_name": call.get("tool_name"),
            "arguments": call.get("arguments"),
        }
        for call in action_request.tool_calls
    ] if not protocol_error else []
    compiler_artifact, _ = answer_compiler.compile_answer(artifact, route, parsed)
    candidate = _candidate_from_artifact(
        artifact,
        compiler_artifact,
        round_id=round_id,
        route_subject=route.subject,
        route_subfield=route.subfield,
    )
    candidates = [candidate] if artifact.get("conclusions") else []

    solve_state = merge_solve_state(
        solve_state,
        policy_action=policy_action,
        model_request_error=request_error,
        pending_tool_requests=pending_requests,
        action_request=action_data,
        action_request_error=protocol_error,
        action_failure_streak=action_failure_streak,
        policy_artifact=artifact,
        policy_plan=[],
        policy_current_step=0,
        policy_decision_summary="",
        policy_candidate_answer=compiler_artifact.get("answer", ""),
        policy_reroute_request=reroute_request,
        compiled_candidates=candidates,
        policy_candidates=candidates,
        attempts=candidates,
        errors=[protocol_error] if protocol_error else [],
        # Keep only the last native assistant Tool Call so the following tool
        # result can use the official tool_call_id lifecycle.  All mathematical
        # history remains in the compact solve-progress state.
        conversation_messages=native_history if native_tools else [],
    )
    event_type = "action_rejected" if protocol_error else "action_proposed"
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
                    "model": model_response_trace(response),
                    "context": progress_context.diagnostics(reasoning_context),
                },
            }
        ],
    }


def after_reason(agent: Any, state: Dict[str, Any]) -> str:
    """Choose the next graph edge using state only; never perform business work."""

    action_error = state_value(state, "action_request_error", {})
    candidates = list(state_value(state, "compiled_candidates", []) or [])
    remaining = dict(state_value(state, "remaining_budget", {}) or {})
    remaining_reroutes = safe_int(remaining.get("reroutes"), 0)
    if action_error:
        error_code = str(action_error.get("error_code") or "")
        if error_code == "TOOL_NOT_ACTIVE" and remaining_reroutes > 0:
            return "reroute"
        if error_code == "TOOL_NOT_FOUND":
            return "recover"
        return "recover"

    action = str(state_value(state, "policy_action", "") or "").strip().lower()
    if action == "call_tools":
        pending = state_value(state, "pending_tool_requests", [])
        return "execute" if isinstance(pending, list) and pending else "recover"
    if action == "submit_answer":
        return _answer_destination(agent)
    if action == "request_reroute":
        request = state_value(state, "policy_reroute_request", {}) or {}
        if isinstance(request, dict) and not _reroute_has_global_tool(agent, request):
            return "recover"
        return "reroute" if remaining_reroutes > 0 else "recover"
    if action == "handoff_to_fallback":
        # Kept as a compatibility input, but no longer treated as a normal
        # model-selected solving route.
        return "recover"
    if candidates:
        return _answer_destination(agent)
    return "recover"


def _answer_destination(agent: Any) -> str:
    if bool(agent.config.enable_answer_formatter):
        return "format_answer"
    if bool(agent.config.enable_verifier):
        return "verify"
    return "finalize"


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
    state: Dict[str, Any] | None = None,
    problem: str = "",
    parsed: Any,
    route: Any,
<<<<<<< HEAD
    skill_context: Any,
    active_tools: list[str],
=======
    rule_context: Any,
    active_tools: list[str] | None = None,
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
    llm_context: Dict[str, Any] | None = None,
    reasoning_context: Any | None = None,
    is_first_round: bool | None = None,
) -> str:
    del reasoning_context, is_first_round  # Backward-compatible call surface.
    state = dict(state or {})
    if problem and not state.get("problem"):
        state["problem"] = problem
    active_tools = list(active_tools or getattr(route, "tools", []) or [])
    payload = llm_context or progress_context.build_message_context(
        state,
        parsed=parsed,
        route=route,
        skill_context=skill_context,
        active_tools=active_tools,
    )
    skill_payload = payload.setdefault("S_skill", {})
    skill_payload["answer_language"] = _preferred_answer_language(
        str(state.get("problem") or problem or "")
    )
    return (
        "根据下面的当前求解状态推进当前最关键的未完成目标。优先调用本轮直接匹配的确定性工具；"
        "没有直接匹配的确定性工具，或此前工具失败且无法有效重试时，调用solve_local_goal处理自包含的局部问题。"
        "读取M_compact.failed_results中的error_type和recommended_action：参数错误时修正参数；工具未激活或不存在时请求重路由；"
        "tool_failed_or_timed_out时不要原样重复调用，必须把该计算改写成自包含local_goal并调用solve_local_goal。"
        "只有当前能力域或工具集合明显错误时才请求重路由；已有充分结论并完成全部要求时才提交答案。"
        "本轮可以调用一个工具，也可以并列调用多个互不依赖的必要工具。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def _preferred_answer_language(problem: str) -> str:
    """Follow the problem language; mixed Chinese/English defaults to Chinese."""

    text = str(problem or "")
    if re.search(r"[\u3400-\u9fff]", text):
        return "Chinese"
    if re.search(r"[A-Za-z]", text):
        return "English"
    return "Chinese"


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

    raw = response.content or ""
    data = mathmcp_protocol.extract_json_object(raw)
    if not isinstance(data, dict):
        return _empty_artifact(route, parse_error="no_valid_action_json", raw_response=raw)
    artifact = _artifact_from_data(data, route, raw_response=raw)
    artifact["model_response"] = response.to_dict()
    return artifact


def complete_prefilled_json(content: Any) -> str:
    text = str(content or "").lstrip()
    return text if text.startswith("{") else f"{{\n{text}"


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
        "tool_requests": tool_requests,
        "reroute_request": request.reroute,
        "parse_ok": True,
        "parse_error": "",
        "status": "complete" if request.action == "submit_answer" else "partial",
        "method": (
            "tool_call"
            if request.action == "call_tools"
            else "fallback_handoff"
            if request.action == "handoff_to_fallback"
            else "model_reasoning"
        ),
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


def _host_conclusion_type(conclusion: Dict[str, Any], route: Any) -> str:
    declared = mathmcp_protocol.normalize_conclusion_type(conclusion.get("conclusion_type")) or "logical"
    route_hint = mathmcp_protocol.route_conclusion_type_hint(route.subfield)
    if declared == "logical" and route_hint in mathmcp_protocol.CONCLUSION_TYPES_REQUIRING_EVIDENCE:
        return route_hint
    return declared


def _tool_hints(route: Any, parsed: Any) -> list[str]:
    values = [
        *route.tools,
        *route.methods,
        parsed.problem_type,
    ]
    return [str(value) for value in values if str(value).strip()]


def _max_tokens_for_route(agent: Any, route: Any) -> int:
<<<<<<< HEAD
    return int(agent.config.reason_max_tokens)

=======
    return int(agent.config.policy_max_tokens)
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)


def model_response_trace(response: ModelResponse | None) -> Dict[str, Any]:
    if response is None:
        return {}
    return {
        "finish_reason": response.finish_reason or "",
        "content_length": len(response.content or ""),
        "reasoning_length": len(response.reasoning_content or ""),
        "tool_call_count": len(response.tool_calls),
        "argument_error_count": sum(
            1 for call in response.tool_calls if call.argument_parse_error is not None
        ),
        "usage": response.usage.to_dict(),
    }


__all__ = ["after_reason", "model_response_trace", "reason_node"]
