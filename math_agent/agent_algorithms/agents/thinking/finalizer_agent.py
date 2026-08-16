from __future__ import annotations

import json
import re
from typing import Any, Dict

from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.state import (
    NodeResult,
    merge_solve_state,
    module_enabled,
    safe_int,
    soft_deadline_reached,
    state_value,
)


COVERAGE_CHECKER_PROMPT = """
你是多智能体数学求解系统中的覆盖检查器（Coverage Checker）。

你的唯一职责是判断：当前已验证引理库是否已经完整覆盖原题的全部作答要求，能否在不增加
任何新数学结论的前提下，直接交给最终答案整理器组织成答案。

输入只有两部分：
1. 原题
2. 已验证引理库（Verified Lemmas）

角色边界：
1. 你不是推理者，不得继续求解原题或探索新的证明方向。
2. 你不是验证者。输入引理已经通过验证，必须视为正确，不得重新证明、质疑或攻击它们。
3. 你不是答案整理器，不得撰写最终答案或补充引理之间缺失的推导。
4. 你只检查覆盖关系，不检查表达风格、篇幅或答案格式。

判断标准：
1. 逐项检查原题中的证明、计算、分类、构造以及所有小问。
2. 检查引理的适用条件是否与原题条件对应，并确认结论链不存在明显缺口。
3. 只有最终答案整理器仅靠现有引理做语言组织和简单逻辑衔接即可完整作答时，才判断为 SUFFICIENT。
4. 只要仍需新增一个数学命题、补做一种情形或重新推导关键步骤，就必须判断为 INSUFFICIENT。

只输出以下判断，不要输出理由或任何其他内容：
[COVERAGE]SUFFICIENT 或 INSUFFICIENT[/COVERAGE]
""".strip()

FINAL_ANSWER_FORMATTER_PROMPT = """
你是多智能体数学求解系统中的最终答案整理器（Final Answer Formatter）。

你的唯一职责是把系统已经得到的可靠数学内容编辑成能够直接提交的自然语言答案。你是内容
整理与表达角色，不是数学推理角色。

输入包括：
1. 原题；
2. 已验证引理库；
3. 仅在引理库为空时提供的最后一轮中间推理兜底。

角色边界：
1. 你不是推理者，不得重新求解原题、尝试新方法或推导新的数学结论。
2. 你不是总结者，不得从输入中重新抽取或创造引理。
3. 你不是验证者，不得修改、强化或否定已经验证的引理。
4. 你不是覆盖检查器，不得自行宣布证明是否充分，只需忠实整理收到的可靠内容。
5. 不得为了让答案显得完整而补造缺失步骤，也不得重新引入输入中不存在或未验证的命题。

整理要求：
1. 以原题要求为顺序，组合所有相关引理，允许做语言改写、顺序调整和不产生新结论的简单衔接。
2. 不得暴露内部流程、引理编号、步骤编号、状态字段或系统标识。
3. 引理库非空时只能使用原题与已验证引理；仅当引理库为空时，才允许使用最后一轮中间推理兜底。
4. 如果已有内容仍有缺口，只整理当前最可信、最完整的答案，不得输出 UNKNOWN、无法作答或推理失败，也不得自行填补缺口。

不要输出 JSON、Markdown 标题或代码块。最终答案必须严格放在一对 [answer] 标记之间：

[answer]
最终答案正文
[answer]

除此之外不要输出任何内容。
""".strip()


