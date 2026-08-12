"""快速题意抽取：调用 LLM 输出 JSON，并归一为 ParsedProblem。"""

from __future__ import annotations

import json
import re
from typing import Any, Dict

from math_agent.agent_algorithms.schemas import ParsedProblem
from math_agent.agent_algorithms.schemas.model_response_adapter import ModelResponse

from ..state import NodeResult, facts_from_parsed, merge_solve_state


EXTRACT_PROMPT = r"""
你是快速数学题意抽取器。只读取当前原题并分类、抽取，不解题，不推导，不计算，
不推荐方法，不补充题面未明示的条件。直接输出一个合法 JSON 对象，不要 Markdown、
说明文字或思考过程。

JSON 结构：
{
  "subject": "一个一级学科类别",
  "subfield_candidates": ["最相关具体子领域", "其他必要候选"],
  "variables": ["题面中的变量、参数、函数或数学对象"],
  "conditions": ["题面明确给出的前提"],
  "hard_constraints": ["候选解绝对不能违反的明示条件"],
  "problem": "包含对象、条件和全部任务的完整待求解问题",
  "target": ["题目要求完成的任务，按原题顺序"],
  "answer_type": "最终答案形式"
}

字段规则：
subject 必须且只能从以下 18 类选择一个：离散数学、数值分析、测度积分、
微分几何、概率论、抽象代数、随机过程、复分析、常微分方程、统计推断、泛函分析、
线性回归、偏微分方程、非基础及进阶课程、高等代数、运筹学、数学分析、拓扑学。

subfield_candidates 输出 1 至 5 个具体数学主题，最相关者在前。不能写一级类别、
解题动作、工具名称或答案形式。

variables 最多 8 项，只保留题面对象及其声明范围，不得把 LaTeX 命令或运算符当变量。
conditions 最多 8 项，只记录明示前提。hard_constraints 只能记录其中候选解绝对不能
违反的条件。没有内容时输出空数组。

problem 是一份完整、独立、可直接交给求解器的问题陈述，包含必要对象、全部明示条件
和全部任务，但不能添加解法、推导或答案。

target 覆盖全部小问，保留“证明、求、判定、构造”等任务动词，不能混入方法。
answer_type 只能是：表达式、数值、方程、区间、集合、矩阵、级数、界、分类或点、
证明、构造、反例、文本、多类型。多问且答案形式不同才选择“多类型”。

原题公式、变量名、量词、区间、初值和边界条件尽量原样保留。所有键都必须出现。
"""


COMPETITION_CATEGORIES = (
    "离散数学",
    "数值分析",
    "测度积分",
    "微分几何",
    "概率论",
    "抽象代数",
    "随机过程",
    "复分析",
    "常微分方程",
    "统计推断",
    "泛函分析",
    "线性回归",
    "偏微分方程",
    "非基础及进阶课程",
    "高等代数",
    "运筹学",
    "数学分析",
    "拓扑学",
)
ANSWER_TYPES = {
    "表达式",
    "数值",
    "方程",
    "区间",
    "集合",
    "矩阵",
    "级数",
    "界",
    "分类或点",
    "证明",
    "构造",
    "反例",
    "文本",
    "多类型",
}
EXTRACTION_FIELDS = (
    "subject",
    "subfield_candidates",
    "variables",
    "conditions",
    "hard_constraints",
    "problem",
    "target",
    "answer_type",
)
LIST_FIELDS = {
    "subfield_candidates": (1, 5),
    "variables": (0, 8),
    "conditions": (0, 8),
    "hard_constraints": (0, 8),
    "target": (1, 16),
}


def normalize_competition_category(value: str) -> str:
    """题意抽取阶段只做空值清理，不做严格枚举拦截。"""

    return str(value or "").strip()


def extract_problem_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """执行一次快速抽取，并写入规范化题意字段。"""

    parsed, diagnostics = _extract_problem(agent, str(state.get("problem") or ""))
    payload = {field_name: getattr(parsed, field_name) for field_name in EXTRACTION_FIELDS}
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="extract",
        parsed=payload,
        verified_facts=facts_from_parsed(parsed),
        hard_constraints=list(parsed.hard_constraints),
    )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "extract",
                "event_type": "problem_understood",
                "content": {**payload, **diagnostics},
            }
        ],
    }


