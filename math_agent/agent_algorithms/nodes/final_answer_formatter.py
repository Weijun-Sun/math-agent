# Intern 最终答案整理模块：调用一次低温 LLM，并严格提取标记内的答案。
from __future__ import annotations

import copy
import json
import re
from typing import Any, Dict

from math_agent.agent_algorithms.nodes import answer_compiler


ANSWER_BEGIN = "[[ANSWER_BEGIN]]"
ANSWER_END = "[[ANSWER_END]]"
PART_MARKER = "[[PART_{part_id}]]"

FINAL_ANSWER_FORMATTER_PROMPT = r"""
你是 Intern 最终答案整理器，不是解题器。只从给定材料抽取最终答案并做最少格式整理，
不得重新求解、验证、纠错、补证明、推断缺失内容或创造新的数学对象。

按优先级取材：conclusions.content > compiled_answer > raw_solver_output 中明确写出的最终答案。
高优先级来源完全缺失时才使用下一项；冲突无法按此优先级消解时输出 UNKNOWN。

只输出原题要求的最终答案。保留必要公式、条件、范围、单位和分类讨论；不得修改数字、符号、
正负号、上下标、边界或已声明条件，不得化简、展开、因式分解或等价变形，不得添加解释、
标题或“答案”“因此”等前缀。

零创造：输出中的每个数学对象必须已出现在给定材料中，不得新增数字、公式、条件、推导或断言。

系统已提供：
[[ANSWER_BEGIN]]

不要重复 [[ANSWER_BEGIN]]，直接写答案。最后一行必须是 [[ANSWER_END]]，随后立即停止。
标记块外不得输出任何内容。材料中没有可识别最终答案时，在两个标记之间写 UNKNOWN。
"""

_PLACEHOLDER_ANSWERS = {
    "最终答案",
    "答案",
    "请填写最终答案",
    "该小问最终答案",
    "final answer",
    "answer",
}

_ANSWER_BLOCK_PATTERN = re.compile(
    r"(?:\[\[ANSWER_BEGIN\]\]|\[\[ANSWER\]\])(.*?)(?:\[\[ANSWER_END\]\])",
    flags=re.IGNORECASE | re.DOTALL,
)
_PART_PATTERN = re.compile(r"\[\[PART_(\d+)\]\]", flags=re.IGNORECASE)


def _value(source: Any, key: str, default: Any = None) -> Any:
    if isinstance(source, dict):
        return source.get(key, default)
    return getattr(source, key, default)


def expected_part_count(route: Any, parsed: Any) -> int:
    parsed_parts = _value(parsed, "parts", []) or []
    candidates = [
        _value(route, "part_count", 0),
        _value(parsed, "part_count", 0),
        len(parsed_parts),
        1,
    ]
    counts = []
    for value in candidates:
        try:
            counts.append(int(value))
        except (TypeError, ValueError):
            continue
    return max(counts or [1])


def build_prompt(
    *,
    problem: str,
    candidate: Dict[str, Any],
    expected_count: int,
) -> str:
    policy = candidate.get("policy_artifact", {})
    conclusions = policy.get("conclusions", []) if isinstance(policy, dict) else []
    raw_response = str(candidate.get("raw_response") or "")[-6000:]
    current_answer = str(candidate.get("answer") or "")
    if expected_count == 1:
        part_template = ""
        part_instruction = "单问题直接在标记之间填写最终答案本身，不要添加 PART 标记或占位词。"
    else:
        part_template = "\n".join(
            f"{PART_MARKER.format(part_id=part_id)}\n"
            for part_id in range(1, expected_count + 1)
        )
        part_instruction = "多问题必须按照 PART_n 标记逐个填写，不能遗漏、合并或交换小问。"
    return (
        "计划中的最后一步必须已经包含数学答案。只能重组和整理给定产物，"
        "不得重新推理、求解或补做缺失的数学内容。\n"
        "你是最终答案整理器，不负责重新解题、纠错或引入新的数学事实。\n"
        "请把已经完成的求解结果整理成可直接提交的完整解答，而不是只抽取最后一个公式。\n"
        "必须保留回答原题所需的关键推导、证明主链、构造及其条件验证、边界情况和最终结论；"
        "可以删除重复尝试、失败草稿、工具协议文字和无关诊断。\n"
        "不要输出置信度、审查意见或候选状态，也不要补写来源中不存在的论证。\n\n"
        f"原题：\n{problem}\n\n"
        f"当前编排答案：\n{current_answer}\n\n"
        f"结构化结论：\n{json.dumps(conclusions, ensure_ascii=False, default=str)}\n\n"
        f"原始求解输出：\n{raw_response}\n\n"
        "必须严格使用下面的标记格式，只输出这一段：\n"
        f"{ANSWER_BEGIN}\n{part_template}\n{ANSWER_END}\n"
        f"{part_instruction}"
    )