class CoverageCheckerAgent:
    """判断已验证引理是否足以回答原题。"""

    def __init__(
        self,
        client: Any,
        *,
        max_tokens: int = 256,
        temperature: float = 0.0,
        thinking_mode: bool = False,
    ) -> None:
        """初始化覆盖检查所需的 Client 和请求参数。"""

        self.client = client
        self.max_tokens = max(16, int(max_tokens))
        self.temperature = float(temperature)
        self.thinking_mode = bool(thinking_mode)

    def check(self, problem: str, verified_lemmas: list[str]) -> Dict[str, Any]:
        """判断已验证引理是否足以完整回答原题。"""

        if not verified_lemmas:
            return {"status": "insufficient", "source": "empty_lemma_library"}

        try:
            response = normalize_model_response(
                self.client.chat(
                    messages=[
                        {"role": "system", "content": COVERAGE_CHECKER_PROMPT},
                        {
                            "role": "user",
                            "content": json.dumps(
                                {
                                    "原题": str(problem or "").strip(),
                                    "已验证引理库": verified_lemmas,
                                },
                                ensure_ascii=False,
                                indent=2,
                            ),
                        },
                    ],
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    thinking_mode=self.thinking_mode,
                )
            )
            return {
                "status": _parse_coverage_response(response.content or ""),
                "source": "coverage_checker_llm",
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "status": "insufficient",
                "source": "coverage_checker_error",
                "error": f"{type(exc).__name__}: {exc}",
            }


def check_coverage_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """执行覆盖检查并决定继续推理或整理答案。"""

    solve_state = _solve_state(state)
    verified_lemmas = _string_list(solve_state.get("verified_lemmas"))
    config = getattr(agent, "config", None)
    checker = CoverageCheckerAgent(
        getattr(agent, "client", None),
        max_tokens=int(getattr(config, "coverage_checker_max_tokens", 256)),
        temperature=float(getattr(config, "coverage_checker_temperature", 0.0)),
        thinking_mode=bool(getattr(config, "coverage_checker_thinking_mode", False)),
    )
    result = (
        checker.check(str(state.get("problem") or ""), verified_lemmas)
        if module_enabled(solve_state, "coverage_checker")
        else {
            "status": "sufficient" if verified_lemmas else "insufficient",
            "source": "coverage_checker_disabled",
        }
    )

    sufficient = result.get("status") == "sufficient"
    used_rounds = safe_int(solve_state.get("used_reasoning_rounds"), 0)
    max_rounds = max(1, safe_int(solve_state.get("max_reasoning_rounds"), 10))
    next_decision = (
        "format_answer"
        if sufficient or used_rounds >= max_rounds or soft_deadline_reached(solve_state)
        else "reason"
    )
    updated = merge_solve_state(
        solve_state,
        current_phase=("coverage_sufficient" if sufficient else "coverage_insufficient"),
        coverage_status=result.get("status", "insufficient"),
        coverage_source=str(result.get("source") or ""),
        coverage_error=str(result.get("error") or ""),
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
                    "next": "答案整理" if next_decision == "format_answer" else "继续推理",
                    "source": result.get("source", ""),
                },
            }
        ],
    }


def after_coverage_check(agent: Any, state: Dict[str, Any]) -> str:
    """根据覆盖检查结果返回下一个图节点。"""

    del agent
    decision = str(_solve_state(state).get("next_decision") or "").lower()
    return "reason" if decision == "reason" else "format_answer"


