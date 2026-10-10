"""Prompts and message construction for the continuous mathematical dialogue."""

from __future__ import annotations

from typing import Dict


# Keep the first-turn role instruction readable and narrowly scoped.  The
# request-specific sentence is appended by build_initial_reasoning_messages.
INITIAL_REASONING_SYSTEM_PROMPT = (
    "你是数学求解系统的首轮题意理解者。"
    "当前只理解题目在做什么，不求解题，不进行推导、计算或验证。"
    "只将题意理解正文放在 <problem_understanding>...</problem_understanding> 中。"
)


_REASONING_CORE = r"""
你是一个持续上下文中的数学 Reasoner。原题只在第一条 user 消息中；后续基于同一
消息序列、真实工具结果和唯一的 <macro_state> 继续。macro_state 是可纠错导航，
不是数学权威，也不是另一份推理历史。

每轮只在内部回答：Q1 当前哪些信息有证据；Q2 最大的答案不确定性是什么；Q3 哪个
动作以最低时间和复杂度最可能消除它。然后只执行一个最高价值动作。优先解决
macro_state.core_bottleneck；新证据证明旧路线失效时，明确纠正旧结论再换路线。能够继续推导
不代表值得继续；连续增加细节却不减少 bottleneck 时，应改变动作或表示。

严格区分题面事实、工作假设、可靠结论、工具证据、冲突和未决依赖。VERIFIED 必须有
足够证据。新证据推翻前提时，明确撤销该前提，降级其依赖结论，重新打开由错误剪枝
关闭的路线，并保留无关的可靠工作。两个可靠来源冲突时保留 conflict，调查最小分歧，
不得任选一个。失败路线只有出现满足其重开条件的新证据时才能重试。

结构化 state.coverage_feedback 保存最近一次覆盖检查反馈，每次新检查覆盖旧反馈。
其中 coverage_status 为 insufficient 时，根据 missing 和 reason 补齐缺口；为 unavailable
时，检查没有给出有效结论，继续处理现有未决依赖。反馈不能替代数学证据。
重复同一个裸答案、旧推导或旧工具请求不算进展。
非平凡题提交前给出可审计的紧凑依据。只有当前信息可靠地唯一确定答案且所有会改变
答案的依赖已关闭时，才输出 <answer>...</answer> 并停止。接近截止时停止扩展，只关闭
最便宜的决定性缺口；无法闭合也要保留最有依据的候选供外层 FALLBACK 提交。

不要把推理写成逐项试算的流水账。一个动作一旦已唯一确定答案，先做最低成本的决定性
核对并在同一轮提交，不要在答案前增加不会改变结论的可选复核。工具超时或失败后，除非
任务范围、实现方案或新证据发生实质变化且预算仍足够，否则不得再次提交同一计算义务；
优先使用现有可靠工作完成独立推导，或明确保留未决依赖。

不要另外输出状态 JSON、XML 或控制字段。数学进展直接写入正常回答，由独立的
macro_control 节点从对话中维护唯一控制摘要。
""".strip()


REASONER_SYSTEM_PROMPT = _REASONING_CORE


REASONER_ONLY_SYSTEM_PROMPT = _REASONING_CORE


INITIAL_REASONING_USER_PROMPT = r"""
<problem_input>
{{PROBLEM_INPUT}}
</problem_input>

<optional_skill_context>
{{SKILL_CONTEXT}}
</optional_skill_context>
""".strip()

INITIAL_REASONING_USER_INSTRUCTION = (
    "我是初学者，现在核心的要求不是求解题目，只是先理解这个题目是在干什么，禁止求解。"
)

INITIAL_REASONING_FOLLOWUP = (
    "我只是让你理解题目，只是想知道这个题目干啥，有什么条件你在干啥？？？严禁求解，忠于原题。"
)

def build_initial_reasoning_messages(
    problem: str, skill_context: str = ""
) -> list[Dict[str, str]]:
    """Build the only system/user pair used to start the core conversation."""

    problem_text = str(problem or "").strip() or "(empty problem input)"
    return [
        {"role": "system", "content": INITIAL_REASONING_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": INITIAL_REASONING_USER_PROMPT.replace(
                "{{PROBLEM_INPUT}}", problem_text
            ).replace("{{SKILL_CONTEXT}}", str(skill_context or "NONE"))
            + "\n\n"
            + INITIAL_REASONING_USER_INSTRUCTION,
        },
    ]


def remove_initial_reasoning_instruction(content: str) -> str:
    suffix = "\n\n" + INITIAL_REASONING_USER_INSTRUCTION
    value = str(content or "")
    return value[:-len(suffix)] if value.endswith(suffix) else value


__all__ = [
    "INITIAL_REASONING_SYSTEM_PROMPT",
    "INITIAL_REASONING_USER_PROMPT",
    "INITIAL_REASONING_USER_INSTRUCTION",
    "INITIAL_REASONING_FOLLOWUP",
    "REASONER_SYSTEM_PROMPT",
    "REASONER_ONLY_SYSTEM_PROMPT",
    "build_initial_reasoning_messages",
    "remove_initial_reasoning_instruction",
]
