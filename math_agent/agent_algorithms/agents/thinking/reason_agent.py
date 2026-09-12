from __future__ import annotations

import json
import ast
import re
import time
from typing import Any, Dict

from math_agent.agent_algorithms.agents.model_response import ModelResponse, normalize_model_response
from math_agent.agent_algorithms.generation_guard import inspect_generation
from math_agent.agent_algorithms.state import emit_runtime_event
from .initial_reasoning_agent import (
    INITIAL_REASONING_SYSTEM_PROMPT,
    INITIAL_REASONING_USER_PROMPT,
    build_initial_reasoning_messages,
)
from .compute_agent import COMPUTE_AGENT_TOOL, ComputeAgentTool


_TOOL_ARGUMENT_FIELDS = ("problem", "task", "context", "constraints")


class ReasoningDeadlineReached(RuntimeError):
    """Raised before starting another model/tool request after the cutoff."""


def _text_argument(value: Any) -> str:
    """Convert repaired tool values into strings accepted by ComputeAgent."""

    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False)
    return str(value).strip()


def _balanced_json_object(text: str) -> str:
    """Extract the first balanced object from text without parsing its contents."""

    start = text.find("{")
    if start < 0:
        return ""
    depth = 0
    quoted = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
            continue
        if char == '"':
            quoted = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return ""


