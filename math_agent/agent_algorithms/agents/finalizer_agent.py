from __future__ import annotations

import json
import re
from typing import Any, Dict

from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.state import (
    NodeResult,
    merge_solve_state,
    module_enabled,
    record_unknown_cause,
    safe_int,
    state_value,
)


ANSWER_BEGIN = "[[ANSWER_BEGIN]]"
ANSWER_END = "[[ANSWER_END]]"
TAGGED_ANSWER_BEGIN = "[answer]"
TAGGED_ANSWER_END = "[answer]"

COVERAGE_CHECKER_PROMPT = """
你是数学解题覆盖检查器（Coverage Checker）。

输入只有两部分：
1. 原题
2. 已验证引理库（Verified Lemmas）

你只判断：这些已经确认正确的引理，是否足以完整回答原题的全部要求。

职责边界：
1. 必须把输入引理视为正确，不得重新验证、质疑或证明引理。
2. 不得重新求解题目，不得补充引理库中没有的新结论。
3. 必须检查原题的每一个目标是否都已被引理覆盖，包括证明、计算、分类、构造等要求。
4. 只有能够直接依据引理库整理出完整答案时，才判断为 SUFFICIENT。

只输出以下判断，不要输出理由或任何其他内容：
[COVERAGE]SUFFICIENT 或 INSUFFICIENT[/COVERAGE]
""".strip()

FINAL_ANSWER_FORMATTER_PROMPT = """
你是最终答案整理器。

你的任务是根据原题和已验证引理库，整理出能够直接回答原题的最终自然语言答案。

你只能使用已经提供的题目信息和已验证引理，不得重新求解题目，不得引入新的数学结论，不得调用任何工具，也不得暴露内部流程、引理编号、步骤编号、状态字段或系统标识。

请综合全部与原题相关的已验证引理，按照自然、连贯、简洁的方式组织答案。你可以对已有结论进行必要的语言整理、顺序调整和简单逻辑衔接，但不得补充任何尚未被验证的新推理。

最终答案应当尽可能完整覆盖原题的全部要求，包括必要的结论、关键理由和对应的小问。不要机械罗列引理，也不要描述“根据引理 L1、L2”等内部信息，而应将这些内容转化为正常的数学解答文本。

如果已有已验证引理足以形成完整解答，则整理成完整、清晰、简洁的最终答案。

如果已有推理结果仍存在少量缺口，也必须基于当前已有的可靠结论整理出最可信、最完整的答案，不得输出 UNKNOWN、无法作答、推理失败等内容，也不得自行补造缺失结论。

不要输出 JSON。

不要输出 Markdown 标题、代码块或其他结构化格式。

只输出自然语言数学答案。

最终答案必须严格放在一对 [answer] 标记之间，格式如下：

[answer]
最终答案正文
[answer]

除这一对 [answer] 标记和其中的最终答案正文之外，不要输出任何其他内容。
""".strip()


class CoverageCheckerAgent:
    """判断已验证引理是否覆盖原题全部要求，不重新验证引理。"""

    def __init__(
        self,
        client: Any,
        *,
        max_tokens: int = 256,
        temperature: float = 0.0,
        thinking_mode: bool = False,
    ) -> None:
        self.client = client
        self.max_tokens = max(16, int(max_tokens))
        self.temperature = float(temperature)
        self.thinking_mode = bool(thinking_mode)

    def check(self, problem: str, verified_lemmas: list[str]) -> Dict[str, Any]:
        if not verified_lemmas:
            return {
                "status": "insufficient",
                "source": "empty_lemma_library",
            }
        if not callable(getattr(self.client, "chat", None)):
            return {
                "status": "insufficient",
                "source": "client_unavailable",
            }

        context = {
            "原题": str(problem or "").strip(),
            "已验证引理库": verified_lemmas,
        }
        try:
            response = normalize_model_response(
                self.client.chat(
                    messages=[
                        {"role": "system", "content": COVERAGE_CHECKER_PROMPT},
                        {
                            "role": "user",
                            "content": json.dumps(context, ensure_ascii=False, indent=2),
                        },
                    ],
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    thinking_mode=self.thinking_mode,
                )
            )
            result = _parse_coverage_response(response.content or "")
            result["source"] = "coverage_checker_llm"
            return result
        except Exception as exc:  # noqa: BLE001
            return {
                "status": "insufficient",
                "source": "coverage_checker_error",
                "error": f"{type(exc).__name__}: {exc}",
            }


