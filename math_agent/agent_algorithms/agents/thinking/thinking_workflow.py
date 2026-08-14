from __future__ import annotations

import time
from typing import Any, Dict

from math_agent.agent_algorithms.state import (
    NodeResult,
    merge_solve_state,
    module_enabled,
    refresh_remaining_budget,
    soft_deadline_reached,
)

from .reason_agent import (
    _call_reasoner,
    _commit_reasoning_artifact,
)
from .summarizer_agent import summarize_reasoning


def reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """执行一轮推理并提交压缩历史和候选引理。"""

    node_started_at = time.time()
    node_timer = time.perf_counter()
    solve_state = _solve_state(state)

    if soft_deadline_reached(solve_state):
        updated = merge_solve_state(
            solve_state,
            current_phase="soft_deadline_reached",
            next_decision="format_answer",
        )
        return {
            "solve_state": refresh_remaining_budget(updated),
            "trace": [
                {
                    "stage": "reason",
                    "event_type": "soft_deadline_reached",
                    "content": {
                        "used_reasoning_rounds": int(
                            solve_state.get("used_reasoning_rounds", 0) or 0
                        ),
                        "verified_lemma_count": len(
                            solve_state.get("verified_lemmas", []) or []
                        ),
                        "next": "答案整理",
                    },
                }
            ],
        }

    if not module_enabled(solve_state, "reasoning"):
        output = "推理模块已关闭，本轮没有生成新的数学结论。"
        updated = _commit_reasoning_artifact(
            solve_state=solve_state,
            reasoner_output=output,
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
    round_number = int(solve_state.get("used_reasoning_rounds", 0) or 0) + 1
    problem = str(state.get("problem") or solve_state.get("problem") or "").strip()
    summary_task = None
    if module_enabled(solve_state, "summarizer"):
        summary_task = lambda reasoner_output: summarize_reasoning(
            agent,
            {
                "problem": problem,
                "reasoner_output": reasoner_output,
                "verified_lemmas": solve_state.get("verified_lemmas", []),
            },
        )

    try:
        response, raw_output, round_meta = _call_reasoner(
            agent,
            problem=problem,
            solve_state=solve_state,
            summary_task=summary_task,
        )
    except Exception as exc:  # noqa: BLE001
        updated = merge_solve_state(
            solve_state,
            current_phase="reasoning_request_failed",
            next_decision="format_answer",
            reasoning_request_error=f"{type(exc).__name__}: {exc}",
        )
        return {
            "solve_state": refresh_remaining_budget(updated),
            "trace": [
                {
                    "stage": "reason",
                    "event_type": "reasoning_request_failed",
                    "content": {
                        "error_type": type(exc).__name__,
                        "verified_lemma_count": len(
                            solve_state.get("verified_lemmas", []) or []
                        ),
                        "next": "答案整理",
                    },
                }
            ],
        }
    raw_output = str(raw_output or response.content or "").strip()
    if not raw_output:
        raise RuntimeError("Reasoner returned an empty response.")

    round_truncated = bool(round_meta.get("truncated")) or response.was_truncated
    output = raw_output
    trace: list[Dict[str, Any]] = [
        {
            "stage": "reason",
            "event_type": "reason_round_completed",
            "content": {
                "round": round_number,
                "truncated": round_truncated,
                "elapsed_seconds": round_meta.get("elapsed_seconds", 0.0),
                "llm_response": output,
                "finish_reason": response.finish_reason,
            },
        }
    ]

    lemma_summary = round_meta.get("lemma_summary")
    summary_completed = isinstance(lemma_summary, dict) and bool(lemma_summary)
    updated = _commit_reasoning_artifact(
        solve_state=solve_state,
        reasoner_output=output,
        used_rounds=1,
        action_request_error=("reasoning_round_truncated" if round_truncated else ""),
        reason_elapsed_seconds=time.perf_counter() - node_timer,
        summary_requested=not summary_completed,
    )
    summary_trace: list[Dict[str, Any]] = []
    if summary_completed:
        pending_ids = list(updated.get("pending_reasoning_artifact_ids", []) or [])
        artifact_id = str(pending_ids[-1]) if pending_ids else ""
        lemma_summary = {
            **lemma_summary,
            "artifact_id": artifact_id,
            "verification_status": "pending",
        }
        updated = merge_solve_state(
            updated,
            pending_lemma_candidates=lemma_summary,
            lemma_next_decision="verify_reasoning",
            lemma_summary_requested=False,
        )
        summary_trace.append(
            {
                "stage": "summarize",
                "event_type": "lemma_candidates_created",
                "content": {
                    "artifact_id": artifact_id,
                    "status": lemma_summary.get("status", "empty"),
                    "lemma_candidate_count": len(
                        lemma_summary.get("lemma_candidates", [])
                    ),
                    "lemma_candidates": list(
                        lemma_summary.get("lemma_candidates", [])
                    ),
                    "llm_response": str(lemma_summary.get("llm_response") or ""),
                },
            }
        )
    return {
        "solve_state": refresh_remaining_budget(updated),
        "trace": [
            *trace,
            {
                "stage": "reason",
                "event_type": (
                    "reasoning_truncated"
                    if round_truncated
                    else "reasoning_artifact_submitted"
                ),
                "content": {"summary_requested": not summary_completed},
            },
            *summary_trace,
        ],
    }


def after_reason(agent: Any, state: Dict[str, Any]) -> str:
    """根据总结状态选择引理总结或验证节点。"""

    del agent
    solve_state = _solve_state(state)
    if str(solve_state.get("next_decision") or "").lower() == "format_answer":
        return "format_answer"
    if bool(solve_state.get("lemma_summary_requested")) and module_enabled(
        solve_state,
        "summarizer",
    ):
        return "summarize"
    return "verify_reasoning"


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    """从图状态中安全读取内部求解状态。"""

    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


__all__ = ["after_reason", "reason_node"]