def _xml_tool_arguments(text: str) -> dict[str, Any]:
    """Accept the occasional tag-shaped tool arguments emitted by a model."""

    values: dict[str, Any] = {}
    for field in _TOOL_ARGUMENT_FIELDS:
        match = re.search(
            rf"<{field}>\s*(.*?)\s*</{field}>",
            text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if match:
            values[field] = match.group(1).strip()
    return values


def _loose_tool_arguments(text: str) -> dict[str, Any]:
    """Recover string fields from a partly truncated JSON-like payload."""

    values: dict[str, Any] = {}
    for field in _TOOL_ARGUMENT_FIELDS:
        match = re.search(
            rf"[\"']?{field}[\"']?\s*:\s*(?:\"((?:\\.|[^\"\\])*)\"|'([^']*)'|([^,}}\n]+))",
            text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if not match:
            continue
        value = next((part for part in match.groups() if part is not None), "")
        if match.group(1) is not None:
            try:
                value = json.loads(f'"{match.group(1)}"')
            except (TypeError, ValueError, json.JSONDecodeError):
                pass
        values[field] = str(value).strip().rstrip(",}").strip()
    return values


def _normalize_tool_arguments(
    raw: Any,
    *,
    fallback_problem: str = "",
) -> tuple[dict[str, str], bool, str]:
    """Repair common tool-call argument variants before the next API request.

    The provider requires ``function.arguments`` to be strict JSON. The model may
    still return a dict, fenced JSON, a Python-literal dict, XML-like fields, or
    a truncated/partly malformed payload. We preserve all recoverable fields and
    always return a valid four-field JSON object for the tool-message round trip.
    """

    original = raw if isinstance(raw, str) else ""
    text = original.strip()
    parsed: Any = raw if isinstance(raw, dict) else None
    candidates = [text]
    unfenced = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
    if unfenced and unfenced not in candidates:
        candidates.append(unfenced)
    object_text = _balanced_json_object(unfenced or text)
    if object_text and object_text not in candidates:
        candidates.append(object_text)

    parse_ok = isinstance(parsed, dict)
    if parsed is None:
        for candidate in candidates:
            if not candidate:
                continue
            try:
                value = json.loads(candidate)
            except (TypeError, ValueError, json.JSONDecodeError):
                try:
                    value = ast.literal_eval(candidate)
                except (SyntaxError, ValueError, TypeError):
                    continue
            if isinstance(value, dict):
                parsed = value
                parse_ok = True
                break
    if not isinstance(parsed, dict):
        parsed = _xml_tool_arguments(text)
        loose = _loose_tool_arguments(text)
        for field, value in loose.items():
            parsed.setdefault(field, value)
        parse_ok = bool(parsed)

    aliases = {
        "compute_task": "task",
        "objective": "task",
        "instruction": "task",
        "variables": "task",
        "background": "context",
        "known_context": "context",
        "requirements": "constraints",
        "limits": "constraints",
    }
    normalized: dict[str, str] = {}
    for field in _TOOL_ARGUMENT_FIELDS:
        value = parsed.get(field, "")
        if not value:
            for alias, target in aliases.items():
                if target == field and parsed.get(alias):
                    value = parsed[alias]
                    break
        normalized[field] = _text_argument(value)

    if not normalized["problem"]:
        normalized["problem"] = str(fallback_problem or "").strip()
    if not normalized["task"] and text:
        normalized["task"] = text
    return normalized, parse_ok, json.dumps(normalized, ensure_ascii=False)


def _normalize_compute_tool_result(value: Any) -> dict[str, Any]:
    """Keep the tool-message protocol valid even when an adapter misbehaves."""

    if not isinstance(value, dict):
        reason = f"compute_tool_returned_invalid_result:{type(value).__name__}"
        return {
            "status": "error",
            "result": f"COMPUTE_ERROR: {reason}",
            "stdout": "",
            "stderr": "",
            "execution_time": 0.0,
            "returncode": None,
            "rejection_reason": reason,
            "validation_summary": reason,
            "remaining_obligations": [reason],
        }

    status = str(value.get("status") or "").strip().lower()
    status = "success" if status in {"success", "validated"} else "error"
    reason = str(value.get("rejection_reason") or "").strip()
    if status == "error" and not reason:
        reason = "compute_tool_failed_without_reason"
    try:
        execution_time = max(0.0, float(value.get("execution_time") or 0.0))
    except (TypeError, ValueError):
        execution_time = 0.0
    obligations = value.get("remaining_obligations")
    if isinstance(obligations, (list, tuple, set)):
        obligations = [str(item) for item in obligations if str(item).strip()]
    elif obligations:
        obligations = [str(obligations)]
    else:
        obligations = [reason] if reason else []
    result_text = str(value.get("result") or "").strip()
    if status == "success" and not result_text and not str(
        value.get("stdout") or ""
    ).strip():
        status = "error"
        reason = "compute_tool_success_without_result"
    if status == "error" and not result_text:
        result_text = f"COMPUTE_ERROR: {reason}"
    return {
        "status": status,
        "result": result_text,
        "stdout": str(value.get("stdout") or ""),
        "stderr": str(value.get("stderr") or ""),
        "execution_time": execution_time,
        "returncode": value.get("returncode"),
        "rejection_reason": reason,
        "validation_summary": str(value.get("validation_summary") or reason),
        "remaining_obligations": obligations,
    }


def _compute_tool_error(reason: str, *, stderr: str = "") -> dict[str, Any]:
    reason_text = str(reason or "compute_tool_execution_failed")
    return {
        "status": "error",
        "result": f"COMPUTE_ERROR: {reason_text}",
        "stdout": "",
        "stderr": str(stderr or ""),
        "execution_time": 0.0,
        "returncode": None,
        "rejection_reason": reason_text,
        "validation_summary": reason_text,
        "remaining_obligations": [reason_text],
    }


def _tool_context_content(result: dict[str, Any]) -> str:
    """Project the full diagnostic result to the minimal tool-message content."""

    status = str(result.get("status") or "error").strip().lower()
    if status == "success":
        return str(result.get("result") or result.get("stdout") or "").strip()
    return str(
        result.get("rejection_reason")
        or result.get("validation_summary")
        or result.get("result")
        or "compute_tool_failed"
    ).strip()


REASONER_SYSTEM_PROMPT = INITIAL_REASONING_SYSTEM_PROMPT
ROUND_ONE_USER = INITIAL_REASONING_USER_PROMPT
CONTINUATION_USER = "请从已有 assistant 对话的最后一个可靠停点继续数学推理。"


class ReasonerAgent:
    """Mathematical reasoner."""

    def __init__(self, client: Any, config: Any) -> None:
        self.client = client
        self.config = config

    def reason(
        self,
        problem: str,
        solve_state: Dict[str, Any],
        *,
        deadline_at: float | None = None,
    ) -> tuple[ModelResponse, str, Dict[str, Any]]:
        start = time.perf_counter()
        messages = _message_sequence(solve_state.get("reasoning_messages"))
        is_initial_request = (
            int(solve_state.get("used_reasoning_rounds", 0) or 0) == 0
            and (not messages or _is_initial_conversation(messages))
        )
        if not messages:
            messages = build_initial_reasoning_messages(problem)

        max_tokens = _reasoner_max_tokens(
            self.config,
            messages,
            is_initial_request=is_initial_request,
        )
        base_messages = [dict(message) for message in messages]
        tool_messages = [dict(message) for message in messages]
        tool_trace: list[dict[str, Any]] = []
        tool_feedback: list[dict[str, Any]] = []
        tool_call_count = 0
        configured_tool_calls = min(
            5,
            max(
                0,
                int(self.config.max_compute_agent_calls_per_turn),
            ),
        )
        tools_enabled = not is_initial_request and configured_tool_calls > 0
        max_tool_calls = configured_tool_calls if tools_enabled else 0
        round_number = int(solve_state.get("used_reasoning_rounds", 0) or 0) + 1
        response = ModelResponse(content="", finish_reason="stop")
        for interaction in range(max_tool_calls + 3):
            if deadline_at and time.monotonic() >= float(deadline_at):
                raise ReasoningDeadlineReached()
            request_kind = "initial_reasoning" if is_initial_request else (
                "tool_followup" if interaction > 0 else "reasoning"
            )
            emit_runtime_event(
                "reasoner_interaction_started",
                {
                    "stage": "reason",
                    "round": round_number,
                    "interaction": interaction + 1,
                    "request_kind": request_kind,
                    "tools_enabled": bool(tools_enabled and tool_call_count < max_tool_calls),
                    "tool_calls_used": tool_call_count,
                    "tool_call_limit": max_tool_calls,
                    "message_count": len(tool_messages),
                },
            )
            request_kwargs = {
                "messages": tool_messages,
                "temperature": float(self.config.reasoner_temperature),
                "max_tokens": max_tokens,
                "thinking_mode": bool(self.config.reasoner_thinking_mode),
                "request_label": (
                    f"reasoner_round_{round_number}_interaction_{interaction + 1}"
                ),
            }
            if tools_enabled and tool_call_count < max_tool_calls:
                request_kwargs["tools"] = [COMPUTE_AGENT_TOOL]
                request_kwargs["tool_choice"] = "auto"
            try:
                response = normalize_model_response(
                    self.client.chat(**request_kwargs)
                )
            except Exception as exc:
                emit_runtime_event(
                    "reasoner_interaction_failed",
                    {
                        "stage": "reason",
                        "round": round_number,
                        "interaction": interaction + 1,
                        "request_kind": request_kind,
                        "error_type": type(exc).__name__,
                        "error": str(exc),
                    },
                )
                raise
            calls = list(response.tool_calls or [])
            emit_runtime_event(
                "reasoner_interaction_completed",
                {
                    "stage": "reason",
                    "round": round_number,
                    "interaction": interaction + 1,
                    "request_kind": request_kind,
                    "finish_reason": response.finish_reason,
                    "tool_call_count": len(calls),
                    "content_chars": len(str(response.content or "")),
                },
            )
            if not calls:
                break

            # These protocol messages exist only inside this Reasoner request.
            # Normalize arguments before echoing the assistant tool message:
            # the provider rejects malformed JSON on the next request.
            normalized_calls: list[dict[str, Any]] = []
            normalized_arguments_by_id: dict[str, dict[str, str]] = {}
            parse_status_by_id: dict[str, bool] = {}
            raw_arguments_by_id: dict[str, Any] = {}
            for call in calls:
                function = call.get("function", {})
                name = str(function.get("name") or "") if isinstance(function, dict) else ""
                raw_arguments = (
                    function.get("arguments", "") if isinstance(function, dict) else ""
                )
                normalized_arguments, arguments_parse_ok, canonical_arguments = (
                    _normalize_tool_arguments(raw_arguments, fallback_problem=problem)
                )
                call_id = str(call.get("id") or f"tool_call_{len(normalized_calls) + 1}")
                canonical_call = {
                    "id": call_id,
                    "type": str(call.get("type") or "function"),
                    "function": {
                        "name": name,
                        "arguments": canonical_arguments,
                    },
                }
                normalized_calls.append(canonical_call)
                normalized_arguments_by_id[call_id] = normalized_arguments
                parse_status_by_id[call_id] = arguments_parse_ok
                raw_arguments_by_id[call_id] = raw_arguments
            calls = normalized_calls
            tool_messages.append(
                {
                    "role": "assistant",
                    "content": str(response.content or ""),
                    "tool_calls": calls,
                }
            )
            for call in calls:
                if deadline_at and time.monotonic() >= float(deadline_at):
                    raise ReasoningDeadlineReached()
                call_id = str(call.get("id") or f"tool_call_{tool_call_count + 1}")
                function = call.get("function", {})
                name = str(function.get("name") or "") if isinstance(function, dict) else ""
                raw_arguments = raw_arguments_by_id.get(call_id, "")
                arguments = normalized_arguments_by_id.get(call_id, {})
                arguments_parse_ok = parse_status_by_id.get(call_id, False)
                emit_runtime_event(
                    "reasoner_tool_call_requested",
                    {
                        "stage": "reason",
                        "round": round_number,
                        "interaction": interaction + 1,
                        "call_id": call_id,
                        "tool_name": name,
                        "arguments": arguments,
                        "arguments_parse_ok": arguments_parse_ok,
                        "raw_arguments": (
                            raw_arguments if isinstance(raw_arguments, str) else ""
                        ),
                        "arguments_recovered": not arguments_parse_ok,
                    },
                )
                tool_started = time.perf_counter()
                emit_runtime_event(
                    "reasoner_tool_execution_started",
                    {
                        "stage": "compute",
                        "round": round_number,
                        "interaction": interaction + 1,
                        "call_id": call_id,
                        "tool_name": name,
                        "arguments": arguments,
                    },
                )
                try:
                    if name != "compute_agent":
                        result = _compute_tool_error(f"unknown_tool:{name}")
                    elif tool_call_count >= max_tool_calls:
                        result = _compute_tool_error("per_turn_tool_call_limit_reached")
                    else:
                        tool_call_count += 1
                        result = _normalize_compute_tool_result(
                            ComputeAgentTool(
                                client=self.client,
                                config=self.config,
                            ).execute(arguments)
                        )
                except Exception as exc:
                    emit_runtime_event(
                        "reasoner_tool_execution_failed",
                        {
                            "stage": "compute",
                            "round": round_number,
                            "interaction": interaction + 1,
                            "call_id": call_id,
                            "tool_name": name,
                            "error_type": type(exc).__name__,
                            "error": str(exc),
                            "elapsed_seconds": round(
                                time.perf_counter() - tool_started,
                                3,
                            ),
                        },
                    )
                    result = _compute_tool_error(
                        f"compute_tool_execution_exception:{type(exc).__name__}",
                        stderr=str(exc),
                    )
                emit_runtime_event(
                    "reasoner_tool_execution_completed",
                    {
                        "stage": "compute",
                        "round": round_number,
                        "interaction": interaction + 1,
                        "call_id": call_id,
                        "tool_name": name,
                        "status": str(result.get("status") or ""),
                        "rejection_reason": str(result.get("rejection_reason") or ""),
                        "elapsed_seconds": round(time.perf_counter() - tool_started, 3),
                        "result": result,
                    },
                )
                feedback = _tool_context_content(result)
                tool_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call_id,
                        "content": feedback,
                    }
                )
                emit_runtime_event(
                    "reasoner_tool_result_attached",
                    {
                        "stage": "reason",
                        "round": round_number,
                        "interaction": interaction + 1,
                        "call_id": call_id,
                        "tool_name": name,
                        "result_status": str(result.get("status") or ""),
                        "feedback_chars": len(feedback),
                    },
                )
                trace_item = {
                    "call_id": call_id,
                    "name": name,
                    "arguments": arguments,
                    "result": result,
                }
                tool_trace.append(trace_item)
                tool_feedback.append({"call_id": call_id, "result": result})

            if interaction >= max_tool_calls + 1:
                break
        reasoner_output = str(response.content or "")
        if not reasoner_output.strip():
            raise RuntimeError("Reasoner returned an empty response.")
        # The core conversation has only the initial user message.  Older
        # recovery code may have appended a synthetic user instruction after
        # the tool limit; drop every later user message before persistence.
        conversation_before_final = []
        user_seen = False
        for message in tool_messages:
            if message.get("role") == "user":
                if user_seen:
                    continue
                user_seen = True
            conversation_before_final.append(dict(message))
        conversation_messages = [dict(message) for message in conversation_before_final]
        conversation_messages.append(
            {"role": "assistant", "content": reasoner_output}
        )
        generation_report = inspect_generation(
            reasoner_output,
            finish_reason=response.finish_reason,
        )

        context_tokens = _estimate_message_tokens(conversation_messages)
        elapsed = time.perf_counter() - start
        return response, reasoner_output, {
            "truncated": response.was_truncated,
            "elapsed_seconds": round(elapsed, 3),
            "request_messages": base_messages,
            "reasoning_messages": conversation_messages,
            "conversation_messages": conversation_messages,
            "conversation_before_final": conversation_before_final,
            "raw_reasoning_output": reasoner_output,
            "clean_reasoning_output": generation_report["clean_prefix"],
            "generation_report": generation_report,
            "context_tokens": context_tokens,
            "request_max_tokens": max_tokens,
            "initial_reasoning_round": is_initial_request,
            "tool_call_count": tool_call_count,
            "tool_trace": tool_trace,
            "tool_feedback": tool_feedback,
            "tools_enabled": tools_enabled,
        }