def check_coverage_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    solve_state = state_value(state, "solve_state", {}) or {}
    solve_state = solve_state if isinstance(solve_state, dict) else {}
    verified_lemmas = _string_list(solve_state.get("verified_lemmas"))

    if module_enabled(solve_state, "coverage_checker"):
        config = getattr(agent, "config", None)
        checker = CoverageCheckerAgent(
            getattr(agent, "client", None),
            max_tokens=int(getattr(config, "coverage_checker_max_tokens", 256)),
            temperature=float(getattr(config, "coverage_checker_temperature", 0.0)),
            thinking_mode=bool(
                getattr(config, "coverage_checker_thinking_mode", False)
            ),
        )
        result = checker.check(
            str(state.get("problem") or solve_state.get("problem") or ""),
            verified_lemmas,
        )
    else:
        result = {
            "status": "sufficient" if verified_lemmas else "insufficient",
            "source": "coverage_checker_disabled",
        }

    sufficient = result.get("status") == "sufficient"
    used_rounds = safe_int(solve_state.get("used_reasoning_rounds"), 0)
    max_rounds = max(1, safe_int(solve_state.get("max_reasoning_rounds"), 10))
    if sufficient:
        next_decision = "format_answer"
    elif used_rounds < max_rounds:
        next_decision = "reason"
    else:
        next_decision = "finalize"

    updated = merge_solve_state(
        solve_state,
        current_phase=(
            "coverage_sufficient" if sufficient else "coverage_insufficient"
        ),
        coverage_status=result.get("status", "insufficient"),
        coverage_source=str(result.get("source") or ""),
        coverage_error=str(result.get("error") or ""),
        final_submission_ready=sufficient,
        next_decision=next_decision,
    )
    return {
        "solve_state": updated,
        "trace": [
            {
                "stage": "coverage_check",
                "event_type": (
                    "coverage_sufficient" if sufficient else "coverage_insufficient"
                ),
                "content": {
                    "status": "充分" if sufficient else "不充分",
                    "verified_lemma_count": len(verified_lemmas),
                    "next": (
                        "答案整理"
                        if next_decision == "format_answer"
                        else "继续推理"
                        if next_decision == "reason"
                        else "结束循环"
                    ),
                    "source": result.get("source", ""),
                },
            }
        ],
    }


def after_coverage_check(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    decision = str(
        (state_value(state, "solve_state", {}) or {}).get("next_decision") or ""
    ).strip().lower()
    if decision == "reason":
        return "reason"
    if decision == "format_answer":
        return "format_answer"
    return "finalize"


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
                    "stage": "format_answer",
                    "event_type": "answer_formatted",
                    "content": {"answer_valid": True, "source": "fallback_artifacts"},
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
                "stage": "format_answer",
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
    verified = state_value(state, "verified_reasoning_artifacts", {}) or {}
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
        "source": source if answer else "fallback_artifacts",
        "metadata": {
            "verified_count": len(verified),
            "candidate_count": len(candidates),
        },
    }
    final_solve_state = merge_solve_state(
        solve_state,
        current_phase="finalized",
        verification_status="passed" if final_answer else "answer_unavailable",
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
                "stage": "finalize",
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


def _parse_coverage_response(raw: str) -> Dict[str, str]:
    text = str(raw or "").strip()
    status_match = re.search(
        r"\[COVERAGE\]\s*(SUFFICIENT|INSUFFICIENT)\s*\[/COVERAGE\]",
        text,
        re.IGNORECASE,
    )
    if not status_match:
        return {"status": "insufficient"}
    return {"status": status_match.group(1).strip().lower()}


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
    return {
        "原题": str(state.get("problem") or solve_state.get("problem") or ""),
        "已验证引理库": _string_list(solve_state.get("verified_lemmas")),
    }


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        value = [value] if value else []
    return list(
        dict.fromkeys(str(item).strip() for item in value if str(item).strip())
    )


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
    compiled_artifact = _compiled_answer_artifact(answer, source="fallback_artifacts")
    return {
        "round": int(state_value(state, "round_id", 0) or 0),
        "candidate_id": 0,
        "source": "fallback_artifacts",
        "raw_response": "",
        "policy_artifact": {
            "action": "submit_answer",
            "conclusions": [],
            "answer_formatter_used": False,
            "status": "verified" if answer else "partial",
            "method": "fallback_verified_artifacts",
            "confidence": 0.5 if answer else 0.0,
        },
        "compiled_artifact": compiled_artifact,
        "content": answer,
        "answer": answer,
        "answer_valid": bool(answer),
        "precheck_valid": bool(answer),
        "failure_type": "" if answer else "no_available_artifacts",
        "answer_formatter_used": False,
    }


def _fallback_answer_from_state(state: Dict[str, Any]) -> str:
    candidates = _candidates_from_verified(state)
    if candidates:
        answer = _usable_answer(candidates[0].get("answer") or candidates[0].get("content"))
        if answer:
            return answer
    solve_state = state_value(state, "solve_state", {}) or {}
    solve_state = solve_state if isinstance(solve_state, dict) else {}
    verified_lemmas = _string_list(solve_state.get("verified_lemmas"))
    if verified_lemmas:
        return "\n".join(verified_lemmas)
    verified = state_value(state, "verified_reasoning_artifacts", {}) or {}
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
    solve_state = solve_state if isinstance(solve_state, dict) else {}
    verified_lemmas = _string_list(solve_state.get("verified_lemmas"))
    verified = state_value(state, "verified_reasoning_artifacts", {}) or {}
    if not isinstance(verified, dict):
        verified = {}

    conclusions = [
        {
            "lemma_id": f"verified_lemma_{index}",
            "part_id": index,
            "role": "logical",
            "lemma_type": "logical",
            "content": content,
            "proof": content,
            "tool_ids": [],
            "depends_on": [],
            "status": "verified",
        }
        for index, content in enumerate(verified_lemmas, start=1)
    ]
    if not conclusions:
        for index, (artifact_id, item) in enumerate(verified.items(), start=1):
            if not isinstance(item, dict):
                continue
            content = str(item.get("result") or item.get("content") or "").strip()
            if not content:
                continue
            conclusions.append(
                {
                    "lemma_id": str(item.get("artifact_id") or artifact_id),
                    "part_id": index,
                    "role": "logical",
                    "lemma_type": "logical",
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
                "method": "finalizer_verified_artifacts",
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
    "COVERAGE_CHECKER_PROMPT",
    "FINAL_ANSWER_FORMATTER_PROMPT",
    "CoverageCheckerAgent",
    "after_coverage_check",
    "check_coverage_node",
    "finalize_answer_node",
    "format_answer_node",
]
