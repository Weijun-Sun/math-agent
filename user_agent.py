"""竞赛平台固定加载的数学推理 Agent。"""

from __future__ import annotations

import time
from typing import Any
from uuid import uuid4

from math_agent.agent_algorithms.config import AgentConfig, load_agent_config
from math_agent.agent_algorithms.state import InternGraphState, initial_solve_state, render_trace
from math_agent.agent_algorithms.workflow import build_workflow


CORE_MODULE_SWITCHES = {
    "reasoning": True,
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
        self.config = kwargs.get("config") or load_agent_config()
        self.workflow = build_workflow(self)

    def solve(self, problem: str, metadata: dict) -> dict:
        """求解一道数学题并返回平台要求的结果字典。"""

        idx = metadata.get("idx") if isinstance(metadata, dict) else None
        try:
            if not isinstance(metadata, dict):
                raise TypeError("metadata must be a dict provided by the platform.")
            state = _build_initial_state(problem, metadata, self.config)
            final_state = self.workflow.invoke(
                state,
                config={"recursion_limit": int(self.config.graph_recursion_limit)},
            )
            return _success_result(final_state)
        except Exception as exc:  # noqa: BLE001
            summary = _thinking_summary(state) if "state" in locals() else {}
            return _error_result(
                idx,
                type(exc).__name__,
                str(exc),
                summary,
            )


def _build_initial_state(problem: str, metadata: dict[str, Any], config: AgentConfig) -> InternGraphState:
    """根据题目和元数据创建独立的初始图状态。"""

    public_metadata = _sanitize_metadata(metadata)
    session_id = str(public_metadata.get("session_id") or _new_id("session"))
    runtime = {
        "module_switches": dict(CORE_MODULE_SWITCHES),
    }
    solve_state = initial_solve_state(runtime, session_id=session_id)
    solve_state["problem"] = str(problem or "")
    solve_state["problem_timeout_seconds"] = float(config.problem_timeout_seconds)
    reasoning_started_at = time.monotonic()
    reasoning_deadline_seconds = float(
        getattr(
            config,
            "reasoning_soft_deadline_seconds",
            config.answer_finalization_deadline_seconds,
        )
    )
    solve_state["reasoning_started_at"] = reasoning_started_at
    solve_state["reasoning_deadline_seconds"] = reasoning_deadline_seconds
    solve_state["reasoning_deadline_at"] = (
        reasoning_started_at + reasoning_deadline_seconds
    )
    reserve_seconds = max(
        60.0,
        float(getattr(config, "answer_formatter_reserve_seconds", 240.0)),
    )
    answer_deadline = min(
        reasoning_deadline_seconds,
        float(config.answer_finalization_deadline_seconds),
        max(60.0, float(config.problem_timeout_seconds) - reserve_seconds),
    )
    # The deadline gates normal nodes, while the formatter still needs a
    # provider round of its own. Reserve the configured safety margin inside
    # the solve budget so a long in-flight Reasoner request cannot push the
    # complete item past the advertised wall-clock limit.
    safety_buffer = max(
        0.0,
        float(getattr(config, "reasoning_deadline_safety_buffer_seconds", 0.0)),
    )
    answer_deadline = max(60.0, answer_deadline - safety_buffer)
    solve_state["reasoning_deadline_seconds"] = answer_deadline
    solve_state["answer_finalization_deadline_seconds"] = answer_deadline
    solve_state["reasoning_deadline_at"] = reasoning_started_at + answer_deadline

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


def _success_result(final_state: dict[str, Any]) -> dict[str, Any]:
    """把完成的图状态整理为成功结果。"""

    metadata = final_state.get("metadata", {})
    idx = metadata.get("idx") if isinstance(metadata, dict) else None
    workflow_answer = str(final_state.get("final_response") or "").strip()
    final_response = workflow_answer
    solve_state = final_state.get("solve_state", {}) if isinstance(final_state, dict) else {}
    if not isinstance(solve_state, dict):
        solve_state = {}
    submission_ready = bool(solve_state.get("final_submission_ready"))
    return {
        "idx": idx,
        "final_response": final_response,
        "status": (
            "success"
            if submission_ready and final_response
            else "submitted"
            if submission_ready
            else "incomplete"
        ),
        **_thinking_summary(final_state),
        "coverage_check": _coverage_summary(final_state),
        "trace": _thinking_trace(final_state),
    }


def _thinking_summary(state: dict[str, Any]) -> dict[str, Any]:
    """Return public diagnostics for the continuous reasoning conversation."""

    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        solve_state = {}
    return {
        "rounds": int(solve_state.get("used_reasoning_rounds", 0) or 0),
        "problem_modeling": str(solve_state.get("problem_modeling") or ""),
        "latest_coverage_check": dict(
            solve_state.get("latest_coverage_check", {}) or {}
        ),
        "macro_state": dict(solve_state.get("macro_state", {}) or {}),
        "macro_metrics": {
            "checkpoint_count": int(solve_state.get("macro_checkpoint_count", 0) or 0),
            "controller_failures": int(solve_state.get("macro_controller_failures", 0) or 0),
            "dynamic_skill_injections": int(
                solve_state.get("dynamic_skill_injections", 0) or 0
            ),
            "dynamic_skill_none_count": int(
                solve_state.get("dynamic_skill_none_count", 0) or 0
            ),
            "dynamic_skill_last_trigger": str(
                solve_state.get("dynamic_skill_last_trigger") or "NONE"
            ),
            "first_representation_round": int(
                solve_state.get("first_representation_round", 0) or 0
            ),
            "first_sufficiency_round": int(
                solve_state.get("first_sufficiency_round", 0) or 0
            ),
        },
        "reasoning_messages": list(solve_state.get("reasoning_messages", []) or []),
    }


def _thinking_trace(state: dict[str, Any]) -> list[dict[str, Any]]:
    """按 main.py 本地输出同样的方式渲染 trace。"""

    event_log = state.get("event_log", []) if isinstance(state, dict) else []
    return render_trace(event_log)


def _coverage_summary(state: dict[str, Any]) -> dict[str, Any]:
    """读取最近一次推理覆盖检查结果。"""

    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    value = (
        solve_state.get("latest_coverage_check")
        or solve_state.get("coverage_check", {})
        if isinstance(solve_state, dict)
        else {}
    )
    return dict(value) if isinstance(value, dict) else {}


def _error_result(
    idx: Any,
    error_type: str,
    message: str,
    summary: dict[str, Any],
) -> dict[str, Any]:
    """把异常信息整理为可序列化的失败结果。"""

    return {
        "idx": idx,
        "final_response": "求解失败，未能生成有效答案。",
        "status": "error",
        "error": {
            "type": str(error_type or "RuntimeError"),
            "message": str(message or "Workflow failed."),
        },
        **{key: value for key, value in summary.items() if key != "trace"},
        "trace": list(summary.get("trace") or []),
    }


def _sanitize_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    """Return metadata that is safe for reasoning."""

    forbidden = {
        "answer",
        "answers",
        "final_answer",
        "gold_answer",
        "ground_truth",
        "judge",
        "judger",
        "reference_answer",
        "reference_solution",
        "solution",
        "standard_answer",
    }
    sanitized: dict[str, Any] = {}
    for key, value in metadata.items():
        normalized_key = str(key).strip().lower()
        if normalized_key in forbidden or normalized_key.endswith(("_answer", "_answers")):
            continue
        sanitized[str(key)] = value
    return sanitized


def _new_id(prefix: str) -> str:
    """生成带指定前缀的短随机标识。"""

    return f"{prefix}_{uuid4().hex[:12]}"


__all__ = ["ReasoningAgent"]

