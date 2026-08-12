# Intern 工具执行节点：只执行 Reason 节点提交的工具请求，并把结果写回 ToolEvidence 与 tool_feedback。
from __future__ import annotations

import json
import hashlib
from typing import Any, Dict, List

from math_agent.agent_algorithms.knowledge_state import record_evidence
from math_agent.agent_algorithms.nodes.plan_models import plan_state_from_dict
from math_agent.agent_algorithms.nodes.plan_failure_ledger import record_failed_strategy
from .tool_selection import select_active_tools
from . import reason_conversation as conversation
from . import reason_tool_transactions as tool_transactions
from ..state import (
    NodeResult,
    commit_tool_evidence,
    merge_solve_state,
    parsed_problem_from_graph_state,
    route_from_graph_state,
    state_value,
)


def execute_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    parsed = parsed_problem_from_graph_state(state)
    route = route_from_graph_state(state)
    active_tools = list(state_value(state, "active_tools", []) or []) or select_active_tools(agent, route, parsed)
    evidence_step_id = str(state_value(state, "current_step_id", "") or "").strip()
    pending_requests = state_value(state, "pending_tool_requests", [])
    if not isinstance(pending_requests, list):
        pending_requests = []

    transaction_state = dict(state.get("solve_state", {}) or {})
    executed_ids = {
        str(item)
        for item in state_value(state, "executed_tool_request_ids", [])
        if str(item).strip()
    }
    fresh_requests: List[Dict[str, Any]] = []
    for request in pending_requests:
        if not isinstance(request, dict):
            continue
        request_id = str(request.get("id") or request.get("request_id") or request.get("tool_name") or "").strip()
        if not request_id:
            continue
        fresh_requests.append(request)
        executed_ids.add(request_id)

    prepared_requests = _prepare_tool_requests(
        fresh_requests,
        state,
        parsed,
    )
    reuse_requests = [
        request for request in prepared_requests
        if str(request.get("reuse_transaction_id") or "").strip()
    ]
    new_requests = [
        request for request in prepared_requests
        if not str(request.get("reuse_transaction_id") or "").strip()
    ]
    allowed_step_calls = _remaining_step_tool_calls(agent, state, evidence_step_id)
    executable_candidates, blocked_results = _filter_failed_retries(
        new_requests,
        state,
        step_id=evidence_step_id,
    )
    executable_requests = (
        executable_candidates
        if allowed_step_calls is None
        else executable_candidates[:allowed_step_calls]
    )
    executable_requests, protocol_blocked_results = _precheck_requests(
        agent,
        executable_requests,
        active_tools=active_tools,
        state=state,
    )
    budget_blocked_results = [
        _blocked_tool_result(
            request,
            error_code="BUDGET_EXHAUSTED",
            error_type="step_tool_budget_exhausted",
            message="当前步骤已经没有剩余工具调用次数。",
        )
        for request in (
            []
            if allowed_step_calls is None
            else executable_candidates[allowed_step_calls:]
        )
    ]
    transaction_map = dict(transaction_state.get("tool_transactions", {}) or {})
    for request in executable_requests:
        transaction_id = str(request.get("transaction_id") or "")
        transaction = transaction_map.get(transaction_id)
        if isinstance(transaction, dict):
            transaction_map[transaction_id] = tool_transactions.transition_transaction(
                transaction,
                "EXECUTING",
            )
    transaction_state["tool_transactions"] = transaction_map

    reuse_results = []
    for request in reuse_requests:
        transaction_id = str(request.get("reuse_transaction_id") or "")
        transaction = transaction_map.get(transaction_id)
        if isinstance(transaction, dict):
            reuse_results.append(
                tool_transactions.transaction_result_for_reuse(
                    transaction,
                    request_id=str(request.get("id") or request.get("request_id") or ""),
                )
            )
        else:
            reuse_results.append(
                _blocked_tool_result(
                    request,
                    error_code="HARNESS_INVARIANT_VIOLATION",
                    error_type="missing_reuse_transaction",
                    message="找不到可复用的幂等工具事务。",
                )
            )

    try:
        dispatcher_results = agent.tool_dispatcher.execute_many(
            executable_requests,
            active_tools=active_tools,
        )
    except Exception as exc:  # 分发器故障必须转换为带类型的结果。
        dispatcher_results = [
            _blocked_tool_result(
                request,
                error_code="TOOL_EXECUTION_FAILED",
                error_type="dispatcher_exception",
                message=f"工具调度器执行失败：{type(exc).__name__}：{exc}",
                retryable=True,
            )
            for request in executable_requests
        ]
    executed_results = _complete_dispatcher_results(
        executable_requests,
        dispatcher_results,
    )
    results = [
        *reuse_results,
        *blocked_results,
        *budget_blocked_results,
        *protocol_blocked_results,
        *executed_results,
    ]
    request_by_id = {
        str(request.get("id") or request.get("request_id") or ""): request
        for request in prepared_requests
        if isinstance(request, dict)
    }
    transaction_errors: list[Dict[str, Any]] = []
    for result in results:
        request = request_by_id.get(str(result.get("request_id") or ""), {})
        transaction_id = str(
            result.get("transaction_id")
            or request.get("transaction_id")
            or request.get("reuse_transaction_id")
            or ""
        ).strip()
        result["transaction_id"] = transaction_id
        if result.get("cached") and result.get("artifact_id"):
            continue
        transaction_state, artifact, materialize_error = tool_transactions.materialize_transaction(
            transaction_state,
            transaction_id,
            result,
        )
        if artifact:
            result["artifact_id"] = artifact["artifact_id"]
        if materialize_error:
            transaction_errors.append(materialize_error)
            result["error_code"] = materialize_error.get("error_code", "")
        transaction = dict(
            transaction_state.get("tool_transactions", {}) or {}
        ).get(transaction_id, {})
        if isinstance(transaction, dict) and str(transaction.get("status") or "") == "FAILED":
            result["status"] = "failed"
            result["error_code"] = str(
                transaction.get("error_code")
                or result.get("error_code")
                or _canonical_result_error_code(result)
            )
        elif str(result.get("status") or "").lower() == "failed":
            result["error_code"] = str(
                result.get("error_code") or _canonical_result_error_code(result)
            )

    tool_transactions.enforce_tool_transaction_invariants(
        transaction_state,
        additional_errors=transaction_errors,
    )
    transaction_state["tool_transaction_errors"] = transaction_errors
    transaction_state["tool_transaction_metrics"] = (
        tool_transactions.transaction_metrics(transaction_state)
    )
    model_visible_results = [_model_visible_result(result) for result in results]
    counterexamples = list(state_value(state, "counterexamples", []) or [])
    failed_strategy_entries = list(state_value(state, "failed_strategies", []) or [])
    failed_strategy_ledger = list(state_value(state, "failed_strategy_ledger", []) or [])
    current_step_goal = ""
    current_plan = plan_state_from_dict(state_value(state, "plan_state", {}))
    current_step = current_plan.steps.get(evidence_step_id)
    if current_step is not None:
        current_step_goal = str(current_step.goal or "")
    for result in model_visible_results:
        counterexample = _counterexample_from_tool_result(result)
        if not counterexample:
            continue
        counterexamples.append({
            "type": "tool_counterexample",
            "step_id": evidence_step_id,
            "tool_name": str(result.get("tool_name") or ""),
            "counterexample": counterexample,
            "request_id": str(result.get("request_id") or ""),
        })
        method = str(result.get("tool_name") or "").strip()
        hypothesis = str(state_value(state, "active_hypothesis", "") or "").strip()
        failed_strategy_entries = record_failed_strategy(
            failed_strategy_entries,
            method=method,
            hypothesis=hypothesis,
            goal=current_step_goal,
            reason="deterministic counterexample from tool output",
            counterexample=counterexample,
            step_id=evidence_step_id,
            round_id=int(state_value(state, "round_id", 0) or 0),
        )
        failed_strategy_ledger = record_failed_strategy(
            failed_strategy_ledger,
            method=method,
            hypothesis=hypothesis,
            goal=current_step_goal,
            reason="deterministic counterexample from tool output",
            counterexample=counterexample,
            step_id=evidence_step_id,
            round_id=int(state_value(state, "round_id", 0) or 0),
        )
    previous_feedback = list(state_value(state, "tool_feedback", []) or [])
    tool_feedback = previous_feedback + model_visible_results
    solve_progress = list(state_value(state, "solve_progress", []) or [])
    solve_progress.extend(
        _progress_steps_from_results(
            prepared_requests,
            model_visible_results,
            len(solve_progress),
            round_id=int(state_value(state, "round_id", 0) or 0) + 1,
            step_id=evidence_step_id,
        )
    )

    working_memory = _update_working_memory(
        state_value(state, "working_memory", {}),
        solve_progress,
        step_id=evidence_step_id,
    )

    solve_state = merge_solve_state(
        transaction_state,
        current_phase="execute",
        active_tools=active_tools,
        loaded_tools=active_tools,
        tool_feedback=tool_feedback,
        executed_tool_request_ids=sorted(executed_ids),
        round_id=int(state_value(state, "round_id", 0) or 0) + 1,
        tool_round_id=int(state_value(state, "tool_round_id", 0) or 0) + 1,
        # 保留原生助手工具调用，并按 request_id 配对结果。
        conversation_messages=conversation.append_tool_results(
            list(state_value(state, "conversation_messages", []) or []),
            model_visible_results,
            max_messages=6,
            max_chars=256 * 1024,
        ),
        solve_progress=solve_progress,
        working_memory=working_memory,
        step_tool_call_counts=_updated_step_tool_counts(
            state, evidence_step_id, len(executable_requests)
        ),
        stagnant_rounds=_updated_stagnant_rounds(
            state, evidence_step_id, model_visible_results
        ),
        counterexamples=counterexamples[-32:],
        failed_strategies=failed_strategy_entries,
        failed_strategy_ledger=failed_strategy_ledger,
    )

    tool_evidence: List[Dict[str, Any]] = []
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    solution_graph = solve_state.get("solution_graph", {})
    for index, result in enumerate(model_visible_results, start=1):
        status = str(result.get("status") or "failed").strip().lower()
        request = request_by_id.get(str(result.get("request_id") or ""), {})
        arguments = request.get("arguments", {}) if isinstance(request, dict) else {}
        if not isinstance(arguments, dict):
            arguments = {}
        subproblem = (
            arguments.get("calculation_task")
            or arguments.get("local_goal")
            or arguments.get("expression")
            or arguments.get("problem")
            or result.get("tool_name")
        )
        raw_result = result.get("result")
        result_status = (
            str(raw_result.get("status") or "").strip().lower()
            if isinstance(raw_result, dict)
            else ""
        )
        # 两个暴露工具都由模型辅助，其输出在步骤校验器独立接受前始终只是候选产物。
        solve_state, tool_record = commit_tool_evidence(
            solve_state,
            request_id=str(result.get("request_id") or f"tool_{index}"),
            step_id=evidence_step_id,
            request_key=_request_key(request),
            source={"type": "tool", "name": result.get("tool_name", "")},
            status=status,
            result=result.get("result"),
            subproblem=str(subproblem or "").strip(),
            result_type=str(result.get("result_type") or ""),
            verified=False,
            usable=False,
            result_status=result_status,
            error=str(result.get("message") or result.get("error") or ""),
            error_type=str(result.get("error_type") or ""),
            retryable=bool(result.get("retryable", False)),
            phase="execute",
            count_tool_call=bool(result.get("executed", True)),
            artifact_id=str(result.get("artifact_id") or ""),
            transaction_id=str(result.get("transaction_id") or ""),
            idempotency_key=str(request.get("idempotency_key") or ""),
            tool_call_id=str(request.get("tool_call_id") or result.get("request_id") or ""),
            error_code=str(result.get("error_code") or ""),
        )
        tool_evidence.append(tool_record)
        solution_graph = record_evidence(
            solution_graph,
            evidence_id=str(tool_record.get("tool_id") or ""),
            step_id=evidence_step_id,
            plan_version=plan.version,
            tool_name=str(result.get("tool_name") or ""),
            status=status,
            usable=bool(tool_record.get("usable")),
        )

    solve_state = merge_solve_state(solve_state, solution_graph=solution_graph)

    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "execute",
                "event_type": "tools_executed",
                "content": {
                    "round": int(state_value(state, "round_id", 0) or 0),
                    "active_tools": active_tools,
                    "requests": prepared_requests,
                    "results": results,
                    "model_visible_results": model_visible_results,
                    "skipped_duplicate_count": max(0, len(pending_requests) - len(fresh_requests)),
                    "blocked_failed_retry_count": len(blocked_results),
                    "reused_transaction_count": len(reuse_results),
                    "transaction_error_count": len(transaction_errors),
                    "transactions": [
                        {
                            "transaction_id": result.get("transaction_id", ""),
                            "artifact_id": result.get("artifact_id", ""),
                            "request_id": result.get("request_id", ""),
                            "status": result.get("status", ""),
                            "error_code": result.get("error_code", ""),
                        }
                        for result in model_visible_results
                    ],
                    "context": {"solve_progress_count": len(solve_progress)},
                },
            }
        ],
    }


