from __future__ import annotations

import json
import time
import threading
import queue
from typing import Any, Dict, Iterator

import tiktoken

from math_agent.agent_algorithms.agents.model_response import (
    ModelResponse,
    normalize_model_response,
)
from math_agent.agent_algorithms.state import (
    NodeResult,
    emit_runtime_event,
    merge_solve_state,
    module_enabled,
    refresh_remaining_budget,
)


REASONER_SYSTEM_PROMPT = """
你是数学推理专家。

输入只有四部分：
1. 原题
2. Skill
3. 引理库
4. 上一步尝试过的思考

要求：
1. 每轮只推进当前题目，不依赖其他隐藏历史。
2. 引理库中的内容是已经保留的可复用结论。
3. 上一步尝试过的思考只用于承接上一轮的推理，不要假设更早的对话仍然存在。
4. 能推出多少就写多少，优先给出可验证的数学结论。
5. 如果已经完成，明确写出最终答案和关键推导。
6. 如果暂时卡住，明确说明卡点。
7. 使用自然语言和公式，不要输出 JSON。
8. 使用中文进行推理，数学符号和公式保持原样。
""".strip()

REASON_SYSTEM_PROMPT = REASONER_SYSTEM_PROMPT

_TOKEN_ENCODING = None


def model_response_trace(response: ModelResponse | None) -> Dict[str, Any]:
    if response is None:
        return {}
    return {
        "finish_reason": response.finish_reason,
        "tool_call_count": len(response.tool_calls),
        "usage": response.usage.to_dict(),
    }


def reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    node_started_at = time.time()
    node_timer = time.perf_counter()
    solve_state = _solve_state(state)

    if not module_enabled(solve_state, "reasoning"):
        output = "推理模块已关闭，本轮没有生成新的数学结论。"
        updated = _commit_reasoning_artifact(
            solve_state=solve_state,
            reasoner_output=output,
            parsed=_parse_reasoner_output(output),
            used_rounds=0,
            action_request_error="reasoning_disabled",
            reason_elapsed_seconds=time.perf_counter() - node_timer,
            summary_requested=False,
        )
        return {
            "solve_state": refresh_remaining_budget(updated),
            "trace": [
                {
                    "stage": "reason",
                    "event_type": "reasoning_disabled",
                    "content": {},
                }
            ],
        }

    solve_state = merge_solve_state(
        solve_state,
        reasoning_started_at=solve_state.get("reasoning_started_at") or node_started_at,
    )
    max_rounds = max(
        1,
        min(10, int(getattr(agent.config, "max_reasoning_rounds", 10))),
    )
    round_timeout_seconds = max(
        1,
        int(getattr(agent.config, "reason_round_timeout_seconds", 200)),
    )
    token_threshold = max(
        1,
        int(getattr(agent.config, "reason_summary_token_threshold", 4096)),
    )
    trace: list[Dict[str, Any]] = []

    for round_index in range(1, max_rounds + 1):
        response, raw_output, round_meta = _call_reasoner(
            agent,
            state=state,
            solve_state=solve_state,
            round_timeout_seconds=round_timeout_seconds,
            token_threshold=token_threshold,
        )
        raw_output = str(raw_output or response.content or "").strip()
        output_tokens = _count_tokens(raw_output)
        summary_reason = _summary_trigger_reason(
            output_tokens=output_tokens,
            elapsed_seconds=float(round_meta.get("elapsed_seconds", 0.0) or 0.0),
            truncated=bool(round_meta.get("truncated")) or response.was_truncated,
            token_threshold=token_threshold,
            time_threshold=int(
                getattr(agent.config, "reason_summary_time_threshold_seconds", 200)
            ),
        )
        output = _truncate_to_tokens(raw_output, token_threshold)
        trace.append(
            {
                "stage": "reason",
                "event_type": "reason_round_completed",
                "content": {
                    "round": round_index,
                    "streamed": bool(round_meta.get("streamed")),
                    "truncated": bool(round_meta.get("truncated")),
                    "elapsed_seconds": round_meta.get("elapsed_seconds", 0.0),
                    "output_tokens": _count_tokens(output),
                    "summary_trigger": summary_reason,
                    "llm_response": output,
                    "model": model_response_trace(response),
                },
            }
        )

        if output:
            parsed = _parse_reasoner_output(output)
            updated = _commit_reasoning_artifact(
                solve_state=solve_state,
                reasoner_output=output,
                parsed=parsed,
                used_rounds=round_index,
                action_request_error=(
                    "reasoning_round_truncated" if summary_reason else ""
                ),
                reason_elapsed_seconds=time.perf_counter() - node_timer,
                summary_requested=bool(summary_reason),
            )
            return {
                "solve_state": refresh_remaining_budget(updated),
                "trace": [
                    *trace,
                    {
                        "stage": "reason",
                        "event_type": (
                            "reasoning_truncated"
                            if summary_reason
                            else "reasoning_artifact_submitted"
                        ),
                        "content": {
                            "status": parsed["status"],
                            "conclusion_count": len(parsed["conclusions"]),
                            "summary_requested": bool(summary_reason),
                            "summary_trigger": summary_reason,
                        },
                    },
                ],
            }

    output = "本轮推理达到最大轮数，已提交当前可用推理结果。"
    updated = _commit_reasoning_artifact(
        solve_state=solve_state,
        reasoner_output=output,
        parsed=_parse_reasoner_output(output),
        used_rounds=max_rounds,
        action_request_error="reasoning_round_exhausted",
        reason_elapsed_seconds=time.perf_counter() - node_timer,
        summary_requested=True,
    )
    return {
        "solve_state": refresh_remaining_budget(updated),
        "trace": [
            *trace,
            {
                "stage": "reason",
                "event_type": "reasoning_exhausted",
                "content": {"summary_requested": True},
            },
        ],
    }