def format_answer_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """使用已验证引理整理最终自然语言答案。"""

    solve_state = _solve_state(state)
    verified_lemmas = _string_list(solve_state.get("verified_lemmas"))
    last_reasoning = _latest_reasoning_output(solve_state)
    fallback = "\n".join(verified_lemmas) if verified_lemmas else last_reasoning
    answer = ""
    raw_response = ""
    error = ""

    if module_enabled(solve_state, "answer_formatter"):
        try:
            response = normalize_model_response(
                agent.client.chat(
                    messages=[
                        {"role": "system", "content": FINAL_ANSWER_FORMATTER_PROMPT},
                        {
                            "role": "user",
                            "content": json.dumps(
                                {
                                    "原题": str(state.get("problem") or ""),
                                    "已验证引理库": verified_lemmas,
                                    "最后一轮中间推理": (
                                        last_reasoning if not verified_lemmas else ""
                                    ),
                                },
                                ensure_ascii=False,
                                indent=2,
                            ),
                        },
                    ],
                    temperature=0.0,
                    max_tokens=int(
                        getattr(agent.config, "answer_formatter_max_tokens", 4096)
                    ),
                    thinking_mode=bool(
                        getattr(agent.config, "answer_formatter_thinking_mode", False)
                    ),
                )
            )
            raw_response = str(response.content or "").strip()
            answer = _extract_tagged_answer(raw_response)
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"

    answer = _usable_answer(answer) or _usable_answer(fallback)
    updated = merge_solve_state(
        solve_state,
        current_phase="answer_formatted",
        formatted_answer=answer,
        answer_formatter_error=error,
    )
    return {
        "solve_state": updated,
        "trace": [
            {
                "stage": "format_answer",
                "event_type": "answer_formatted",
                "content": {
                    "answer": answer,
                    "llm_response": raw_response,
                    "formatter_used": bool(raw_response),
                    "error": error,
                },
            }
        ],
    }


def finalize_answer_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """确认最终答案并写入图状态。"""

    del agent
    solve_state = _solve_state(state)
    answer = _usable_answer(solve_state.get("formatted_answer"))
    if not answer:
        lemmas = _string_list(solve_state.get("verified_lemmas"))
        answer = _usable_answer("\n".join(lemmas)) or _usable_answer(
            _latest_reasoning_output(solve_state)
        )

    updated = merge_solve_state(
        solve_state,
        current_phase="finalized",
        final_submission_ready=bool(answer),
    )
    return {
        "solve_state": updated,
        "final_response": answer,
        "structured_result": {
            "final_answer": answer,
            "source": "answer_formatter" if solve_state.get("formatted_answer") else "fallback",
        },
        "trace": [
            {
                "stage": "finalize",
                "event_type": "answer_finalized" if answer else "answer_unavailable",
                "content": {"final_answer": answer},
            }
        ],
    }


def _parse_coverage_response(raw: str) -> str:
    """解析覆盖检查器返回的充分性标记。"""

    match = re.search(
        r"\[COVERAGE\]\s*(SUFFICIENT|INSUFFICIENT)\s*\[/COVERAGE\]",
        str(raw or ""),
        re.IGNORECASE,
    )
    return match.group(1).lower() if match else "insufficient"


def _extract_tagged_answer(raw: str) -> str:
    """提取 answer 标记包裹的最终答案。"""

    text = str(raw or "").strip()
    match = re.search(r"\[answer\](.*?)\[answer\]", text, re.IGNORECASE | re.DOTALL)
    if not match:
        match = re.search(
            r"\[answer\](.*?)\[/answer\]",
            text,
            re.IGNORECASE | re.DOTALL,
        )
    return match.group(1).strip() if match else ""


def _latest_reasoning_output(solve_state: Dict[str, Any]) -> str:
    """读取最近一轮推理产物正文。"""

    artifacts = solve_state.get("reasoning_artifacts", {})
    if not isinstance(artifacts, dict) or not artifacts:
        return ""
    latest = list(artifacts.values())[-1]
    return str(latest.get("content") or "").strip() if isinstance(latest, dict) else ""


def _usable_answer(value: Any) -> str:
    """返回非空且不是 UNKNOWN 的答案。"""

    answer = str(value or "").strip()
    return answer if answer and answer.upper() != "UNKNOWN" else ""


def _string_list(value: Any) -> list[str]:
    """将列表内容规范化为非空字符串。"""

    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    """从图状态中安全读取内部求解状态。"""

    value = state_value(state, "solve_state", {}) or {}
    return value if isinstance(value, dict) else {}


__all__ = [
    "COVERAGE_CHECKER_PROMPT",
    "FINAL_ANSWER_FORMATTER_PROMPT",
    "CoverageCheckerAgent",
    "after_coverage_check",
    "check_coverage_node",
    "finalize_answer_node",
    "format_answer_node",
]