def _prepare_tool_requests(
    requests: List[Dict[str, Any]],
    state: Dict[str, Any],
    parsed: Any,
) -> List[Dict[str, Any]]:
    """让 MCP 提供稳定的规划上下文，而不依赖模型复制。"""

    solve_state = state.get("solve_state", {}) or {}
    if not isinstance(solve_state, dict):
        solve_state = {}
    prepared: List[Dict[str, Any]] = []
    for request in requests:
        item = dict(request)
        arguments = dict(item.get("arguments") or {}) if isinstance(item.get("arguments"), dict) else {}
        item["arguments"] = arguments
        prepared.append(item)
    return prepared


def _request_key(request: Dict[str, Any]) -> str:
    """为一个具体工具请求返回稳定指纹。"""

    return json.dumps(
        {
            "tool_name": str(request.get("tool_name") or "").strip(),
            "arguments": request.get("arguments", {}),
        },
        ensure_ascii=False,
        sort_keys=True,
        default=str,
    )


def _filter_failed_retries(
    requests: List[Dict[str, Any]],
    state: Dict[str, Any],
    *,
    step_id: str,
) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """只阻止来自同一活动步骤的重复失败。"""

    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    records = solve_state.get("tool_evidence", {}) if isinstance(solve_state, dict) else {}
    attempts: dict[str, list[Dict[str, Any]]] = {}
    if isinstance(records, dict):
        for record in records.values():
            if not isinstance(record, dict):
                continue
            if str(record.get("step_id") or "").strip() != str(step_id or "").strip():
                continue
            key = str(record.get("request_key") or "").strip()
            if key and str(record.get("status") or "").strip().lower() == "failed":
                attempts.setdefault(key, []).append(record)

    executable: List[Dict[str, Any]] = []
    blocked: List[Dict[str, Any]] = []
    for request in requests:
        key = _request_key(request)
        failures = attempts.get(key, [])
        has_non_retryable = any(not bool(item.get("retryable")) for item in failures)
        if not failures or (not has_non_retryable and len(failures) < 2):
            executable.append(request)
            continue
        blocked.append(
            {
                "request_id": str(
                    request.get("id")
                    or request.get("request_id")
                    or request.get("tool_name")
                    or ""
                ),
                "tool_name": str(request.get("tool_name") or ""),
                "status": "failed",
                "result": None,
                "message": (
                    "当前步骤中相同的工具请求已经失败；请修改参数或改用其他方法。"
                ),
                "error_type": "duplicate_failed_request",
                "retryable": False,
                "request_key": key,
                "executed": False,
                "transaction_id": str(request.get("transaction_id") or ""),
            }
        )
    return executable, blocked


