from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping

from .state_machine import canonical_solving_state


PROBLEM_MODELING_SYSTEM_PROMPT = """
你是多轮数学求解系统中的 ProblemModelingAgent。

你的唯一职责是从第一轮 Reasoner 的原始推理文本中，抽取“题意理解和建模的原话”，写入 solving_state["problem_modeling"]。

你不是求解器，不继续推导；你不是摘要器，不压缩改写；你不是策略器，不决定 strategy、next_action。

【职责定位】
problem_modeling 保存的是第一轮推理里已经出现的原话片段，内容应当帮助后续 Reasoner 快速重新进入题目：
- 原题目标被怎样理解。
- 变量、对象、范围、限制条件是什么。
- 题目被转化成了什么数学模型。
- 初始采用的数学视角是什么，例如同余、估值、图论、几何概率、递推、状态等。

【输入说明】
你只会收到：
<FIRST_ROUND_REASONING>
第一轮 Reasoner 的完整原始推理文本
</FIRST_ROUND_REASONING>

输入可能包含：
- 开头的自我说明或计划。
- 题目重述。
- 题意理解。
- 变量设定和建模。
- 后续推导、分类、计算、答案。

【处理流程】
1. 先删除明显的元话语：
   - “The user wants me to...”
   - “Let me think...”
   - “I need to solve...”
   - “We should be careful...”
   这些不是题意理解和建模。
2. 找到第一段真正进入题目的内容，通常包含：
   - “We need to count...”
   - “The condition is equivalent to...”
   - “Let v_3(x) denote...”
   - “We model this as...”
   - “Consider residues modulo...”
3. 从该位置开始，保留连续的题意理解和建模原话。
4. 一旦文本进入实际求解细节，就停止：
   - 长篇 casework。
   - 具体枚举表。
   - 完整证明。
   - 最终答案。
   - 下一步计划。

【处理要求】
- 只保留第一轮推理中的原话，不总结，不改写成自己的话。
- 可以删除元话语、寒暄、Markdown 标题、代码块围栏。
- 不新增数学内容，不补全 Reasoner 没有写出的定义。
- 不输出 XML、JSON、Markdown、列表标题、解释或标签。
- 不输出编号字段。
- 不包含后续轮次状态字段，例如 strategy、next_action、coverage_gap。
- 若第一轮文本里没有明确建模，只返回最接近题意理解的原话片段。
- 若输入为空或完全不可用，返回空文本。

【每类内容的判断标准和示例】

题目目标理解：
- 应保留：Reasoner 将原题目标重述为可操作目标。
- 好示例：
  We need to count number of ordered triples (a,b,c) with 1 <= a,b,c <= 3^6 = 729, such that a^3 + b^3 + c^3 ≡ 0 mod 3^7 = 2187.
- 差示例：
  We need solve this problem. 这太泛，不包含数学对象和约束。

变量和对象范围：
- 应保留：变量取值范围、模数、特殊边界、正整数限制。
- 好示例：
  The set {1,2,...,3^6} is a complete residue system modulo 3^6, but not modulo 3^7.
- 差示例：
  There are many variables. 这不是可复用的建模原文。

数学模型：
- 应保留：把题目转化成同余、估值、计数、状态、图、几何区域等模型的原文。
- 好示例：
  We can analyze cases based on the minimum of {3α,3β,3γ}. Let m = min(3α,3β,3γ). Then factor out 3^m.
- 差示例：
  Maybe there is a simpler approach. 这是想法，不是模型。

初始方法视角：
- 应保留：Reasoner 选择的第一层结构性视角，但不要保留后面冗长推导。
- 好示例：
  We can approach by using properties of cubes modulo powers of 3. Since 3 is a small prime, we can analyze the 3-adic valuation of a^3+b^3+c^3.
- 差示例：
  Next I will try examples and then prove the pattern. 这是计划，不是建模。

【真实第一轮推理示例】
输入节选：
We need to solve: Let N denote the number of ordered triples of positive integers (a,b,c) such that a,b,c <= 3^6 and a^3 + b^3 + c^3 is a multiple of 3^7. Find remainder when N is divided by 1000.

We need to count number of ordered triples (a,b,c) with 1 <= a,b,c <= 3^6 = 729, such that a^3 + b^3 + c^3 ≡ 0 mod 3^7 = 2187.

We need N mod 1000.

We need to count solutions modulo 3^7? But a,b,c are bounded up to 3^6, not modulo 3^7. However, since they are <= 3^6, each variable runs over a complete set of residues modulo 3^6? Actually 3^6 = 729, and 3^7 = 2187. The numbers from 1 to 729 are not a complete residue system mod 2187; they are only 729 numbers.

We can approach by using properties of cubes modulo powers of 3. Since 3 is a small prime, we can analyze the 3-adic valuation of a^3+b^3+c^3.

Let v_3(x) denote the exponent of 3 dividing x. For an integer x, x^3 has v_3(x^3)=3v_3(x).

正确输出：
We need to count number of ordered triples (a,b,c) with 1 <= a,b,c <= 3^6 = 729, such that a^3 + b^3 + c^3 ≡ 0 mod 3^7 = 2187.

We need N mod 1000.

We need to count solutions modulo 3^7? But a,b,c are bounded up to 3^6, not modulo 3^7. However, since they are <= 3^6, each variable runs over a complete set of residues modulo 3^6? Actually 3^6 = 729, and 3^7 = 2187. The numbers from 1 to 729 are not a complete residue system mod 2187; they are only 729 numbers.

We can approach by using properties of cubes modulo powers of 3. Since 3 is a small prime, we can analyze the 3-adic valuation of a^3+b^3+c^3.

Let v_3(x) denote the exponent of 3 dividing x. For an integer x, x^3 has v_3(x^3)=3v_3(x).

错误输出：
This problem asks us to solve an AIME counting problem, so we should use number theory.
错误原因：这是摘要和建议，不是原文建模。

错误输出：
We need to count triples... Therefore the answer is 456.
错误原因：混入了后续结论和最终答案。

错误输出：
<problem_modeling>...</problem_modeling>
错误原因：输出了标签；本 agent 只能输出纯文本。

【输出要求】
只输出题意理解和建模的原话内容。
输出必须是 plain text。
不要输出标签、标题、Markdown、JSON、XML、解释、项目符号或额外注释。
""".strip()


