"""Format the final answer from the real Reasoner conversation."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from contextvars import copy_context
from html import escape
import re
import time
from typing import Any, Dict, Mapping

from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.state import NodeResult, merge_solve_state, module_enabled


FINAL_ANSWER_FORMATTER_PROMPT = r"""
你是数学求解系统的最终答案整理器。输入包括核心 Reasoner 的连续对话、唯一的
macro_state 和最近一次答案覆盖检查。macro_state 只是导航摘要，不是数学证据。
你不继续推理、不补充新结论、不猜答案，只把对话中已有可靠依据的结论整理成原题
要求的最终答案。

先核对答案形式。若存在多个候选，按时间顺序识别纠错、降级和最终确认，采用后续
已核对且未被推翻的结论。工具输出只是计算证据，必须结合 Reasoner 的数学解释；
不得把截断文本、猜想、失败工具输出或 macro_state 中未确认的候选直接当作答案。

若 Reasoner 已明确输出 <answer> 且后文未推翻，应原样整理。若覆盖检查指出仍有缺口，
不得把未确认的上界、下界、局部实验或拟议构造伪装成可靠答案。截止时间保底时，只能
选择对话中支持最充分且已明确提出的候选，不得创造新值。

只能输出一个 <answer>...</answer>，标签外不能有任何文字。标签内只放题目要求提交的
答案，不放推理、标题、状态、说明、Markdown 代码围栏或“答案是”等前缀。
""".strip()


BEST_EFFORT_ANSWER_FORMATTER_PROMPT = """
你是数学求解系统的保底答案整理器。求解已因超时、请求预算或异常停止。
根据原题、已有推理、工具结果和当前状态，整理当前最有依据、最合理的最终答案。
即使没有明确候选答案或覆盖检查未通过，也要依据现有材料尽力给出答案。
优先采用未被后文推翻、依据最充分的结论；必要时完成已有结论的答案形式整理。
不要重新展开完整求解，不要调用工具，不要把猜测、失败结果或未验证结论描述为已验证。
只能输出一个 <answer>...</answer>，标签内只放原题要求提交的答案。
""".strip()


def format_answer_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    solve_state = _solve_state(state)
    coverage_status = str(solve_state.get("coverage_status") or "").strip().lower()
    deadline_forced = bool(
        solve_state.get("deadline_forced") or solve_state.get("deadline_reached")
    )
    forced_fallback = bool(
        solve_state.get("force_answer_output")
        or int(solve_state.get("reasoner_empty_response_streak", 0) or 0) >= 3
        or int(solve_state.get("reasoner_request_failure_streak", 0) or 0) >= 2
    )
    coverage_closed = coverage_status == "sufficient"
    # Normal formatting requires closed coverage; forced recovery bypasses it.
    if not coverage_closed and not deadline_forced and not forced_fallback:
        updated = merge_solve_state(
            solve_state,
            current_phase="answer_format_blocked",
            next_decision="reason",
            formatted_answer="",
            answer_formatter_used=False,
            answer_formatter_error="coverage_not_sufficient",
            answer_mode="",
            answer_confidence="none",
            final_submission_ready=False,
            finalization_blockers=["coverage_not_sufficient"],
        )
        return {
            "solve_state": updated,
            "trace": [
                {
                    "stage": "format_answer",
                    "event_type": "answer_format_blocked",
                    "content": {
                        "coverage_status": coverage_status or "missing",
                        "reason": "normal answer formatting requires sufficient coverage",
                        "next": "reason",
                    },
                }
            ],
        }

    force_output = deadline_forced or forced_fallback
    materials = _answer_materials(state, solve_state)
    answer = ""
    raw_response = ""
    error = ""
    if module_enabled(solve_state, "answer_formatter"):
        try:
            response = normalize_model_response(
                _run_formatter_request(
                    agent,
                    solve_state,
                    [
                        {"role": "system", "content": (
                            BEST_EFFORT_ANSWER_FORMATTER_PROMPT
                            if force_output else FINAL_ANSWER_FORMATTER_PROMPT
                        )},
                        {"role": "user", "content": _answer_materials_xml(materials)},
                    ],
                )
            )
            raw_response = str(response.content or "").strip()
            tagged = _extract_tagged_answer(raw_response)
            answer = _usable_answer(_final_answer_text(tagged or raw_response))
            if raw_response and not answer:
                error = "answer_formatter_tag_missing"
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"
    else:
        error = "answer_formatter_disabled"

    # A formatter response obtained only after the reasoning deadline is still
    # a deadline fallback. It may preserve a good candidate, but it must not be
    # labeled SOLVED when normal evidence-closing was cut off.
    formatter_succeeded = bool(answer)
    best_effort = force_output or not formatter_succeeded
    best_effort_reason = ""
    if not answer:
        answer = _best_effort_answer(solve_state) or "UNDETERMINED"
        best_effort_reason = error or (
            "deadline_fallback" if answer != "UNDETERMINED" else "no_answer_candidate"
        )
    elif best_effort:
        best_effort_reason = str(solve_state.get("answer_entry_reason") or (
            "deadline_fallback" if deadline_forced else "forced_fallback"
        ))
    if best_effort and not error:
        error = best_effort_reason

    updated = merge_solve_state(
        solve_state,
        current_phase="answer_formatted",
        formatted_answer=answer,
        answer_formatter_used=formatter_succeeded,
        answer_formatter_error=error,
        answer_mode=(
            "best_effort"
            if best_effort
            else "answer_formatter"
            if answer
            else "answer_formatter_failed"
        ),
        answer_confidence=(
            "best_effort" if best_effort else "formatter" if answer else "none"
        ),
        best_effort_reason=best_effort_reason,
        finalization_blockers=[] if answer else ["answer_empty"],
    )
    return {
        "solve_state": updated,
        "trace": [
            {
                "stage": "format_answer",
                "event_type": "answer_formatted" if answer else "answer_formatter_failed",
                "content": {
                    "answer": answer,
                    "llm_response": raw_response,
                    "error": error,
                },
            }
        ],
    }


def finalize_answer_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    del agent
    solve_state = _solve_state(state)
    coverage_status = str(solve_state.get("coverage_status") or "").strip().lower()
    deadline_forced = bool(
        solve_state.get("deadline_forced") or solve_state.get("deadline_reached")
    )
    forced_fallback = bool(
        solve_state.get("force_answer_output")
        or int(solve_state.get("reasoner_empty_response_streak", 0) or 0) >= 3
        or int(solve_state.get("reasoner_request_failure_streak", 0) or 0) >= 2
    )
    if coverage_status != "sufficient" and not deadline_forced and not forced_fallback:
        # Finalization is guarded independently from formatting so a stale
        # formatted_answer cannot become a submission after a coverage gap.
        updated = merge_solve_state(
            solve_state,
            current_phase="finalization_blocked",
            next_decision="reason",
            formatted_answer="",
            final_submission_ready=False,
            finalization_blockers=["coverage_not_sufficient"],
            answer_mode="",
            answer_confidence="none",
        )
        return {
            "solve_state": updated,
            "final_response": "",
            "structured_result": {
                "final_answer": "",
                "source": "answer_formatter",
                "final_submission_ready": False,
                "answer_mode": "blocked",
                "submission_status": "EMPTY",
                "blockers": ["coverage_not_sufficient"],
            },
            "trace": [
                {
                    "stage": "finalize",
                    "event_type": "finalization_blocked",
                    "content": {
                        "coverage_status": coverage_status or "missing",
                        "reason": "normal finalization requires sufficient coverage",
                        "next": "reason",
                    },
                }
            ],
        }

    answer = _usable_answer(_final_answer_text(solve_state.get("formatted_answer")))
    best_effort = deadline_forced or str(
        solve_state.get("answer_mode") or ""
    ).lower() == "best_effort"
    best_effort_reason = str(solve_state.get("best_effort_reason") or "").strip()
    if not answer and (deadline_forced or forced_fallback):
        answer = _best_effort_answer(solve_state) or "UNDETERMINED"
        best_effort = True
        best_effort_reason = best_effort_reason or "finalize_fallback"

    ready = bool(answer)
    if answer.upper() == "UNDETERMINED":
        ready = False
    blockers = [] if ready else ["answer_empty"]
    updated = merge_solve_state(
        solve_state,
        current_phase="finalized" if ready else "finalization_blocked",
        final_submission_ready=ready,
        finalization_blockers=blockers,
        answer_mode=(
            "best_effort"
            if best_effort
            else solve_state.get("answer_mode") or "finalized"
        ),
        answer_confidence=(
            "best_effort"
            if best_effort
            else solve_state.get("answer_confidence") or "formatter"
        ),
        best_effort_reason=best_effort_reason,
    )
    submission_status = "FALLBACK" if best_effort else "SOLVED" if ready else "EMPTY"
    return {
        "solve_state": updated,
        "final_response": answer,
        "structured_result": {
            "final_answer": answer,
            "source": "answer_formatter",
            "final_submission_ready": ready,
            "answer_mode": "best_effort" if best_effort else "formatter",
            "submission_status": submission_status,
            **({"blockers": blockers} if blockers else {}),
        },
        "trace": [
            {
                "stage": "finalize",
                "event_type": "answer_finalized" if ready else "final_submission_blocked",
                "content": {
                    "final_answer": answer,
                    "submission_status": submission_status,
                    **({"blockers": blockers} if blockers else {}),
                },
            }
        ],
    }


def _run_formatter_request(
    agent: Any,
    solve_state: Dict[str, Any],
    messages: list[dict[str, Any]],
) -> Any:
    configured_timeout = max(
        0.1, float(getattr(agent.config, "api_timeout_seconds", 300.0))
    )
    reserved_timeout = max(
        0.1,
        float(getattr(agent.config, "answer_formatter_reserve_seconds", 240.0)),
    )
    timeout = min(configured_timeout, reserved_timeout)
    started_at = solve_state.get("reasoning_started_at")
    problem_timeout = solve_state.get("problem_timeout_seconds")
    outer_deadline = None
    if isinstance(started_at, (int, float)) and isinstance(
        problem_timeout, (int, float)
    ):
        outer_deadline = float(started_at) + float(problem_timeout)
        timeout = min(timeout, max(0.1, outer_deadline - time.monotonic()))
    request_deadline = time.monotonic() + timeout

    def request() -> Any:
        isolated_scope = getattr(agent.client, "isolated_request_scope", None)
        if callable(isolated_scope):
            with isolated_scope(deadline=request_deadline, timeout_seconds=timeout):
                return chat()
        set_guard = getattr(agent.client, "set_runtime_guard", None)
        clear_guard = getattr(agent.client, "clear_runtime_guard", None)
        if callable(set_guard):
            set_guard(None, request_deadline)
        try:
            return chat()
        finally:
            if callable(clear_guard):
                clear_guard()

    def chat() -> Any:
        return agent.client.chat(
            messages=messages,
            temperature=float(
                getattr(agent.config, "answer_formatter_temperature", 0.1)
            ),
            max_tokens=int(
                getattr(agent.config, "answer_formatter_max_tokens", 4096)
            ),
            thinking_mode=bool(
                getattr(agent.config, "answer_formatter_thinking_mode", False)
            ),
            request_label="answer_formatter",
        )

    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(copy_context().run, request)
    try:
        return future.result(timeout=timeout)
    except FutureTimeoutError as exc:
        future.cancel()
        raise TimeoutError("answer_formatter_timeout") from exc
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def _answer_materials(
    state: Dict[str, Any], solve_state: Dict[str, Any]
) -> Dict[str, Any]:
    problem = str(state.get("problem") or solve_state.get("problem") or "").strip()
    messages = [
        dict(item)
        for item in list(solve_state.get("reasoning_messages", []) or [])
        if isinstance(item, Mapping)
    ]
    return {
        "problem": problem,
        "conversation_messages": messages,
        "latest_reasoning": _latest_reasoning(solve_state),
        "macro_state": dict(solve_state.get("macro_state", {}) or {}),
        "latest_coverage_check": dict(
            solve_state.get("latest_coverage_check", {}) or {}
        ),
        "tool_trace": list(solve_state.get("tool_trace", []) or []),
        "answer_entry_reason": str(solve_state.get("answer_entry_reason") or ""),
    }


def _answer_materials_xml(materials: Dict[str, Any]) -> str:
    return (
        "<answer_materials>\n"
        f"<problem>{escape(str(materials.get('problem') or ''), quote=False)}</problem>\n"
        "<conversation_messages>\n"
        f"{_value_to_xml(materials.get('conversation_messages', []))}\n"
        "</conversation_messages>\n"
        f"<latest_reasoning>{escape(str(materials.get('latest_reasoning') or ''), quote=False)}</latest_reasoning>\n"
        "<macro_state>\n"
        f"{_value_to_xml(materials.get('macro_state', {}))}\n"
        "</macro_state>\n"
        "<latest_coverage_check>\n"
        f"{_value_to_xml(materials.get('latest_coverage_check', {}))}\n"
        "</latest_coverage_check>\n"
        f"<tool_trace>{_value_to_xml(materials.get('tool_trace', []))}</tool_trace>\n"
        f"<answer_entry_reason>{escape(str(materials.get('answer_entry_reason') or ''), quote=False)}</answer_entry_reason>\n"
        "</answer_materials>"
    )


def _latest_reasoning(solve_state: Dict[str, Any]) -> str:
    messages = solve_state.get("reasoning_messages")
    if isinstance(messages, list):
        for item in reversed(messages):
            if isinstance(item, Mapping) and item.get("role") == "assistant":
                content = str(item.get("content") or "").strip()
                if content:
                    return content
    return ""


def _value_to_xml(value: Any, tag: str = "value") -> str:
    if isinstance(value, Mapping):
        if not value:
            return f"<{tag}></{tag}>"
        children = [_value_to_xml(child, str(key)) for key, child in value.items()]
        return f"<{tag}>\n" + "\n".join(children) + f"\n</{tag}>"
    if isinstance(value, (list, tuple)):
        if not value:
            return f"<{tag}></{tag}>"
        return (
            f"<{tag}>\n"
            + "\n".join(_value_to_xml(item, "item") for item in value)
            + f"\n</{tag}>"
        )
    return f"<{tag}>{escape(str(value) if value is not None else '', quote=False)}</{tag}>"


def _extract_tagged_answer(raw: str) -> str:
    match = re.search(
        r"<answer\b[^>]*>(.*?)</answer\s*>",
        str(raw or "").strip(),
        re.IGNORECASE | re.DOTALL,
    )
    return match.group(1).strip() if match else ""


def _final_answer_text(value: Any) -> str:
    answer = str(value or "").strip()
    if not answer:
        return ""
    answer = re.sub(
        r"^\s*```(?:text|markdown)?\s*|\s*```\s*$",
        "",
        answer,
        flags=re.IGNORECASE,
    ).strip()
    boxed = _extract_last_boxed(answer)
    if boxed:
        return boxed
    lines = [line.strip() for line in answer.splitlines() if line.strip()]
    answer = lines[-1] if lines else answer
    # Keep a scalar submission atomic when the formatter emits a terminal
    # equality such as ``52+5+3=60``. Symbolic or multi-line expressions are
    # left untouched.
    if answer.count("=") == 1:
        _, rhs = answer.split("=", 1)
        rhs = rhs.strip().strip("。.;；")
        if re.fullmatch(r"[-+]?\d+(?:\s*/\s*[-+]?\d+)?", rhs):
            return re.sub(r"\s+", "", rhs)
    return answer


def _extract_last_boxed(text: str) -> str:
    matches = list(re.finditer(r"\\boxed\s*\{", str(text or ""), re.IGNORECASE))
    if not matches:
        return ""
    start = matches[-1].end()
    depth = 1
    for index in range(start, len(text)):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return f"\\boxed{{{text[start:index].strip()}}}"
    return ""


def _usable_answer(value: Any) -> str:
    answer = str(value or "").strip()
    return answer if answer and answer.upper() not in {"UNKNOWN", "NONE", "UNDETERMINED"} else ""


def _best_effort_answer(solve_state: Mapping[str, Any]) -> str:
    """Extract an existing explicit candidate without deriving a new value."""

    messages = [
        item
        for item in list(solve_state.get("reasoning_messages", []) or [])
        if isinstance(item, Mapping)
    ]
    for role in ("assistant", "tool"):
        for item in reversed(messages):
            if str(item.get("role") or "") != role:
                continue
            candidate = _explicit_candidate(str(item.get("content") or ""))
            if candidate:
                return candidate
    macro_state = solve_state.get("macro_state")
    if isinstance(macro_state, Mapping):
        candidate = str(macro_state.get("candidate_answer") or "").strip()
        if candidate and candidate.upper() not in {"NONE", "UNKNOWN", "UNDETERMINED"}:
            return _usable_answer(_final_answer_text(candidate))
    return ""


def _explicit_candidate(text: str) -> str:
    value = str(text or "").strip()
    if not value:
        return ""
    tagged = _extract_tagged_answer(value)
    if tagged:
        return _usable_answer(_final_answer_text(tagged))
    boxed = _extract_last_boxed(value)
    if boxed:
        return _usable_answer(boxed)
    matches = list(
        re.finditer(
            r"(?im)^\s*(?:current\s+best\s+candidate\s+answer|final\s+answer|candidate\s+answer|answer|答案|最终答案|候选答案)"
            r"\s*(?:is|为|=|:|：)\s*(?P<value>[^\n]+)",
            value,
        )
    )
    if not matches:
        return ""
    candidate = str(matches[-1].group("value") or "").strip().strip("。.;；")
    if not candidate or candidate.upper() in {"UNKNOWN", "NONE", "UNDETERMINED"}:
        return ""
    return _usable_answer(_final_answer_text(candidate))


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


__all__ = [
    "FINAL_ANSWER_FORMATTER_PROMPT",
    "finalize_answer_node",
    "format_answer_node",
]