def _blocked_tool_result(
    request: Dict[str, Any],
    *,
    error_code: str,
    error_type: str,
    message: str,
    retryable: bool = False,
) -> Dict[str, Any]:
    return {
        "request_id": str(
            request.get("id")
            or request.get("request_id")
            or request.get("tool_name")
            or ""
        ),
        "tool_name": str(request.get("tool_name") or ""),
        "status": "failed",
        "result": None,
        "message": str(message or "工具请求失败。"),
        "error": str(message or "工具请求失败。"),
        "error_type": str(error_type or "tool_execution_failed"),
        "error_code": str(error_code or "TOOL_EXECUTION_FAILED"),
        "retryable": bool(retryable),
        "executed": False,
        "transaction_id": str(request.get("transaction_id") or ""),
    }


def _precheck_requests(
    agent: Any,
    requests: List[Dict[str, Any]],
    *,
    active_tools: List[str],
    state: Dict[str, Any],
) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """在分发工具前拒绝格式错误或非活动请求。

    分发器仍是执行与模式校验的唯一负责人；此轻量关卡只强制执行活动工具边界，
    并检查当前步骤所需的请求结构。
    """

    accepted: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    for request in requests:
        tool_name = str(request.get("tool_name") or request.get("name") or "").strip()
        arguments = request.get("arguments")
        if tool_name not in set(active_tools):
            rejected.append(
                _blocked_tool_result(
                    request,
                    error_code="TOOL_NOT_ACTIVE",
                    error_type="tool_not_active",
                    message="该工具当前没有为本题启用。",
                )
            )
            continue
        if not isinstance(arguments, dict):
            rejected.append(
                _blocked_tool_result(
                    request,
                    error_code="INVALID_ARGUMENTS",
                    error_type="arguments_must_be_object",
                    message="工具参数必须是对象。",
                )
            )
            continue
        accepted.append(request)
    return accepted, rejected


