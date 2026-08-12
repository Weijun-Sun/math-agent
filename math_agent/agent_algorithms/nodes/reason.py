# Intern 推理节点：每次调用一次模型并生成一个受控 原生动作协议 动作。
from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.nodes import answer_compiler
from math_agent.agent_algorithms.presentation import localize_public_data
from math_agent.agent_algorithms.nodes import reason_actions as actions
from math_agent.agent_algorithms.nodes import reason_control_tools as control_tools
from math_agent.agent_algorithms.nodes import reason_progress_context as progress_context
from math_agent.agent_algorithms.nodes import reason_protocol as action_parser
from math_agent.agent_algorithms.nodes import reason_tool_transactions as tool_transactions
from math_agent.agent_algorithms.schemas.model_response_adapter import ModelResponse
from .tool_selection import select_active_tools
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


REASON_SYSTEM_PROMPT = r"""
你是 Intern 循环求解系统的 Reasoning Controller。你的职责是依据当前 SolveState
选择下一步动作，不直接解完整原题，也不输出解释、证明或答案文本。

每轮必须且只能调用一个原生工具：
1. solve_local_goal：把当前 Step 的一个明确局部数学目标交给 Helper LLM。调用时必须提供
   local_goal、只含已知事实的 context 和 expected_output；不要规定 Helper 的推理方式。
2. solve_code_agent：只处理已经化为有界、自包含数值任务的计算。目标必须给出全部数据、
   公式、范围和条件。调用字段必须使用 calculation_task、verified_input_data、required_output、
   execution_constraints；返回值只是局部 Candidate，不能替代证明或数学判断。
3. submit_answer：提交已经完成且经过验证的最终答案。

工具边界：
- solve_code_agent 只能用于整数/有理数/计数/枚举/递推/矩阵值/图计数等确定性计算。
  不得让它选择定理、建模、做符号推导、解释缺失信息、完成证明或整道题。
- solve_local_goal 的 success 只产生 Candidate Artifact；默认 usable_as_premise=false，
  llm_returned 不等于 verified。除非步骤验证通过，不得把结果当作事实。

决策约束：
- 数学推理用 solve_local_goal，有界计算才可用 solve_code_agent。
- 不重复验证同一个局部结论；直接利用已有结论推进。题目全部完成后提交答案。
- 只有当前步骤目标完整满足时才调用 submit_step_result；不得用它提交猜想。
- 每轮只能有一个工具调用，不得并列调用，不规划后续步骤，不重复已完成工作。
- 输出只能是一个原生 Tool Call；不输出普通文本、Markdown 或手写 JSON。
"""


STAGED_REASON_SYSTEM_PROMPT = r"""
你是 Intern 分阶段求解系统的 Executor。你只推进 SolveState 中当前标记的一个
plan step，不提前解决后续步骤，也不直接结束整道题。

可用动作：
1. solve_local_goal：委派当前步骤的一个明确局部数学目标，提供必要事实和期望产物。
2. solve_code_agent：处理当前步骤内有界且自包含的确定性计算。
3. submit_step_result：当前步骤目标满足后提交可被后续步骤引用的具体结论。

约束：
- submit_step_result 提交的是步骤候选结论；若是最后一步，result 必须包含绑定目标的
  完整数学解答，之后由 Harness 整理并调用 submit_answer。
- 规划器给出的 input/expected-output 是未验证的任务提示；当前 goal、依赖产物和工具证据
  才是本轮事实依据。
- 不重复已成功且 usable 的工具结果，不提前处理后续步骤。
- 工具失败时按 recommended_action 修正参数、缩小目标或改用 solve_local_goal。
- 结论应具体、完整，并覆盖当前步骤的成功标准。

每轮只执行一个最有价值的动作。输出只能是原生 Tool Call，不输出解释、Markdown 或手写 JSON。
"""


def reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """只执行一轮模型调用，并提交其提议动作。"""

    parsed = parsed_problem_from_graph_state(state)
    route = route_from_graph_state(state)
    skill_context = skill_context_from_graph_state(state)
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
    active_tools = _narrow_tools_for_current_step(
        agent,
        active_tools,
        solve_state,
        staged_reasoning=staged_reasoning,
    )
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
    prompt = _build_reason_prompt(
        state={**state, "solve_state": solve_state},
        parsed=parsed,
        route=route,
        skill_context=skill_context,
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
        math_tools = agent.tool_dispatcher.native_tools_for_names(active_tools)
        # 回退路径由控制器管理，并刻意对正常推理轮次隐藏。主循环必须使用数学工具或助手。
        tools = [
            *math_tools,
            *control_tools.control_tool_schemas(control_names),
        ]
        if tools:
            request_kwargs["tools"] = tools
        if not tools:
            raise RuntimeError("reasoning turns require at least one native tool")
        reason_llm = (
            getattr(agent, "intern_step_reason_llm", None)
            if staged_reasoning
            else None
        ) or agent.intern_reason_llm
        response = reason_llm(prompt, **request_kwargs)
        artifact = _parse_model_action(response, route)
    except Exception as exc:  # 模型传输故障可以由控制器恢复。
        request_error = f"{type(exc).__name__}: {exc}"
        artifact = _empty_artifact(route, parse_error="model_request_failed", raw_response="")

    if request_error:
        # 传输故障没有产生数学动作，应返还本轮预算，避免瞬时接口延迟耗尽求解预算。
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
        except Exception as exc:  # 保留原始的带类型协议故障。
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

    reroute_request = action_request.reroute or {}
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
        # 下一轮只发送紧凑的求解进度状态。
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
    """只根据状态选择下一条图边，不执行任何业务逻辑。"""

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
        # 直接重试同一分阶段步骤。恢复或重新路由用于错误路线或协议问题，
        # 不用于瞬时模型传输故障。
        return "reason"
    if request_error and request_failures >= max(1, max_request_failures):
        if has_working_facts:
            return _answer_destination(agent)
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
    # 达到预算上限的轮次可能已经包含唯一有效的推进动作，应先执行并提交，再应用停止策略。
    progress_action = action in {"call_tools", "submit_step_result", "submit_answer"}
    if (
        (max_rounds > 0 and used_rounds >= max_rounds)
        or (total_limit > 0 and total_used >= total_limit)
    ) and not progress_action:
        if candidates or has_working_facts:
            return _answer_destination(agent)
        return "finalize"

    if action_error:
        if _protocol_failure_exhausted(
            action_error,
            safe_int(state_value(state, "action_failure_streak", 0), 0),
        ):
            # 运行时协议故障停在活动图前沿，不得调用未经验证的整题回退路径。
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
            # submit_step_result 已是经过校验的原生协议。应保留其精确数学内容供校验，
            # 中间格式化器不得缩短或改写证明。
            return "commit_step"
        return "recover"
    if action == "submit_answer":
        return _answer_destination(agent) if final_submission_ready(state) else "recover"
    if action == "request_reroute":
        request = state_value(state, "policy_reroute_request", {}) or {}
        if not isinstance(request, dict) or not _reroute_has_capability(request):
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
    chinese_error = localize_public_data(error)
    return (
        "当前只修复动作协议。请只返回一个原生函数调用，不要输出解释文字。"
        f"允许调用的函数名称：{names}。"
        f"校验错误：{json.dumps(chinese_error, ensure_ascii=False, default=str)}。"
        "请修复原本想执行的调用，不要添加新的数学结论。"
        f"上一次被截断或无效的响应：{str(raw_response or '')[:2000]}"
    )


def _reroute_has_capability(request: Dict[str, Any]) -> bool:
    return bool(str(request.get("capability") or "").strip())


def _build_reason_prompt(
    *,
    state: Dict[str, Any],
    parsed: Any,
    route: Any,
    skill_context: Any,
    active_tools: list[str],
    llm_context: Dict[str, Any] | None = None,
    staged_reasoning: bool = False,
    integrating: bool = False,
) -> str:
    payload = llm_context or progress_context.build_message_context(
        state,
        parsed=parsed,
        route=route,
        skill_context=skill_context,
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
                "不得只提交缺少依据的裸答案。"
            )
    elif integrating:
        instruction = "整合所有已完成步骤和它们的产物，形成并提交原题的完整最终答案。"
    else:
        instruction = "根据下面的当前求解状态推进当前最关键的未完成目标。"
    helper_available = "solve_local_goal" in active_tools
    code_agent_available = "solve_code_agent" in active_tools
    no_math_tool_instruction = (
        "本轮没有可用的数学工具。不要请求工具，直接提交当前步骤结果。"
        if staged_reasoning and not active_tools
        else ""
    )
    tool_instruction = ""
    if helper_available:
        tool_instruction += (
            "需要处理自包含的局部数学目标、引理或推导缺口时，调用 solve_local_goal；"
            "同一目标已有可用结果时不要重复调用。"
        )
    if code_agent_available:
        tool_instruction += (
            "需要边界明确且输入完备的有限枚举、符号计算或数值计算时，调用 "
            "solve_code_agent；不要把证明、建模或整题规划委托给它。"
        )
    return (
        instruction
        + no_math_tool_instruction
        + (
            "上下文字段契约：Q_problem 包含抽取后的数学元数据、全部变量、条件和硬约束，"
            "但不包含原始题面或根目标；K_known_conditions 包含题面条件和已完成步骤产生的已验证条件，"
            "只能把其中列出的项目作为前提，不得把未验证候选当作条件；P_current_step 是本轮唯一允许处理的"
            "子问题；W_working_memory 包含当前步骤已经得到的中间结果，后续轮次必须复用，不得重复推理或计算；"
            "R_recent 只包含最近两条工具进展摘要，并标明最新更新。"
        )
        + tool_instruction
        + "工具失败时根据本轮返回的错误代码修正参数或缩小当前目标，不要原样重复失败请求。"
        "当前步骤目标完整且已验证时才提交步骤结果；整题完成且通过最终校验时才提交答案。"
        "本轮必须且只能调用一个工具。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def final_submission_ready(state: Dict[str, Any]) -> bool:
    """只有完整计划验证通过后才返回真。"""

    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return bool(
        isinstance(solve_state, dict)
        and solve_state.get("final_submission_ready") is True
        and str(solve_state.get("final_verification_status") or "").lower() == "passed"
        and not str(state_value(state, "current_step_id", "") or "").strip()
    )


def _ensure_helper_tool(agent: Any, active_tools: list[str]) -> list[str]:
    """保留路由工具，并始终向推理过程暴露本地 LLM 助手。"""

    names = list(dict.fromkeys(str(name).strip() for name in active_tools if str(name).strip()))
    helper_name = "solve_local_goal"
    if not agent.tool_dispatcher.has_available_tool(helper_name):
        return names
    if helper_name in names:
        return names
    # 路由选择为助手预留一个位置，同时修复过期状态。
    return [*names[:7], helper_name]


def _narrow_tools_for_current_step(
    agent: Any,
    active_tools: list[str],
    solve_state: Dict[str, Any],
    *,
    staged_reasoning: bool,
) -> list[str]:
    """按当前步骤类型只暴露一个数学工具，减少模型的无效选择。"""

    if not staged_reasoning:
        return list(dict.fromkeys(active_tools))
    plan_state = solve_state.get("plan_state", {})
    if not isinstance(plan_state, dict):
        return list(dict.fromkeys(active_tools))
    step_id = str(solve_state.get("current_step_id") or plan_state.get("current_step_id") or "").strip()
    steps = plan_state.get("steps", {})
    step = steps.get(step_id, {}) if isinstance(steps, dict) else {}
    task_type = str(step.get("task_type") or "").strip().lower() if isinstance(step, dict) else ""
    if task_type in {"compute", "enumerate", "deterministic_batch"}:
        preferred = "solve_code_agent"
    else:
        preferred = "solve_local_goal"
    if preferred in active_tools and agent.tool_dispatcher.has_available_tool(preferred):
        return [preferred]
    return list(dict.fromkeys(active_tools))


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
        if len(response.tool_calls) != 1:
            artifact = _empty_artifact(
                route,
                parse_error="multiple_tool_calls_not_allowed",
                raw_response=response.content or "",
            )
            artifact["model_response"] = response.to_dict()
            return artifact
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
    request = actions.build_action_request(data)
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
    tool_calls = [
        {
            "request_id": call.get("request_id", ""),
            "tool_name": call.get("tool_name", ""),
            "arguments": call.get("arguments", {}),
        }
        for call in request.tool_calls
    ]
    return {
        "action": request.action,
        "action_explicit": bool(str(data.get("action") or "").strip()),
        "conclusions": conclusions,
        "step_result": dict(request.step_result) if isinstance(request.step_result, dict) else None,
        "tool_calls": tool_calls,
        "reroute": request.reroute,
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
        "tool_calls": [],
        "reroute": None,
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
    declared = actions.normalize_conclusion_type(conclusion.get("conclusion_type")) or "logical"
    route_hint = actions.route_conclusion_type_hint(route.subfield)
    if declared == "logical" and route_hint in actions.CONCLUSION_TYPES_REQUIRING_EVIDENCE:
        return route_hint
    return declared


def _tool_hints(route: Any, parsed: Any) -> list[str]:
    values = [
        *route.tools,
        *route.methods,
        parsed.subject,
    ]
    return [str(value) for value in values if str(value).strip()]


def _max_tokens_for_route(agent: Any, route: Any) -> int:
    return int(agent.config.reason_max_tokens)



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
