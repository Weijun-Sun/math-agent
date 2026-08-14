"""竞赛平台固定加载的数学推理 Agent。"""

from __future__ import annotations

import time
from typing import Any
from uuid import uuid4

from math_agent.agent_algorithms.agents.thinking.summarizer_agent import (
    SummarizerAgent,
)
from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.state import (
    InternGraphState,
    initial_solve_state,
)
from math_agent.agent_algorithms.workflow import build_workflow


CORE_MODULE_SWITCHES = {
    "reasoning": True,
    "summarizer": True,
    "reasoning_verification": True,
    "coverage_checker": True,
    "answer_formatter": True,
}


class ReasoningAgent:
    """平台通过 ``ReasoningAgent(client=official_client)`` 创建的入口类。"""

    def __init__(self, client, *args, **kwargs):
        """使用平台注入的 Client 初始化推理工作流。"""

        del args
        if not callable(getattr(client, "chat", None)):
            raise TypeError("ReasoningAgent requires a callable client.chat() method.")

        self.client = client
        self.config = kwargs.get("config") or AgentConfig()
        self.summarizer_agent = SummarizerAgent(
            client,
            max_tokens=int(self.config.summarizer_max_tokens),
            temperature=float(self.config.summarizer_temperature),
            thinking_mode=bool(self.config.summarizer_thinking_mode),
        )
        self.workflow = build_workflow(self)

    def solve(self, problem: str, metadata: dict) -> dict:
        """求解一道数学题并返回平台要求的结果字典。"""

        started_at = time.perf_counter()
        idx = metadata.get("idx") if isinstance(metadata, dict) else None
        try:
            if not isinstance(metadata, dict):
                raise TypeError("metadata must be a dict provided by the platform.")
            state = _build_initial_state(problem, metadata, self.config)
            final_state = self.workflow.invoke(
                state,
                config={"recursion_limit": int(self.config.graph_recursion_limit)},
            )
            return _success_result(
                final_state,
                elapsed_seconds=time.perf_counter() - started_at,
            )
        except Exception as exc:  # noqa: BLE001
            summary = _thinking_summary(state) if "state" in locals() else {}
            return _error_result(
                idx,
                type(exc).__name__,
                str(exc),
                summary,
                elapsed_seconds=time.perf_counter() - started_at,
            )


def _build_initial_state(
    problem: str,
    metadata: dict[str, Any],
    config: AgentConfig,
) -> InternGraphState:
    """根据题目和元数据创建独立的初始图状态。"""

    public_metadata = _sanitize_metadata(metadata)
    session_id = str(public_metadata.get("session_id") or _new_id("session"))
    max_rounds = max(
        1,
        min(
            10,
            int(public_metadata.get("max_reasoning_rounds", config.max_reasoning_rounds)),
        ),
    )
    runtime = {
        "max_reasoning_rounds": max_rounds,
        "module_switches": dict(CORE_MODULE_SWITCHES),
    }
    solve_state = initial_solve_state(runtime, session_id=session_id)
    solve_state["problem"] = str(problem or "")
    solve_state["problem_timeout_seconds"] = float(config.problem_timeout_seconds)
    solve_state["soft_deadline_seconds"] = float(config.soft_deadline_seconds)
    solve_state["soft_deadline_at"] = time.monotonic() + float(
        config.soft_deadline_seconds
    )

    return {
        "problem": str(problem or ""),
        "metadata": public_metadata,
        "session_id": session_id,
        "solve_state": solve_state,
        "event_log": [
            {
                "event_id": "event_00001",
                "node": "input",
                "stage": "input",
                "event_type": "problem_received",
                "content": {
                    "idx": public_metadata.get("idx"),
                    "problem": str(problem or ""),
                },
            }
        ],
    }


def _success_result(
    final_state: dict[str, Any],
    *,
    elapsed_seconds: float,
) -> dict[str, Any]:
    """把完成的图状态整理为成功结果。"""

    final_response = str(final_state.get("final_response") or "").strip()
    if not final_response or final_response.upper() == "UNKNOWN":
        raise RuntimeError("Workflow finished without a valid final answer.")
    metadata = final_state.get("metadata", {})
    idx = metadata.get("idx") if isinstance(metadata, dict) else None
    summary = _thinking_summary(final_state)
    return {
        "idx": idx,
        "status": "success",
        "final_response": final_response,
        **summary,
        "elapsed_seconds": round(max(0.0, elapsed_seconds), 3),
        "trace": _build_trace(summary, status="success"),
    }