def _estimate_message_tokens(messages: list[Dict[str, str]]) -> int:
    total = 0
    for message in messages:
        content = str(message.get("content") or "")
        non_ascii = sum(1 for char in content if ord(char) > 127)
        ascii_count = len(content) - non_ascii
        total += non_ascii + max(0, (ascii_count + 3) // 4) + 4
    return total


def _message_sequence(value: Any) -> list[Dict[str, Any]]:
    if not isinstance(value, list):
        return []
    messages: list[Dict[str, Any]] = []
    user_seen = False
    for item in value:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").strip()
        content = str(item.get("content") or "")
        if role not in {"system", "user", "assistant", "tool"}:
            continue
        if role == "user":
            if user_seen or any(
                str(previous.get("role") or "") != "system"
                for previous in messages
            ):
                continue
            user_seen = True
        if role != "tool" and not content and not item.get("tool_calls"):
            continue
        message: dict[str, Any] = {"role": role, "content": content}
        if role == "assistant" and isinstance(item.get("tool_calls"), list):
            message["tool_calls"] = item["tool_calls"]
        if role == "tool" and item.get("tool_call_id"):
            message["tool_call_id"] = str(item["tool_call_id"])
        messages.append(message)
    return messages


def _is_initial_conversation(messages: list[Dict[str, Any]]) -> bool:
    return bool(
        len(messages) == 2
        and messages[0].get("role") == "system"
        and messages[1].get("role") == "user"
        and "<problem_input>" in str(messages[1].get("content") or "")
    )


def _reasoner_max_tokens(
    config: Any,
    messages: list[Dict[str, str]],
    *,
    is_initial_request: bool = False,
) -> int:
    if is_initial_request:
        return max(512, int(config.reasoner_first_round_max_tokens))
    return max(512, int(config.reasoner_max_tokens))


def _first_conversation(problem: str) -> list[Dict[str, str]]:
    return build_initial_reasoning_messages(problem)


def _system_prompt_with_problem(problem: str) -> str:
    del problem
    return INITIAL_REASONING_SYSTEM_PROMPT


__all__ = [
    "REASONER_SYSTEM_PROMPT",
]