def _call_reasoner(
    agent: Any,
    *,
    state: Dict[str, Any],
    solve_state: Dict[str, Any],
    round_timeout_seconds: int,
    token_threshold: int,
) -> tuple[ModelResponse, str, Dict[str, Any]]:
    messages = [
        {"role": "system", "content": REASONER_SYSTEM_PROMPT},
        {"role": "user", "content": _build_reasoner_context(state, solve_state)},
    ]
    use_stream = bool(getattr(agent.config, "reason_streaming", True))
    start = time.perf_counter()

    if not use_stream:
        response = normalize_model_response(
            agent.client.chat(
                messages=messages,
                temperature=float(getattr(agent.config, "policy_temperature", 0.2)),
                max_tokens=int(getattr(agent.config, "reason_max_tokens", 8192)),
                thinking_mode=bool(getattr(agent.config, "reason_thinking_mode", True)),
            )
        )
        return response, str(response.content or ""), {
            "streamed": False,
            "truncated": response.was_truncated,
            "elapsed_seconds": round(time.perf_counter() - start, 3),
        }

    stream = agent.client.chat(
        messages=messages,
        temperature=float(getattr(agent.config, "policy_temperature", 0.2)),
        max_tokens=int(getattr(agent.config, "reason_max_tokens", 8192)),
        thinking_mode=bool(getattr(agent.config, "reason_thinking_mode", True)),
        stream=True,
    )
    streamed_text = ""
    pending_stream_text = ""
    last_stream_emit = time.perf_counter()
    finish_reason = "stop"
    truncated = False
    timeout_triggered = threading.Event()
    chunk_queue: "queue.Queue[Any]" = queue.Queue()
    sentinel = object()
    stream_error: list[BaseException] = []

    def producer() -> None:
        try:
            for chunk in _iterate_stream_chunks(stream):
                if timeout_triggered.is_set():
                    break
                chunk_queue.put(chunk)
        except BaseException as exc:
            stream_error.append(exc)
        finally:
            chunk_queue.put(sentinel)

    thread = threading.Thread(target=producer, daemon=True)
    thread.start()
    deadline = time.perf_counter() + round_timeout_seconds
    try:
        while True:
            remaining = deadline - time.perf_counter()
            if remaining <= 0:
                timeout_triggered.set()
                truncated = True
                finish_reason = "time_limit"
                break
            try:
                chunk = chunk_queue.get(timeout=min(1.0, remaining))
            except queue.Empty:
                continue
            if chunk is sentinel:
                break
            choices = getattr(chunk, "choices", None) or []
            if not choices:
                continue
            delta = getattr(choices[0], "delta", None)
            if delta is None:
                continue
            piece = _delta_value(delta, "content")
            if piece:
                text_piece = str(piece)
                streamed_text += text_piece
                pending_stream_text += text_piece
            reasoning_piece = _delta_value(delta, "reasoning_content")
            if reasoning_piece:
                text_piece = str(reasoning_piece)
                streamed_text += text_piece
                pending_stream_text += text_piece
            now = time.perf_counter()
            if pending_stream_text and (
                len(pending_stream_text) >= 200 or now - last_stream_emit >= 0.5
            ):
                emit_runtime_event(
                    "reasoning_stream_delta",
                    {
                        "text": pending_stream_text,
                        "output_tokens": _count_tokens(streamed_text),
                    },
                )
                pending_stream_text = ""
                last_stream_emit = now
            if _count_tokens(streamed_text) >= token_threshold:
                streamed_text = _truncate_to_tokens(streamed_text, token_threshold)
                timeout_triggered.set()
                truncated = True
                finish_reason = "token_limit"
                break
            chunk_finish_reason = getattr(choices[0], "finish_reason", None)
            if chunk_finish_reason:
                finish_reason = str(chunk_finish_reason)
    finally:
        if pending_stream_text:
            emit_runtime_event(
                "reasoning_stream_delta",
                {
                    "text": pending_stream_text,
                    "output_tokens": _count_tokens(streamed_text),
                },
            )
        timeout_triggered.set()
        thread.join(timeout=1.0)
        if stream_error and not truncated:
            raise stream_error[0]

    response = ModelResponse(
        content=streamed_text,
        tool_calls=[],
        finish_reason=finish_reason,
    )
    return response, streamed_text, {
        "streamed": True,
        "truncated": truncated or finish_reason in {"length", "time_limit", "token_limit"},
        "elapsed_seconds": round(time.perf_counter() - start, 3),
    }


