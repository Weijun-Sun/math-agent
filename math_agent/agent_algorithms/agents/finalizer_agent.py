from __future__ import annotations

import json
import re
from typing import Any, Dict

from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.state import (
    NodeResult,
    merge_solve_state,
    record_unknown_cause,
    state_value,
)


ANSWER_BEGIN = "[[ANSWER_BEGIN]]"
ANSWER_END = "[[ANSWER_END]]"
TAGGED_ANSWER_BEGIN = "[answer]"
TAGGED_ANSWER_END = "[answer]"

FINAL_ANSWER_FORMATTER_PROMPT = """
你是最终答案整理器。
你只根据原题、结构化题意、步骤计划和已验证产物整理最终答案。
不得重新求解，不得引入新结论，不得调用工具，不得暴露内部步骤编号。
如果最后综合产物已经给出最终答案，优先使用它；否则综合所有已验证产物形成简洁答案。
最终答案必须放在两个 [answer] 标记之间，格式为：[answer]最终答案文本[answer]。
不要输出 JSON，不要输出 Markdown。
如果最终答案不够完整，也必须根据已有中间步骤产物整理出当前最可信的答案，不得输出 UNKNOWN。
""".strip()


def format_answer_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    candidates = [
        item
        for item in list(state_value(state, "compiled_candidates", []) or [])
        if isinstance(item, dict)
    ]
    if not candidates:
        candidates = _candidates_from_verified(state)
    if not candidates:
        return {
            "solve_state": merge_solve_state(
                state.get("solve_state", {}),
                current_phase="answer_formatting",
                compiled_candidates=[_fallback_candidate_from_state(state)],
            ),
            "trace": [
                {
                    "step": "format_answer",
                    "event_type": "answer_formatted",
                    "content": {"answer_valid": True, "source": "fallback_steps"},
                }
            ],
        }

    primary = _format_candidate_with_llm(agent, state, dict(candidates[0]))
    answer = _usable_answer(
        primary.get("answer")
        or (primary.get("compiled_artifact", {}) or {}).get("answer")
        or primary.get("content")
    ) or _fallback_answer_from_state(state)
    primary["answer"] = answer
    primary["content"] = answer
    primary["answer_valid"] = bool(answer)
    primary["precheck_valid"] = primary["answer_valid"]
    primary["compiled_artifact"] = _compiled_answer_artifact(
        answer,
        source=(
            "llm_answer_formatter"
            if bool(primary.get("answer_formatter_used"))
            else "format_passthrough"
        ),
    )
    updated = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="answer_formatting",
        compiled_candidates=[primary],
        policy_candidates=[primary],
        policy_artifact=primary.get("policy_artifact", {}),
    )
    return {
        "solve_state": updated,
        "trace": [
            {
                "step": "format_answer",
                "event_type": "answer_formatted",
                "content": {
                    "answer_valid": bool(primary["answer_valid"]),
                    "source": primary["compiled_artifact"]["source"],
                },
            }
        ],
    }


def finalize_answer_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    del agent
    solve_state = state_value(state, "solve_state", {}) or {}
    candidates = [
        item
        for item in list(state_value(state, "compiled_candidates", []) or [])
        if isinstance(item, dict)
    ]
    if not candidates:
        candidates = _candidates_from_verified(state)
    verified = state_value(state, "verified", {}) or {}
    if not isinstance(verified, dict):
        verified = {}

    answer = ""
    source = "answer_unavailable"
    if candidates:
        candidate = candidates[0]
        answer = _usable_answer(
            candidate.get("answer")
            or (candidate.get("compiled_artifact", {}) or {}).get("answer")
            or candidate.get("content")
        )
        source = str(
            ((candidate.get("compiled_artifact", {}) or {}).get("source"))
            or "compiled_candidate"
        )
    if not answer and verified:
        answer = "\n\n".join(
            str(item.get("result") or item.get("content") or "").strip()
            for item in verified.values()
            if isinstance(item, dict)
            and str(item.get("result") or item.get("content") or "").strip()
        ).strip()
        source = "verified"

    final_answer = answer or _fallback_answer_from_state(state)
    structured_result = {
        "final_answer": final_answer,
        "answer": final_answer,
        "source": source if answer else "fallback_steps",
        "metadata": {
            "verified_count": len(verified),
            "candidate_count": len(candidates),
        },
    }
    final_solve_state = merge_solve_state(
        solve_state,
        current_phase="finalized",
        verification_status="passed" if final_answer else "answer_unavailable",
        final_verification_status="passed" if final_answer else "answer_unavailable",
        final_submission_ready=bool(final_answer),
    )
    if not final_answer:
        final_solve_state = record_unknown_cause(
            final_solve_state,
            "no_verified_result",
            detail="没有可提交的已验证答案。",
        )
    return {
        "final_response": final_answer,
        "structured_result": structured_result,
        "solve_state": final_solve_state,
        "trace": [
            {
                "step": "finalize",
                "event_type": "answer_finalized" if final_answer else "answer_unavailable",
                "content": {
                    "final_answer": final_answer,
                    "source": structured_result["source"],
                },
            }
        ],
    }


