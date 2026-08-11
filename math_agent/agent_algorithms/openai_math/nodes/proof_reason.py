# OpenAI-Math 证明推理节点：每轮生成一个工具动作或一份结构化完整证明。
from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.proof import proof_parts_from_conclusions
from math_agent.agent_algorithms.openai_math.reasoning import (
    action_parser,
    control_tools,
    conversation,
    progress_context,
)
from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.schemas.model_response_adapter import ModelResponse

from .reason import complete_prefilled_json, model_response_trace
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


def proof_reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Run one proof-search turn and commit its MathMCP action."""

    parsed = parsed_problem_from_graph_state(state)
    route = route_from_graph_state(state)
    skill_context = skill_context_from_graph_state(state)
    round_id = safe_int(state_value(state, "round_id", 0), 0)
    active_tools = list(state_value(state, "active_tools", []) or []) or select_active_tools(agent, route, parsed)
    active_tools = _ensure_helper_tool(agent, active_tools)
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="proof_reasoning",
        active_tools=active_tools,
        loaded_tools=active_tools,
    )
    solve_state["used_reasoning_rounds"] = safe_int(solve_state.get("used_reasoning_rounds"), 0) + 1
    llm_context = progress_context.build_message_context(
        {**state, "solve_state": solve_state},
        parsed=parsed,
        route=route,
        rule_context=rule_context,
        active_tools=active_tools,
<<<<<<< HEAD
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
=======
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
    )
    llm_context["M_compact"]["proof_feedback"] = str(
        state_value(state, "proof_repair_hint", "") or ""
    ).strip()
    prompt = _build_prompt(
<<<<<<< HEAD
        state,
        solve_state,
        parsed,
        route,
        skill_context,
        active_tools,
        llm_context=llm_context,
        staged_reasoning=staged_reasoning,
        integrating=integrating,
=======
        state, solve_state, parsed, route, rule_context, active_tools, llm_context=llm_context
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
    )

    response: ModelResponse | None = None
    request_error = ""
    native_tools = False
    native_history = list(state_value(state, "conversation_messages", []) or [])
    try:
        assistant_prefix = ""
        kwargs: Dict[str, Any] = {
            "temperature": float(agent.config.policy_temperature),
            "max_tokens": int(agent.config.policy_max_tokens),
            "top_p": 1.0,
            "top_k": 50,
            "min_p": 0.0,
            "enable_thinking": not bool(agent.config.intern_s_disable_thinking_for_tools),
        }
        math_tools: list[Dict[str, Any]] = []
        if agent.config.enable_dynamic_tools and active_tools:
            math_tools = agent.tool_dispatcher.openai_tools_for_names(active_tools)
        # Fallback is controller-owned and is intentionally hidden from the
        # normal proof-reasoning turn.
        tools = [
            *math_tools,
            *control_tools.control_tool_schemas(["submit_answer", "request_reroute"]),
        ]
        native_tools = bool(agent.openai_proof_reason_llm.supports_native_tools())
        if tools:
            kwargs["tools"] = tools
            if native_tools:
                kwargs["tool_choice"] = "required"
        if not tools or not native_tools:
            assistant_prefix = "{\n"
            kwargs["assistant_prefix"] = assistant_prefix
        response = agent.openai_proof_reason_llm(
            prompt,
            conversation_messages=native_history if native_tools else None,
            **kwargs,
        )
        if assistant_prefix and not response.tool_calls:
            response.content = complete_prefilled_json(response.content)
        if native_tools and response.tool_calls:
            native_history = conversation.append_turn(
                native_history,
                user_content="Advance the current proof with one registered action.",
                response=response,
                max_messages=6,
                max_chars=min(16000, int(agent.config.max_conversation_chars)),
            )
        artifact = _response_artifact(response)
    except Exception as exc:
        request_error = f"{type(exc).__name__}: {exc}"
        artifact = _empty_artifact("model_request_failed")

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
    proof_parts = proof_parts_from_conclusions(action_request.conclusions)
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
        # Proof workflow follows the same compact previous-step state policy.
        conversation_messages=native_history if native_tools else [],
        errors=[protocol_error] if protocol_error else [],
        model_request_error=request_error,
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
                    "error_code": error_code,
                    "model": model_response_trace(response),
                },
            }
        ],
    }


def after_proof_reason(agent: Any, state: Dict[str, Any]) -> str:
    remaining = dict(state_value(state, "remaining_budget", {}) or {})
    remaining_reroutes = safe_int(remaining.get("reroutes"), 0)
    action_error = state_value(state, "action_request_error", {}) or {}
    if isinstance(action_error, dict) and action_error:
        if action_error.get("error_code") == "TOOL_NOT_ACTIVE" and remaining_reroutes > 0:
            return "reroute"
        if action_error.get("error_code") == "TOOL_NOT_FOUND":
            return "proof_recover"
        return "proof_recover"

    action = str(state_value(state, "policy_action", "") or "").strip().lower()
    if action == "call_tools":
        pending = list(state_value(state, "pending_tool_requests", []) or [])
        return "execute" if pending else "proof_recover"
    if action == "submit_answer":
        return "proof_precheck" if agent.config.enable_verifier else "proof_finalize"
    if action == "request_reroute":
        request = state_value(state, "policy_reroute_request", {}) or {}
        if isinstance(request, dict) and not _reroute_has_global_tool(agent, request):
            return "proof_recover"
        return "reroute" if remaining_reroutes > 0 else "proof_recover"
    if action == "handoff_to_fallback":
        return "proof_recover"
    return "proof_recover"


def _reroute_has_global_tool(agent: Any, request: Dict[str, Any]) -> bool:
    tool_name = str(request.get("tool_name") or request.get("tool") or "").strip()
    if tool_name:
        return bool(agent.tool_dispatcher.has_available_tool(tool_name))
    capability = str(request.get("capability") or "").strip()
    if not capability:
        return False
    return bool(agent.tool_dispatcher.matching_tool_names([capability], limit=1))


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
) -> str:
    payload = llm_context or progress_context.build_message_context(
        {**state, "solve_state": solve_state},
        parsed=parsed,
        route=route,
        skill_context=skill_context,
        active_tools=active_tools,
    )
    payload.setdefault("M_compact", {})["proof_feedback"] = str(
        state_value(state, "proof_repair_hint", "") or ""
    ).strip()
    return (
        "根据当前证明状态推进最关键的未完成目标，并保留已经验证的工具结果和有效推导。"
        "采用策略规划与证明核验解耦：本轮先判断需要哪些数学上有信息量的中间命题，再证明其中尚未验证的节点；"
        "已在verified_conclusions中的引理不可无故改写，只修复failed结论及其后代。"
        "对非平凡证明先在内部建立最小引理依赖图：把结论拆成必要且可独立核验的引理，"
        "为每个引理设置稳定的conclusion_id（如lemma_1），只在depends_on中引用已经给出的ID，"
        "最后用conclusion_id=final的结论闭合原题；多小问可分别使用final_part_1等ID。"
        "证明中的可执行计算优先调用本轮匹配工具；没有直接匹配的确定性工具，或此前工具失败且无法有效重试时，"
        "调用solve_local_goal处理自包含的局部引理或证明缺口。只有当前能力域明显错误时才请求重路由；"
        "不得用ring、omega或数值枚举等局部自动化成功冒充全局策略；证明完整时再提交statement与proof；"
        "提交前检查每个定理前提、依赖闭包、必要/充分方向、"
        "退化边界以及构造的全部约束。本轮允许调用一个或多个互不依赖的必要工具。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def _response_artifact(response: ModelResponse) -> Dict[str, Any]:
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
    raw = response.content or ""
    data = mathmcp_protocol.extract_json_object(raw)
    if not isinstance(data, dict):
        return _empty_artifact("no_valid_proof_action_json", raw)
    return {
        **data,
        "action_explicit": bool(str(data.get("action") or "").strip()),
        "parse_ok": True,
        "raw_response": raw,
    }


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
