# OpenAI-Math 工具执行节点：只执行 Reason 节点提交的工具请求，并把结果写回 ToolEvidence 与 tool_feedback。
from __future__ import annotations

from typing import Any, Dict, List

<<<<<<< HEAD
from math_agent.agent_algorithms.openai_math.knowledge_state import record_evidence
from math_agent.tool_protocol import LocalToolRuntime, ToolProtocolError
from math_agent.agent_algorithms.openai_math.planning.models import plan_state_from_dict
from math_agent.agent_algorithms.openai_math.planning.failure_ledger import record_failed_strategy
=======
from math_agent.agent_algorithms.openai_math.reasoning import conversation

>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
from .route import select_active_tools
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
    pending_requests = state_value(state, "pending_tool_requests", [])
    if not isinstance(pending_requests, list):
        pending_requests = []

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
        if not request_id or request_id in executed_ids:
            continue
        fresh_requests.append(request)
        executed_ids.add(request_id)

    results = agent.tool_dispatcher.execute_many(
        fresh_requests,
        active_tools=active_tools,
    )
<<<<<<< HEAD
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
    executable_requests, protocol_blocked_results = _protocol_precheck_requests(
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
            message="the current Step has no remaining real tool calls",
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
                    message="the idempotent transaction cannot be found",
                )
            )

    try:
        dispatcher_results = agent.tool_dispatcher.execute_many(
            executable_requests,
            active_tools=active_tools,
        )
    except Exception as exc:  # Dispatcher failures must become typed results.
        dispatcher_results = [
            _blocked_tool_result(
                request,
                error_code="TOOL_EXECUTION_FAILED",
                error_type="dispatcher_exception",
                message=f"dispatcher failed: {type(exc).__name__}: {exc}",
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
=======
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
    previous_feedback = list(state_value(state, "tool_feedback", []) or [])
    tool_feedback = previous_feedback + results
    solve_progress = list(state_value(state, "solve_progress", []) or [])
    solve_progress.extend(_progress_steps_from_results(fresh_requests, results, len(solve_progress)))
    conversation_messages = conversation.append_tool_results(
        list(state_value(state, "conversation_messages", []) or []),
        results,
        max_messages=6,
        max_chars=min(16000, int(agent.config.max_conversation_chars)),
    )

    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="execute",
        active_tools=active_tools,
        loaded_tools=active_tools,
        tool_feedback=tool_feedback,
        executed_tool_request_ids=sorted(executed_ids),
        round_id=int(state_value(state, "round_id", 0) or 0) + 1,
        tool_round_id=int(state_value(state, "tool_round_id", 0) or 0) + 1,
        # Retain only the bounded native tool lifecycle; the complete reasoning
        # state is still represented by solve_progress rather than a transcript.
        solve_progress=solve_progress,
        conversation_messages=conversation_messages,
    )

    tool_evidence: List[Dict[str, Any]] = []
    for index, result in enumerate(results, start=1):
        status = str(result.get("status") or "failed").strip().lower()
        solve_state, tool_record = commit_tool_evidence(
            solve_state,
            request_id=str(result.get("request_id") or f"tool_{index}"),
            source={"type": "tool", "name": result.get("tool_name", "")},
            status=status,
            result=result.get("result"),
            result_type=str(result.get("result_type") or ""),
            verified=status == "success",
            error=str(result.get("message") or result.get("error") or ""),
            error_type=str(result.get("error_type") or ""),
            retryable=bool(result.get("retryable", False)),
            phase="execute",
            count_tool_call=True,
        )
        tool_evidence.append(tool_record)

    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "execute",
                "event_type": "tools_executed",
                "content": {
                    "round": int(state_value(state, "round_id", 0) or 0),
                    "active_tools": active_tools,
                    "requests": fresh_requests,
                    "results": results,
                    "skipped_duplicate_count": max(0, len(pending_requests) - len(fresh_requests)),
                    "context": {"solve_progress_count": len(solve_progress)},
                },
            }
        ],
    }