def _usable_answer(value: Any) -> str:
    answer = str(value or "").strip()
    return answer if answer and answer.upper() != "UNKNOWN" else ""


def _compiled_answer_artifact(answer: Any, *, source: str) -> Dict[str, Any]:
    answer_text = str(answer or "").strip()
    return {
        "answer": answer_text,
        "answer_valid": bool(answer_text),
        "source": source,
    }


def _format_candidate_with_llm(
    agent: Any,
    state: Dict[str, Any],
    candidate: Dict[str, Any],
) -> Dict[str, Any]:
    if not callable(getattr(getattr(agent, "client", None), "chat", None)):
        candidate["answer_formatter_used"] = False
        return candidate
    try:
        response = normalize_model_response(
            agent.client.chat(
                messages=[
                    {"role": "system", "content": FINAL_ANSWER_FORMATTER_PROMPT},
                    {
                        "role": "user",
                        "content": json.dumps(
                            _answer_formatter_context(state),
                            ensure_ascii=False,
                            default=str,
                        ),
                    },
                ],
                temperature=0.0,
                max_tokens=int(
                    getattr(agent.config, "answer_formatter_max_tokens", 2048)
                ),
                thinking_mode=bool(
                    getattr(agent.config, "answer_formatter_thinking_mode", False)
                ),
            )
        )
        raw_response = str(response.content or "")
        answer = _extract_tagged_answer(raw_response)
    except Exception as exc:  # noqa: BLE001
        candidate["answer_formatter_used"] = False
        candidate["answer_formatter_error"] = f"{type(exc).__name__}: {exc}"
        return candidate

    answer = _usable_answer(answer)
    if answer:
        candidate["answer"] = answer
        candidate["content"] = answer
        candidate["answer_formatter_used"] = True
        candidate["raw_response"] = raw_response
    else:
        candidate["answer_formatter_used"] = False
    return candidate


def _answer_formatter_context(state: Dict[str, Any]) -> Dict[str, Any]:
    solve_state = state_value(state, "solve_state", {}) or {}
    solve_state = solve_state if isinstance(solve_state, dict) else {}
    parsed = solve_state.get("parsed", {})
    parsed = parsed if isinstance(parsed, dict) else {}
    plan_state = solve_state.get("plan_state", {})
    raw_steps = plan_state.get("steps", {}) if isinstance(plan_state, dict) else {}
    raw_steps = raw_steps if isinstance(raw_steps, dict) else {}
    verified = state_value(state, "verified", {}) or {}
    verified = verified if isinstance(verified, dict) else {}
    ordered_step_ids = list(raw_steps.keys()) or list(verified.keys())
    verified_steps = []
    for step_id in ordered_step_ids:
        item = verified.get(step_id)
        if not isinstance(item, dict):
            continue
        content = str(item.get("result") or item.get("content") or "").strip()
        if not content:
            continue
        raw_step = raw_steps.get(step_id, {})
        raw_step = raw_step if isinstance(raw_step, dict) else {}
        verified_steps.append(
            {
                "task": str(raw_step.get("task") or "").strip(),
                "result": content,
                "output_format": str(
                    item.get("output_format") or raw_step.get("output_format") or ""
                ).strip(),
                "allow_final_answer": bool(raw_step.get("allow_final_answer", False)),
            }
        )
    return {
        "problem": str(state.get("problem") or solve_state.get("problem") or ""),
        "parsed": {
            key: parsed.get(key)
            for key in (
                "subject", "subfield_candidates", "variables", "conditions",
                "hard_constraints", "target", "answer_type",
            )
            if parsed.get(key)
        },
        "verified_steps": verified_steps,
    }


