"""Format the final answer from the real Reasoner conversation."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from contextvars import copy_context
import re
import time
from html import escape
from typing import Any, Dict, Mapping

from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.state import NodeResult, merge_solve_state, module_enabled


FINAL_ANSWER_FORMATTER_PROMPT = r"""
你是数学求解系统的最终答案整理器。你的输入材料包括核心 Reasoner 的连续对话记录、控制层宏观状态
和最近覆盖检查。连续对话包含题目、assistant 推理以及真实的 tool 调用和 tool 返回。控制层状态只是
定位后续修正和候选答案的索引，不是数学证据。你不继续推理、不补证明、不猜答案，只把对话中已经
有可靠依据的结论整理成原题要求的最终答案。

必须先核对原题要求的答案形式。若对话中有多个候选结论，沿时间顺序识别明确的纠错、降级和最终
确认，优先采用后续已经解释、核对并且没有被推翻的结论；不得因为早期候选出现次数更多就选它。
工具输出只能作为计算证据，必须结合 assistant 的数学解释。不要把截断句子、猜想、未完成分类、
控制层的未证 candidate_answer 或工具孤立数字当成最终答案。若 Reasoner 已明确输出 <answer> 且后文
没有推翻，应原样整理该答案，不要自行改成另一个候选。

若最近覆盖检查为 insufficient，或材料中出现 COMPUTE_ERROR、REPAIR_CODE、REVISE_MODEL、
未证明/待确认等标记，先排除这些未闭合路线及其候选数字；不能因为截止时间到了就把未验证的
上界、下界、拟议构造或失败工具输出伪装成已证答案。只能从对话中仍有完整依据的结论中整理；
若没有完整依据，选择对题面支持最充分且明确标注为最终候选的内容，不得自行编造新值。

只能输出一个 <answer>...</answer>，标签外不能有任何文字。标签内只放题目要求提交的答案，
不放推理、标题、状态、说明、Markdown 代码围栏或“答案是”等前缀。
""".strip()


def format_answer_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    solve_state = _solve_state(state)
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
                        {"role": "system", "content": FINAL_ANSWER_FORMATTER_PROMPT},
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
    updated = merge_solve_state(
        solve_state,
        current_phase="answer_formatted",
        formatted_answer=answer,
        answer_formatter_used=bool(answer),
        answer_formatter_error=error,
        answer_mode="answer_formatter" if answer else "answer_formatter_failed",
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
    answer = _usable_answer(_final_answer_text(solve_state.get("formatted_answer")))
    ready = bool(answer)
    updated = merge_solve_state(
        solve_state,
        current_phase="finalized" if ready else "finalization_blocked",
        final_submission_ready=ready,
        finalization_blockers=[] if ready else ["answer_empty"],
    )
    return {
        "solve_state": updated,
        "final_response": answer,
        "structured_result": {
            "final_answer": answer,
            "source": "answer_formatter",
            "final_submission_ready": ready,
            **({"blockers": ["answer_empty"]} if not ready else {}),
        },
        "trace": [
            {
                "stage": "finalize",
                "event_type": "answer_finalized" if ready else "final_submission_blocked",
                "content": {
                    "final_answer": answer,
                    **({"blockers": ["answer_empty"]} if not ready else {}),
                },
            }
        ],
    }


def _run_formatter_request(agent: Any, solve_state: Dict[str, Any], messages: list[dict[str, Any]]) -> Any:
    configured_timeout = max(0.1, float(getattr(agent.config, "api_timeout_seconds", 300.0)))
    reserved_timeout = max(0.1, float(getattr(agent.config, "answer_formatter_reserve_seconds", 240.0)))
    timeout = min(configured_timeout, reserved_timeout)
    started_at = solve_state.get("reasoning_started_at")
    problem_timeout = solve_state.get("problem_timeout_seconds")
    outer_deadline = None
    if isinstance(started_at, (int, float)) and isinstance(problem_timeout, (int, float)):
        outer_deadline = float(started_at) + float(problem_timeout)
        timeout = min(timeout, max(0.1, outer_deadline - time.monotonic()))

    def request() -> Any:
        set_guard = getattr(agent.client, "set_runtime_guard", None)
        clear_guard = getattr(agent.client, "clear_runtime_guard", None)
        if callable(set_guard):
            set_guard(None, outer_deadline)
        try:
            return agent.client.chat(
                messages=messages,
                temperature=float(getattr(agent.config, "answer_formatter_temperature", 0.1)),
                max_tokens=int(getattr(agent.config, "answer_formatter_max_tokens", 4096)),
                thinking_mode=bool(getattr(agent.config, "answer_formatter_thinking_mode", False)),
                request_label="answer_formatter",
            )
        finally:
            if callable(clear_guard):
                clear_guard()

    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(copy_context().run, request)
    try:
        return future.result(timeout=timeout)
    except FutureTimeoutError as exc:
        future.cancel()
        raise TimeoutError("answer_formatter_timeout") from exc
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def _answer_materials(state: Dict[str, Any], solve_state: Dict[str, Any]) -> Dict[str, Any]:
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
        return f"<{tag}>\n" + "\n".join(_value_to_xml(item, "item") for item in value) + f"\n</{tag}>"
    return f"<{tag}>{escape(str(value or ''), quote=False)}</{tag}>"


def _extract_tagged_answer(raw: str) -> str:
    text = str(raw or "").strip()
    match = re.search(r"<answer\b[^>]*>(.*?)</answer\s*>", text, re.IGNORECASE | re.DOTALL)
    return match.group(1).strip() if match else ""


def _final_answer_text(value: Any) -> str:
    answer = str(value or "").strip()
    if not answer:
        return ""
    answer = re.sub(r"^\s*```(?:text|markdown)?\s*|\s*```\s*$", "", answer, flags=re.IGNORECASE).strip()
    boxed = _extract_last_boxed(answer)
    if boxed:
        return boxed
    lines = [line.strip() for line in answer.splitlines() if line.strip()]
    return lines[-1] if lines else answer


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
    return answer if answer and answer.upper() != "UNKNOWN" else ""


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


__all__ = [
    "FINAL_ANSWER_FORMATTER_PROMPT",
    "finalize_answer_node",
    "format_answer_node",
]