def _complete_dispatcher_results(
    requests: List[Dict[str, Any]],
    results: Any,
) -> List[Dict[str, Any]]:
    """保证每个发送到分发器的请求都有一个显式结果。"""

    result_list = [dict(item) for item in results or [] if isinstance(item, dict)]
    by_request_id = {
        str(item.get("request_id") or ""): item
        for item in result_list
        if str(item.get("request_id") or "")
    }
    completed: List[Dict[str, Any]] = []
    for request in requests:
        request_id = str(request.get("id") or request.get("request_id") or "")
        result = by_request_id.get(request_id)
        if result is None:
            result = _blocked_tool_result(
                request,
                error_code="TOOL_RESULT_MISSING",
                error_type="tool_result_missing",
                message="工具调度器没有为已校验的请求返回结果。",
                retryable=True,
            )
        else:
            result.setdefault("executed", True)
            result.setdefault("transaction_id", str(request.get("transaction_id") or ""))
        completed.append(result)
    return completed


def _canonical_result_error_code(result: Dict[str, Any]) -> str:
    explicit = str(result.get("error_code") or "").strip().upper()
    if explicit:
        return explicit
    return {
        "duplicate_failed_request": "TOOL_DUPLICATE_FAILED_REQUEST",
        "tool_result_missing": "TOOL_RESULT_MISSING",
        "step_tool_budget_exhausted": "BUDGET_EXHAUSTED",
        "tool_not_allowed": "TOOL_NOT_FOUND",
        "tool_not_active": "TOOL_NOT_ACTIVE",
        "invalid_arguments": "INVALID_ARGUMENTS",
        "arguments_must_be_object": "INVALID_ARGUMENTS",
        "arguments_must_be_json_serializable": "INVALID_ARGUMENTS",
    }.get(
        str(result.get("error_type") or "").strip().lower(),
        "TOOL_EXECUTION_FAILED",
    )