def extract_marked_parts(text: str, expected_count: int) -> tuple[Dict[int, str], str]:
    matches = list(_ANSWER_BLOCK_PATTERN.finditer(str(text or "")))
    if not matches:
        return {}, "answer_markers_missing"
    block = matches[-1].group(1).strip()
    if expected_count == 1 and _is_placeholder_answer(block):
        return {}, "placeholder_answer"
    part_matches = list(_PART_PATTERN.finditer(block))
    if not part_matches:
        if expected_count == 1 and block:
            if _is_placeholder_answer(block):
                return {}, "placeholder_answer"
            return {1: block}, ""
        return {}, "part_markers_missing"

    parts: Dict[int, str] = {}
    for index, match in enumerate(part_matches):
        part_id = int(match.group(1))
        start = match.end()
        end = part_matches[index + 1].start() if index + 1 < len(part_matches) else len(block)
        answer = block[start:end].strip()
        if _is_placeholder_answer(answer):
            return {}, "placeholder_answer"
        if 1 <= part_id <= expected_count and answer:
            parts[part_id] = answer

    missing = [part_id for part_id in range(1, expected_count + 1) if not parts.get(part_id)]
    if missing:
        return parts, f"missing_parts:{','.join(str(item) for item in missing)}"
    return parts, ""


def _is_placeholder_answer(text: str) -> bool:
    normalized = " ".join(str(text or "").strip().split()).casefold()
    if not normalized:
        return False
    if normalized in _PLACEHOLDER_ANSWERS:
        return True
    return bool(
        re.fullmatch(r"(?:请\s*)?(?:在此|这里|下方)\s*(?:填写|输入)\s*(?:最终)?答案", normalized)
        or re.fullmatch(r"(?:final\s*)?answer\s*(?:here)?", normalized)
    )


def _source_conclusions_by_part(
    policy_artifact: Dict[str, Any],
    *,
    expected_count: int,
) -> Dict[int, Dict[str, Any]]:
    conclusions = policy_artifact.get("conclusions", [])
    result: Dict[int, Dict[str, Any]] = {}
    if not isinstance(conclusions, list):
        return result
    for index, conclusion in enumerate(conclusions, start=1):
        if not isinstance(conclusion, dict):
            continue
        try:
            part_id = int(conclusion.get("part_id", index))
        except (TypeError, ValueError):
            part_id = index
        if expected_count == 1:
            part_id = 1
        result[part_id] = conclusion
    return result


def apply_parts(
    candidate: Dict[str, Any],
    parts: Dict[int, str],
    *,
    route: Any,
    parsed: Any,
) -> Dict[str, Any]:
    formatted = copy.deepcopy(candidate)
    policy = formatted.get("policy_artifact", {})
    if not isinstance(policy, dict):
        policy = {}
    policy = dict(policy)
    source_conclusions = _source_conclusions_by_part(policy, expected_count=len(parts))
    new_conclusions = []
    for part_id in sorted(parts):
        source_conclusion = dict(source_conclusions.get(part_id, {}))
        source_conclusion.update(
            {
                "part_id": part_id,
                "content": parts[part_id],
            }
        )
        source_conclusion.setdefault("role", "logical")
        source_conclusion.setdefault("conclusion_type", "logical")
        source_conclusion.setdefault("tool_ids", [])
        source_conclusion.setdefault("depends_on", [])
        new_conclusions.append(source_conclusion)

    policy["action"] = "submit_answer"
    policy["conclusions"] = new_conclusions
    policy["answer_formatter_used"] = True
    compiler_artifact, _ = answer_compiler.compile_answer(policy, route, parsed)
    answer = str(compiler_artifact.get("answer") or "").strip()
    formatted.update(
        {
            "policy_artifact": policy,
            "compiled_artifact": compiler_artifact,
            "content": answer,
            "answer": answer,
            "answer_valid": bool(compiler_artifact.get("answer_valid", False)),
            "precheck_valid": bool(compiler_artifact.get("answer_valid", False)),
            "failure_type": "" if compiler_artifact.get("answer_valid", False) else "answer_formatting_failed",
            "answer_formatter_used": True,
        }
    )
    return formatted


__all__ = [
    "ANSWER_BEGIN",
    "ANSWER_END",
    "PART_MARKER",
    "apply_parts",
    "build_prompt",
    "expected_part_count",
    "extract_marked_parts",
]