def _iterate_stream_chunks(stream: Any) -> Iterator[Any]:
    for chunk in stream:
        yield chunk


def _delta_value(delta: Any, key: str) -> Any:
    if isinstance(delta, dict):
        return delta.get(key)
    return getattr(delta, key, None)


def after_reason(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = _solve_state(state)
    if bool(solve_state.get("lemma_summary_requested")) and module_enabled(
        solve_state,
        "summarizer",
    ):
        return "summarize"
    return "verify_reasoning"


def _build_reasoner_context(state: Dict[str, Any], solve_state: Dict[str, Any]) -> str:
    skill = solve_state.get("skill_context", {})
    skill = skill if isinstance(skill, dict) else {}
    selected = skill.get("selected_skill_labels") or skill.get("selected_skills") or []
    selected = [str(item).strip() for item in selected if str(item).strip()][:3]
    return json.dumps(
        {
            "原题": str(state.get("problem") or solve_state.get("problem") or ""),
            "Skill": {
                "name": str(
                    skill.get("skill_label") or (selected[0] if selected else "")
                ).strip(),
                "selected_skills": selected,
                "content": str(skill.get("reference_text") or "").strip()[:12000],
            },
            "引理库": _lemma_library(solve_state),
            "上一步尝试过的思考": _truncate_to_tokens(
                str(solve_state.get("previous_reasoning_output") or ""),
                4096,
            ),
        },
        ensure_ascii=False,
        indent=2,
    )


def _lemma_library(solve_state: Dict[str, Any]) -> list[str]:
    return list(dict.fromkeys(_string_list(solve_state.get("verified_lemmas"))))[:24]


def _summary_trigger_reason(
    *,
    output_tokens: int,
    elapsed_seconds: float,
    truncated: bool,
    token_threshold: int,
    time_threshold: int,
) -> str:
    if output_tokens >= token_threshold:
        return "output_token_threshold"
    if elapsed_seconds >= max(1, time_threshold):
        return "round_time_threshold"
    if truncated:
        return "truncated"
    return ""


def _encoding() -> Any:
    global _TOKEN_ENCODING
    if _TOKEN_ENCODING is None:
        try:
            _TOKEN_ENCODING = tiktoken.get_encoding("cl100k_base")
        except Exception:
            _TOKEN_ENCODING = False
    return _TOKEN_ENCODING


def _count_tokens(text: Any) -> int:
    value = str(text or "")
    if not value:
        return 0
    encoding = _encoding()
    if encoding:
        return len(encoding.encode(value))
    return max(1, (len(value) + 3) // 4)


def _truncate_to_tokens(text: Any, limit: int) -> str:
    value = str(text or "")
    limit = max(1, int(limit))
    if _count_tokens(value) <= limit:
        return value
    encoding = _encoding()
    if encoding:
        return encoding.decode(encoding.encode(value)[:limit]).strip()
    return value[: limit * 4].strip()


def _parse_reasoner_output(raw: str) -> Dict[str, Any]:
    text = str(raw or "").strip()
    status = _infer_status(text)
    conclusions = _extract_conclusions(text)
    return {
        "reasoning": text,
        "conclusions": conclusions,
        "status": status,
        "result_status": "success" if status != "受阻" else "blocked",
    }


def _infer_status(text: str) -> str:
    done_markers = (
        "最终答案",
        "答案是",
        "因此答案",
        "问题得解",
        "已完成",
        "final answer",
        "final_answer",
        "completed",
        "done",
        "therefore",
    )
    blocked_markers = (
        "卡住",
        "无法",
        "不能确定",
        "受阻",
        "blocked",
        "unable",
        "incomplete",
    )
    if any(marker in text.lower() for marker in [item.lower() for item in done_markers]):
        return "已完成"
    if any(marker in text.lower() for marker in [item.lower() for item in blocked_markers]):
        return "受阻"
    return "有进展" if text else "受阻"


def _extract_conclusions(text: str) -> list[str]:
    conclusions: list[str] = []
    for line in str(text or "").splitlines():
        item = line.strip()
        if not item:
            continue
        if any(marker in item for marker in ("因此", "结论", "可得", "所以", "therefore")):
            conclusions.append(item)
    if not conclusions and text.strip():
        conclusions.append(text.strip().splitlines()[-1].strip())
    return list(dict.fromkeys(conclusions))[:3]


def _commit_reasoning_artifact(
    *,
    solve_state: Dict[str, Any],
    reasoner_output: str,
    parsed: Dict[str, Any],
    used_rounds: int,
    action_request_error: str,
    reason_elapsed_seconds: float,
    summary_requested: bool,
) -> Dict[str, Any]:
    result_status = str(parsed.get("result_status") or "blocked")
    artifacts = dict(solve_state.get("reasoning_artifacts", {}) or {})
    artifact_id = _new_artifact_id(artifacts)
    artifact = {
        "artifact_id": artifact_id,
        "artifact_type": "reasoner_output",
        "content": str(reasoner_output or "").strip(),
        "status": "candidate" if result_status == "success" else "incomplete",
        "reasoner_status": str(parsed.get("status") or ""),
        "conclusions": list(parsed.get("conclusions") or []),
        "proof": {
            "status": parsed.get("status", ""),
            "reasoning": parsed.get("reasoning", ""),
            "conclusions": parsed.get("conclusions", []),
        },
        "verification": {"status": "pending", "submitted_status": result_status},
    }
    artifacts[artifact_id] = artifact

    return merge_solve_state(
        solve_state,
        current_phase="reasoning_pending_verification",
        reasoner_status=str(parsed.get("status") or ""),
        pending_reasoning_artifact_ids=[artifact_id],
        reasoning_verification_status="pending",
        lemma_summary_requested=bool(summary_requested),
        previous_reasoning_output=_truncate_to_tokens(reasoner_output, 4096),
        reasoning_artifacts=artifacts,
        reasoning_elapsed_seconds=round(max(0.0, reason_elapsed_seconds), 3),
        action_request_error=action_request_error,
        used_reasoning_rounds=int(solve_state.get("used_reasoning_rounds", 0) or 0)
        + max(0, int(used_rounds)),
    )


def _new_artifact_id(artifacts: Dict[str, Any]) -> str:
    index = 1
    while f"reasoning_artifact_{index}" in artifacts:
        index += 1
    return f"reasoning_artifact_{index}"


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        value = [value] if value else []
    return [str(item).strip() for item in value if str(item).strip()]


__all__ = [
    "REASONER_SYSTEM_PROMPT",
    "REASON_SYSTEM_PROMPT",
    "after_reason",
    "model_response_trace",
    "reason_node",
]