def _remaining_step_tool_calls(agent: Any, state: Dict[str, Any], step_id: str) -> int | None:
    limits = int(getattr(getattr(agent, "config", None), "max_step_tool_calls", -1))
    if limits < 0:
        return None
    counts = state_value(state, "step_tool_call_counts", {}) or {}
    used = int(counts.get(step_id, 0) or 0) if isinstance(counts, dict) else 0
    return max(0, limits - used)


def _updated_step_tool_counts(state: Dict[str, Any], step_id: str, increment: int) -> dict[str, int]:
    counts = dict(state_value(state, "step_tool_call_counts", {}) or {})
    counts[step_id] = int(counts.get(step_id, 0) or 0) + max(0, int(increment))
    return counts


def _updated_stagnant_rounds(
    state: Dict[str, Any],
    step_id: str,
    results: List[Dict[str, Any]],
) -> dict[str, int]:
    rounds = dict(state_value(state, "stagnant_rounds", {}) or {})
    if not results:
        return rounds
    signature = hashlib.sha256(
        json.dumps(
            [
                {
                    "tool": item.get("tool_name", ""),
                    "status": item.get("status", ""),
                    "result": item.get("result", ""),
                }
                for item in results
            ],
            ensure_ascii=False,
            sort_keys=True,
            default=str,
        ).encode("utf-8")
    ).hexdigest()
    previous = rounds.get("__last_signature__", "")
    rounds[step_id] = int(rounds.get(step_id, 0) or 0) + 1 if signature == previous else 0
    state_last = signature
    # 调用方会单独存储此项，使签名在经过节点后仍然保留。
    rounds["__last_signature__"] = state_last
    return rounds