def _extract_tagged_answer(raw: str) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    same_marker = re.search(r"\[answer\](.*?)\[answer\]", text, re.DOTALL | re.IGNORECASE)
    if same_marker:
        return same_marker.group(1).strip()
    match = re.search(r"\[answer\](.*?)\[/answer\]", text, re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else ""


def _fallback_candidate_from_state(state: Dict[str, Any]) -> Dict[str, Any]:
    answer = _fallback_answer_from_state(state)
    compiled_artifact = _compiled_answer_artifact(answer, source="fallback_steps")
    return {
        "round": int(state_value(state, "round_id", 0) or 0),
        "candidate_id": 0,
        "source": "fallback_steps",
        "raw_response": "",
        "policy_artifact": {
            "action": "submit_answer",
            "conclusions": [],
            "answer_formatter_used": False,
            "status": "verified" if answer else "partial",
            "method": "fallback_verified_steps",
            "confidence": 0.5 if answer else 0.0,
        },
        "compiled_artifact": compiled_artifact,
        "content": answer,
        "answer": answer,
        "answer_valid": bool(answer),
        "precheck_valid": bool(answer),
        "failure_type": "" if answer else "no_available_steps",
        "answer_formatter_used": False,
    }


def _fallback_answer_from_state(state: Dict[str, Any]) -> str:
    candidates = _candidates_from_verified(state)
    if candidates:
        answer = _usable_answer(candidates[0].get("answer") or candidates[0].get("content"))
        if answer:
            return answer
    verified = state_value(state, "verified", {}) or {}
    if isinstance(verified, dict):
        answer = "\n\n".join(
            str(item.get("result") or item.get("content") or "").strip()
            for item in verified.values()
            if isinstance(item, dict)
            and str(item.get("result") or item.get("content") or "").strip()
        ).strip()
        if answer:
            return answer
    return ""


def _candidates_from_verified(state: Dict[str, Any]) -> list[Dict[str, Any]]:
    solve_state = state_value(state, "solve_state", {}) or {}
    verified = state_value(state, "verified", {}) or {}
    if not isinstance(verified, dict):
        verified = {}
    plan_state = solve_state.get("plan_state", {})
    steps = {}
    if isinstance(plan_state, dict):
        raw_steps = plan_state.get("steps", {})
        if isinstance(raw_steps, dict):
            steps = raw_steps

    conclusions = []
    ordered_step_ids = list(steps.keys()) or list(verified.keys())
    for index, step_id in enumerate(ordered_step_ids, start=1):
        item = verified.get(step_id)
        if not isinstance(item, dict):
            continue
        content = str(item.get("result") or item.get("content") or "").strip()
        if not content:
            continue
        conclusions.append(
            {
                "conclusion_id": str(item.get("artifact_id") or step_id),
                "part_id": index,
                "role": "logical",
                "conclusion_type": "logical",
                "content": content,
                "proof": content,
                "tool_ids": list(item.get("tool_ids", []) or []),
                "depends_on": list(item.get("depends_on", []) or []),
                "status": "verified",
            }
        )
    if not conclusions:
        return []

    answer = "\n\n".join(
        content
        for content in [
            str(item.get("content") or item.get("proof") or "").strip()
            for item in conclusions
        ]
        if content and content.upper() != "UNKNOWN"
    ).strip()
    compiled_artifact = _compiled_answer_artifact(answer, source="verified")
    return [
        {
            "round": int(state_value(state, "round_id", 0) or 0),
            "candidate_id": 0,
            "source": "finalizer_verified",
            "raw_response": "",
            "policy_artifact": {
                "action": "submit_answer",
                "conclusions": conclusions,
                "answer_formatter_used": False,
                "status": "verified",
                "method": "finalizer_verified_steps",
                "confidence": 1.0,
            },
            "compiled_artifact": compiled_artifact,
            "content": str(compiled_artifact.get("answer") or ""),
            "answer": str(compiled_artifact.get("answer") or ""),
            "answer_valid": bool(compiled_artifact.get("answer_valid", False)),
            "precheck_valid": bool(compiled_artifact.get("answer_valid", False)),
            "failure_type": "" if compiled_artifact.get("answer_valid", False) else "no_verified_results",
            "answer_formatter_used": False,
        }
    ]


__all__ = [
    "ANSWER_BEGIN",
    "ANSWER_END",
    "TAGGED_ANSWER_BEGIN",
    "TAGGED_ANSWER_END",
    "FINAL_ANSWER_FORMATTER_PROMPT",
    "finalize_answer_node",
    "format_answer_node",
]