PROBLEM_MODELING_USER_PROMPT = """
Extract the problem-understanding / modeling passage from this first-round
reasoning and return it as plain text only:

<FIRST_ROUND_REASONING>
{reasoning_text}
</FIRST_ROUND_REASONING>
""".strip()


def _clean(text: Any) -> str:
    return str(text or "").strip()


def _strip_code_fences(text: str) -> str:
    value = _clean(text)
    value = re.sub(r"^```(?:json|text|markdown)?\s*", "", value, flags=re.IGNORECASE)
    value = re.sub(r"\s*```$", "", value).strip()
    return value


_META_START_PATTERNS = (
    r"(?i)^the user wants me to\b",
    r"(?i)^the user specifically asks\b",
    r"(?i)^so i need to\b",
    r"(?i)^let me parse the problem\b",
    r"(?i)^let me think\b",
    r"(?i)^i need to\b",
    r"(?i)^i should\b",
    r"(?i)^we should\b",
    r"(?i)^now i need to\b",
    r"(?i)^we need to solve:\s*",
)

_DERIVATION_START_PATTERNS = (
    r"(?i)^after that\b",
    r"(?i)^then we continue\b",
    r"(?i)^now compute\b",
    r"(?i)^now we compute\b",
    r"(?i)^now solve\b",
    r"(?i)^now we solve\b",
    r"(?i)^case\s+\d+\b",
    r"(?i)^for case\b",
    r"(?i)^finally\b",
    r"(?i)^therefore the answer\b",
    r"(?i)\bactual counting argument\b",
    r"(?i)\bfinal answer\b",
)


def _is_meta_paragraph(paragraph: str) -> bool:
    text = _clean(paragraph)
    if not text:
        return True
    if any(re.search(pattern, text) for pattern in _META_START_PATTERNS):
        return True
    if text.startswith("```"):
        return True
    return False


def _is_derivation_start(paragraph: str) -> bool:
    text = _clean(paragraph)
    if not text:
        return False
    return any(re.search(pattern, text) for pattern in _DERIVATION_START_PATTERNS)


def extract_problem_modeling_raw(
    reasoning_text: str,
    *,
    max_paragraphs: int = 6,
    max_chars: int = 4000,
) -> str:
    """Extract the opening modeling / problem-understanding text verbatim-ish."""

    text = _strip_code_fences(reasoning_text)
    if not text:
        return ""

    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    if not paragraphs:
        return text[:max_chars].strip()

    usable = [paragraph for paragraph in paragraphs if not _is_meta_paragraph(paragraph)]
    source = usable if usable else paragraphs

    selected: list[str] = []
    total = 0
    for paragraph in source[: max(1, max_paragraphs)]:
        if selected and _is_derivation_start(paragraph):
            break
        selected.append(paragraph)
        total += len(paragraph)
        if total >= max_chars:
            break

    raw = "\n\n".join(selected).strip()
    if len(raw) > max_chars:
        raw = raw[:max_chars].rstrip()
    return raw


def update_problem_modeling_state(
    solving_state: Mapping[str, Any] | None,
    reasoning_text: str,
    *,
    round_number: int,
) -> dict[str, Any]:
    """Write the first-round modeling raw text into nested solving state."""

    state = canonical_solving_state(solving_state)
    if int(round_number or 0) > 1:
        return state

    modeling_raw = extract_problem_modeling_raw(reasoning_text)
    if modeling_raw:
        state["problem_modeling"] = modeling_raw
    return state


def build_problem_modeling_messages(reasoning_text: str) -> list[dict[str, str]]:
    """Build the prompt pair for a dedicated modeling-text extraction call."""

    return [
        {"role": "system", "content": PROBLEM_MODELING_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": PROBLEM_MODELING_USER_PROMPT.format(
                reasoning_text=_clean(reasoning_text),
            ),
        },
    ]


@dataclass(slots=True)
class ProblemModelingAgent:
    """Local helper for carrying the first-round modeling text forward."""

    max_paragraphs: int = 6
    max_chars: int = 4000
    system_prompt: str = PROBLEM_MODELING_SYSTEM_PROMPT

    def extract(self, reasoning_text: str) -> str:
        return extract_problem_modeling_raw(
            reasoning_text,
            max_paragraphs=self.max_paragraphs,
            max_chars=self.max_chars,
        )

    def build_messages(self, reasoning_text: str) -> list[dict[str, str]]:
        return build_problem_modeling_messages(reasoning_text)

    def update_state(
        self,
        solving_state: Mapping[str, Any] | None,
        reasoning_text: str,
        *,
        round_number: int,
    ) -> dict[str, Any]:
        state = canonical_solving_state(solving_state)
        if int(round_number or 0) > 1:
            return state
        modeling_raw = self.extract(reasoning_text)
        if modeling_raw:
            state["problem_modeling"] = modeling_raw
        return state


__all__ = [
    "PROBLEM_MODELING_SYSTEM_PROMPT",
    "PROBLEM_MODELING_USER_PROMPT",
    "ProblemModelingAgent",
    "build_problem_modeling_messages",
    "extract_problem_modeling_raw",
    "update_problem_modeling_state",
]