def _model_visible_result(result: Dict[str, Any]) -> Dict[str, Any]:
    return result


def _counterexample_from_tool_result(result: Dict[str, Any]) -> str:
    """只抽取明确的证伪信号；普通文字仍作为证据保留。"""

    raw = result.get("result")
    if isinstance(raw, dict):
        for key in ("counterexample", "counter_example", "falsifying_example"):
            value = str(raw.get(key) or "").strip()
            if value:
                return value
        if raw.get("valid") is False or str(raw.get("status") or "").casefold() in {
            "false", "falsified", "counterexample",
        }:
            return str(raw.get("message") or raw.get("details") or raw).strip()
    text = str(raw or result.get("message") or "").strip()
    lowered = text.casefold()
    if "counterexample" in lowered or "not monotonic" in lowered or "not decreasing" in lowered:
        return text
    return ""


def _progress_steps_from_results(
    requests: List[Dict[str, Any]],
    results: List[Dict[str, Any]],
    previous_count: int = 0,
    round_id: int = 0,
    step_id: str = "",
) -> List[Dict[str, Any]]:
    """追加简洁的已完成步骤，不保留原始模型消息。"""

    request_by_id = {
        str(request.get("id") or request.get("request_id") or ""): request
        for request in requests
        if isinstance(request, dict)
    }
    progress: List[Dict[str, Any]] = []
    for offset, result in enumerate(results, start=previous_count + 1):
        request = request_by_id.get(str(result.get("request_id") or ""), {})
        arguments = request.get("arguments", {}) if isinstance(request, dict) else {}
        if not isinstance(arguments, dict):
            arguments = {}
        tool_name = str(result.get("tool_name") or "").strip()
        goal = (
            arguments.get("calculation_task")
            or arguments.get("local_goal")
            or arguments.get("goal")
            or arguments.get("problem")
            or f"执行请求的操作：{tool_name}"
        )
        input_value = arguments.get("verified_input_data") or arguments.get("context") or {
            key: value
            for key, value in arguments.items()
            if key not in {"calculation_task", "local_goal", "goal", "problem"}
        }
        if not input_value:
            input_value = arguments.get("expression") or arguments
        raw_result = result.get("result")
        result_status = ""
        if isinstance(raw_result, dict):
            result_status = str(raw_result.get("status") or "").strip().lower()
        if isinstance(raw_result, dict) and "result" in raw_result:
            raw_result = raw_result.get("result")
        outer_status = str(result.get("status") or "failed").strip().lower()
        progress.append(
            {
                "step": offset,
                "step_id": str(step_id or "").strip(),
                "round_id": round_id,
                "request_id": str(result.get("request_id") or "").strip(),
                "goal": str(goal or "").strip(),
                "input": _result_text(input_value),
                "subproblem": str(goal or "").strip(),
                "tool_name": tool_name,
                "result": _result_text(raw_result, result.get("message")),
                "status": outer_status,
                "result_status": result_status,
                # 模型辅助输出只属于证据或候选产物，在独立验证前不能作为前提。
                "usable": outer_status == "success",
                "error_type": str(result.get("error_type") or "").strip(),
                "error": str(result.get("message") or result.get("error") or "").strip(),
                "retryable": bool(result.get("retryable", False)),
            }
        )
    return progress