<<<<<<< HEAD
def _prepare_tool_requests(
    requests: List[Dict[str, Any]],
    state: Dict[str, Any],
    parsed: Any,
) -> List[Dict[str, Any]]:
    """Let MCP supply stable planner context instead of relying on model copying."""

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
    """Return a stable fingerprint for one concrete tool request."""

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
    """Block only repeated failures from the same active step."""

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
                    "identical tool request already failed in this step; "
                    "change the arguments or use a different method"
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
        "message": str(message or "tool request failed"),
        "error": str(message or "tool request failed"),
        "error_type": str(error_type or "tool_execution_failed"),
        "error_code": str(error_code or "TOOL_EXECUTION_FAILED"),
        "retryable": bool(retryable),
        "executed": False,
        "transaction_id": str(request.get("transaction_id") or ""),
    }


def _protocol_precheck_requests(
    agent: Any,
    requests: List[Dict[str, Any]],
    *,
    active_tools: List[str],
    state: Dict[str, Any],
) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Apply the strict local Tool Protocol before the legacy dispatcher.

    The legacy transaction layer remains the state owner. This precheck only
    normalizes and validates requests, so rejected requests cannot reach a
    callable and no second transaction store is introduced.
    """

    registry_factory = getattr(agent.tool_dispatcher, "local_tool_registry", None)
    if not callable(registry_factory) or not requests:
        return requests, []
    validator = LocalToolRuntime(registry_factory())
    metadata = state_value(state, "metadata", {})
    metadata = metadata if isinstance(metadata, dict) else {}
    problem_id = str(metadata.get("problem_id") or metadata.get("idx") or "")
    graph_version = state_value(state, "graph_version", None)
    accepted: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    for request in requests:
        protocol_request = {
            "request_id": str(request.get("id") or request.get("request_id") or ""),
            "tool_call_id": str(request.get("tool_call_id") or request.get("id") or ""),
            "name": str(request.get("tool_name") or request.get("name") or ""),
            "arguments": request.get("arguments"),
            "meta": {
                "problem_id": problem_id,
                "step_id": str(state_value(state, "current_step_id", "") or ""),
                "attempt_id": str(state_value(state, "current_attempt_id", "") or ""),
                "allowed_tools": list(active_tools),
                **({"graph_version": graph_version} if graph_version is not None else {}),
            },
        }
        try:
            validator.validate_only(protocol_request)
        except ToolProtocolError as exc:
            rejected.append(
                _blocked_tool_result(
                    request,
                    error_code=exc.error_code,
                    error_type="protocol_validation",
                    message=exc.message,
                    retryable=exc.retryable,
                )
            )
            continue
        accepted.append(request)
    return accepted, rejected


def _complete_dispatcher_results(
    requests: List[Dict[str, Any]],
    results: Any,
) -> List[Dict[str, Any]]:
    """Guarantee one explicit result for every request sent to Dispatcher."""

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
                message="dispatcher returned no result for a validated request",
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
    # The caller stores this separately so the signature survives the node.
    rounds["__last_signature__"] = state_last
    return rounds


def _model_visible_result(result: Dict[str, Any]) -> Dict[str, Any]:
    return result


def _counterexample_from_tool_result(result: Dict[str, Any]) -> str:
    """Extract only explicit disproof signals; ordinary prose stays evidence."""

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


=======
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
def _progress_steps_from_results(
    requests: List[Dict[str, Any]],
    results: List[Dict[str, Any]],
    previous_count: int = 0,
) -> List[Dict[str, Any]]:
    """Append concise completed steps without retaining raw model messages."""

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
        subproblem = (
            arguments.get("local_goal")
            or arguments.get("expression")
            or arguments.get("problem")
            or result.get("tool_name")
        )
        raw_result = result.get("result")
        if isinstance(raw_result, dict) and "result" in raw_result:
            raw_result = raw_result.get("result")
        progress.append(
            {
                "step": offset,
                "request_id": str(result.get("request_id") or "").strip(),
                "subproblem": str(subproblem or "").strip(),
                "tool_name": str(result.get("tool_name") or "").strip(),
                "result": str(raw_result or result.get("message") or "").strip(),
                "status": str(result.get("status") or "failed").strip(),
                "error_type": str(result.get("error_type") or "").strip(),
                "error": str(result.get("message") or result.get("error") or "").strip(),
                "retryable": bool(result.get("retryable", False)),
            }
        )
    return progress

