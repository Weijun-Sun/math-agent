"""Intern-S request policy shared by every mathematical Skill.

Intern-S is a reasoning model family, but its official native tool-calling
examples disable thinking.  The agent therefore separates short,
schema-constrained stages from deep mathematical reasoning instead of applying
one sampling profile to the entire workflow.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


INTERN_S_MODELS = (
    "intern-s1-mini",
    "intern-s1",
    "intern-s1-pro",
    "intern-s2-preview-35b",
    "intern-s2-preview-397b",
)

INTERN_S_DEEP_REASON_SYSTEM_PROMPT = """
你是数学竞赛的深度推理解题模型。请在内部完成严谨推理，但最终只输出一个紧凑 JSON 对象，不要输出分析过程或 Markdown。
输出结构固定为：
{"action":"submit_answer","tool_calls":[],"conclusions":[{"part_id":1,"role":"logical","conclusion_type":"logical","content":"可直接判分的完整答案","tool_ids":[],"depends_on":[]}],"reroute":null}
必须回答原题全部小问；证明题保留关键论证和定理条件；计算题保留精确值、参数范围和必要分类。信息不足时给条件化结论，不得输出 UNKNOWN 占位符。
""".strip()


@dataclass(frozen=True)
class InternSStageProfile:
    name: str
    enable_thinking: bool
    temperature: float
    max_output_hint: int
    purpose: str


_STAGE_PROFILES = {
    "extract": InternSStageProfile("extract", False, 0.0, 1024, "schema-constrained extraction"),
    "tool_policy": InternSStageProfile("tool_policy", False, 0.2, 2048, "tool selection or action JSON"),
    "deep_reason": InternSStageProfile("deep_reason", True, 0.7, 32768, "proof and unsupported reasoning"),
    "verify": InternSStageProfile("verify", False, 0.0, 2048, "structured independent verification"),
    "format": InternSStageProfile("format", False, 0.0, 2048, "answer-only formatting"),
}


def stage_profile(stage: str) -> InternSStageProfile:
    """Return a stable profile; unknown stages default to tool-safe behavior."""

    return _STAGE_PROFILES.get(str(stage or "").strip(), _STAGE_PROFILES["tool_policy"])


def intern_s_extra_body(*, enable_thinking: bool) -> dict[str, Any]:
    """Extra body used by InternLM's OpenAI-compatible serving examples."""

    return {
        "spaces_between_special_tokens": False,
        "enable_thinking": bool(enable_thinking),
    }


__all__ = [
    "INTERN_S_MODELS",
    "INTERN_S_DEEP_REASON_SYSTEM_PROMPT",
    "InternSStageProfile",
    "intern_s_extra_body",
    "stage_profile",
]