def _update_working_memory(
    value: Any,
    solve_progress: List[Dict[str, Any]],
    *,
    step_id: str,
) -> Dict[str, Any]:
    """为活动规划步骤构建持久的中间工作区。"""

    memory = dict(value) if isinstance(value, dict) else {}
    current_id = str(step_id or memory.get("step_id") or "").strip()
    entries = [
        item for item in solve_progress
        if isinstance(item, dict)
        and (not current_id or str(item.get("step_id") or "") == current_id)
    ]
    derivations = []
    established_in_step = []
    hypothesis = list(memory.get("hypothesis", []) or [])
    failed_attempt = []
    for item in entries:
        derivation = {
            "round_id": item.get("round_id", item.get("step", 0)),
            "tool_name": item.get("tool_name", ""),
            "operation": item.get("subproblem") or item.get("goal", ""),
            "input": item.get("input", ""),
            "result": item.get("result", ""),
            "status": item.get("status", ""),
            "result_status": item.get("result_status", ""),
            "usable": bool(item.get("usable", False)),
            "error": item.get("error", ""),
        }
        derivations.append(derivation)
        if derivation["usable"] and str(derivation["result"]).strip():
            established_in_step.append(
                {
                    "id": f"T{len(established_in_step) + 1}",
                    "statement": str(derivation["result"]).strip(),
                    "trust_status": "established_in_step",
                    "usable_as_premise": True,
                    "source": derivation.get("tool_name") or "tool",
                }
            )
        elif str(derivation["result"]).strip() or str(derivation["error"]).strip():
            failed_attempt.append(
                {
                    "id": f"F{len(failed_attempt) + 1}",
                    "statement": str(
                        derivation["error"] or derivation["result"]
                    ).strip(),
                    "trust_status": "failed_attempt",
                    "usable_as_premise": False,
                    "source": derivation.get("tool_name") or "tool",
                }
            )
    memory.update(
        {
            "step_id": current_id,
            "derivations": derivations,
            "established_in_step": established_in_step,
            "hypothesis": hypothesis,
            "failed_attempt": failed_attempt,
            "last_update": derivations[-1] if derivations else {},
        }
    )
    return memory


def _result_text(result: Any, default: Any = "") -> str:
    """保持每个工具结果可读，包括值为假的结构化结果。"""

    if result is not None:
        if isinstance(result, (dict, list, tuple, bool, int, float)):
            return json.dumps(result, ensure_ascii=False, default=str)
        return str(result).strip()
    return str(default or "").strip()