def _thinking_summary(state: dict[str, Any]) -> dict[str, Any]:
    """整理压缩思考、候选引理和已验证引理。"""

    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        solve_state = {}

    candidate_lemmas: list[str] = []
    event_log = state.get("event_log", []) if isinstance(state, dict) else []
    if isinstance(event_log, list):
        for event in event_log:
            if not isinstance(event, dict):
                continue
            content = event.get("content", {})
            if not isinstance(content, dict):
                continue
            candidates = content.get("lemma_candidates", [])
            if not isinstance(candidates, list):
                continue
            for candidate in candidates:
                text = str(candidate or "").strip()
                if text and text not in candidate_lemmas:
                    candidate_lemmas.append(text)

    verified_lemmas = _string_list(solve_state.get("verified_lemmas"))
    thought_history: list[dict[str, Any]] = []
    raw_history = solve_state.get("thought_history", [])
    if isinstance(raw_history, list):
        for index, item in enumerate(raw_history, start=1):
            if not isinstance(item, dict):
                continue
            content = str(item.get("content") or "").strip()
            if not content:
                continue
            try:
                round_number = max(1, int(item.get("round", index) or index))
            except (TypeError, ValueError):
                round_number = index
            thought_history.append({"round": round_number, "content": content})
    thought_history.sort(key=lambda item: item["round"])

    return {
        "rounds": int(solve_state.get("used_reasoning_rounds", 0) or 0),
        "coverage_status": str(solve_state.get("coverage_status") or "pending"),
        "candidate_lemmas": candidate_lemmas,
        "verified_lemmas": verified_lemmas,
        "thought_history": thought_history,
    }


def _error_result(
    idx: Any,
    error_type: str,
    message: str,
    summary: dict[str, Any],
    *,
    elapsed_seconds: float,
) -> dict[str, Any]:
    """把异常信息整理为可序列化的失败结果。"""

    return {
        "idx": idx,
        "status": "error",
        "final_response": "求解失败，未能生成有效答案。",
        "error": {
            "type": str(error_type or "RuntimeError"),
            "message": str(message or "Workflow failed."),
        },
        **summary,
        "elapsed_seconds": round(max(0.0, elapsed_seconds), 3),
        "trace": _build_trace(summary, status="error"),
    }


def _build_trace(
    summary: dict[str, Any],
    *,
    status: str,
) -> list[dict[str, Any]]:
    """生成不含原题和推理原文的公开求解轨迹。"""

    trace: list[dict[str, Any]] = []
    for item in summary.get("thought_history", []):
        if not isinstance(item, dict):
            continue
        trace.append(
            {
                "step": "thought_history",
                "content": {
                    "round": item.get("round"),
                    "summary": str(item.get("content") or ""),
                },
            }
        )

    trace.extend(
        [
            {
                "step": "candidate_lemmas",
                "content": list(summary.get("candidate_lemmas", [])),
            },
            {
                "step": "verified_lemmas",
                "content": list(summary.get("verified_lemmas", [])),
            },
            {
                "step": "finalize",
                "content": {
                    "status": status,
                    "rounds": int(summary.get("rounds", 0) or 0),
                    "coverage_status": str(
                        summary.get("coverage_status") or "pending"
                    ),
                },
            },
        ]
    )
    return trace


def _sanitize_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    """移除元数据中可能包含标准答案的字段。"""

    forbidden = {
        "answer",
        "answers",
        "final_answer",
        "gold_answer",
        "ground_truth",
        "judge",
        "judger",
        "reference_solution",
        "solution",
        "standard_answer",
    }
    return {
        str(key): value
        for key, value in metadata.items()
        if str(key).strip().lower() not in forbidden
    }


def _string_list(value: Any) -> list[str]:
    """将列表内容规范化为非空字符串。"""

    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _new_id(prefix: str) -> str:
    """生成带指定前缀的短随机标识。"""

    return f"{prefix}_{uuid4().hex[:12]}"


__all__ = ["ReasoningAgent"]