def _extract_problem(agent: Any, original_problem: str) -> tuple[ParsedProblem, Dict[str, Any]]:
    if not original_problem.strip():
        raise ValueError("原始题目为空，无法抽取题意。")
    try:
        response = agent.intern_extract_llm(
            f"原始题目：\n{original_problem}",
            temperature=0.0,
            max_tokens=int(agent.config.extractor_max_tokens),
            thinking_mode=False,
        )
    except Exception as exc:
        raise RuntimeError(f"题意抽取模型请求失败：{type(exc).__name__}: {exc}") from exc

    parsed = _normalize_payload(_parse_json_response(response))
    return parsed, {"parse_ok": True, "model": _model_response_trace(response)}


def _parse_json_response(response: ModelResponse) -> Dict[str, Any]:
    """解析模型返回的 JSON 对象；只允许对象，不接受列表或普通文本。"""

    raw = str(response.content or "").strip()
    if not raw:
        raise ValueError("题意抽取模型返回为空。")
    raw = _strip_code_fence(raw)
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"题意抽取返回不是合法 JSON：{exc.msg}") from exc
    if not isinstance(payload, dict):
        raise ValueError("题意抽取 JSON 顶层必须是对象。")
    return payload


def _strip_code_fence(raw: str) -> str:
    match = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", raw, flags=re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else raw


def _normalize_payload(payload: Dict[str, Any]) -> ParsedProblem:
    missing = [field for field in EXTRACTION_FIELDS if field not in payload]
    if missing:
        raise ValueError(f"题意抽取缺少字段：{', '.join(missing)}")

    subject = normalize_competition_category(str(payload["subject"]))
    if not subject:
        raise ValueError("subject 不能为空。")

    subfields = _normalized_list(payload["subfield_candidates"], "subfield_candidates")
    variables = _normalized_list(payload["variables"], "variables")
    conditions = _normalized_list(payload["conditions"], "conditions")
    hard_constraints = _normalized_list(payload["hard_constraints"], "hard_constraints")
    targets = _normalized_list(payload["target"], "target")

    problem = str(payload["problem"] or "").strip()
    if not problem:
        raise ValueError("problem 不能为空。")

    answer_type = str(payload["answer_type"] or "").strip()
    if not answer_type:
        raise ValueError("answer_type 不能为空。")

    return ParsedProblem(
        subject=subject,
        subfield_candidates=subfields,
        variables=variables,
        conditions=conditions,
        hard_constraints=hard_constraints,
        problem=problem,
        target="\n".join(targets),
        answer_type=answer_type,
    )


def _normalized_list(value: Any, field_name: str) -> list[str]:
    minimum, maximum = LIST_FIELDS[field_name]
    if value is None:
        items: list[str] = []
    elif isinstance(value, list):
        items = [str(item).strip() for item in value]
    elif isinstance(value, str):
        items = [line.strip() for line in value.splitlines()]
    else:
        raise ValueError(f"{field_name} 必须是数组或字符串。")

    cleaned: list[str] = []
    for item in items:
        item = re.sub(r"^\s*(?:[-*•+]|[0-9]+[.)、])\s*", "", item).strip()
        if not item or item.lower() in {"无", "none", "null", "n/a"}:
            continue
        if item not in cleaned:
            cleaned.append(item)

    if len(cleaned) < minimum:
        raise ValueError(f"{field_name} 至少需要 {minimum} 项。")
    return cleaned[:maximum]


def _model_response_trace(response: ModelResponse) -> Dict[str, Any]:
    content = str(response.content or "")
    return {
        "finish_reason": response.finish_reason or "",
        "content_length": len(content),
        "tool_call_count": len(response.tool_calls),
        "argument_error_count": sum(1 for call in response.tool_calls if call.argument_parse_error is not None),
        "usage": response.usage.to_dict(),
    }


__all__ = [
    "ANSWER_TYPES",
    "COMPETITION_CATEGORIES",
    "EXTRACT_PROMPT",
    "extract_problem_node",
    "normalize_competition_category",
]
