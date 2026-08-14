"""题意抽取：优先直接抽取，失败时自动修复、补全并整合。"""

from __future__ import annotations

import ast
import json
import re
from typing import Any, Dict

from math_agent.agent_algorithms.state import ParsedProblem
from math_agent.agent_algorithms.agents.model_response import (
    ModelResponse,
    normalize_model_response,
)

from ..state import NodeResult, merge_solve_state, module_enabled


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
  "target": ["题目要求完成的任务，按原题顺序"],
  "answer_type": "最终答案形式"
}

字段规则：
subject 必须且只能从以下 18 类选择一个：离散数学、数值分析、测度积分、
微分几何、概率论、抽象代数、随机过程、复分析、常微分方程、统计推断、泛函分析、
线性回归、偏微分方程、非基础及进阶课程、高等代数、运筹学、数学分析、拓扑学。

subfield_candidates 输出 1 到 5 个具体数学主题，最相关者在前。不能写一级类别、
解题动作、工具名称或答案形式。

variables 最多 8 项，只保留题面对像及其声明范围，不得把 LaTeX 命令或运算符当变量。
conditions 最多 8 项，只记录明示前提。hard_constraints 只记录其中候选解绝对不能
违反的条件。没有内容时输出空数组。

target 覆盖全部小问，保留“证明、求、判定、构造”等任务动词，不能混入方法。
answer_type 只能是：表达式、数值、方程、区间、集合、矩阵、级数、界、分类或点、
证明、构造、反例、文本、多类型。多问且答案形式不同才选择“多类型”。

原题公式、变量名、量词、区间、初值和边界条件尽量原样保留。所有键都必须出现。
""".strip()


REPAIR_PROMPT = r"""
下面给你三份信息：
1. 原题
2. 上一次抽取的原始输出（可能 JSON 损坏、字段缺失、内容不完整）
3. 当前已抢救出的部分字段

你的任务不是解题，而是把题意抽取修复成一份完整、严格合法的 JSON。

要求：
1. 只能依据原题和已给内容修复，不要补题面没有的数学条件。
2. 必须输出完整 JSON，且包含以下全部键：
   subject, subfield_candidates, variables, conditions, hard_constraints, target, answer_type
3. subject 必须从预定义学科里选一个最贴切的。
4. target 必须覆盖题目的全部任务。
5. 如果某字段无法进一步丰富，也要给出最保守、可继续流转的内容，而不是留空键。
6. 只输出 JSON，不要解释。
""".strip()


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

MAX_EXTRACT_MODEL_REQUESTS = 3


def normalize_competition_category(value: str) -> str:
    return str(value or "").strip()


def extract_problem_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    problem = str(state.get("problem") or "")
    if module_enabled(state, "problem_extraction"):
        parsed, diagnostics = _extract_problem(agent, problem)
    else:
        payload = _fill_payload_from_problem({}, problem)
        parsed = _normalize_payload(payload)
        diagnostics = {
            "parse_ok": True,
            "repair_attempts": 0,
            "heuristic_used": True,
            "parse_error": "",
            "module_enabled": False,
        }
    payload = {field_name: getattr(parsed, field_name) for field_name in EXTRACTION_FIELDS}
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        parsed=payload,
    )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "stage": "extract",
                "event_type": "problem_extracted",
                "content": {**payload, **diagnostics},
            }
        ],
    }


def _extract_problem(agent: Any, original_problem: str) -> tuple[ParsedProblem, Dict[str, Any]]:
    if not original_problem.strip():
        raise ValueError("原始题目为空，无法抽取题意。")

    diagnostics: Dict[str, Any] = {
        "parse_ok": False,
        "repair_attempts": 0,
        "heuristic_used": False,
        "model_attempts": [],
    }

    first_response = _chat_with_system_prompt(agent, EXTRACT_PROMPT,
        f"原始题目：\n{original_problem}",
        temperature=0.0,
        max_tokens=int(getattr(agent.config, "extractor_max_tokens", 1024)),
        thinking_mode=False,
    )
    diagnostics["model_attempts"].append(
        {"stage": "extract", "model": _model_response_trace(first_response)}
    )
    first_raw = str(first_response.content or "")
    first_payload, first_error = _decode_payload(first_raw)
    merged_payload = _coerce_partial_payload(first_payload, original_problem)

    parsed, normalize_error = _try_normalize_payload(merged_payload)
    if parsed is not None:
        diagnostics["parse_ok"] = True
        diagnostics["parse_error"] = ""
        return parsed, diagnostics

    last_error = first_error or normalize_error
    raw_output = first_raw
    for attempt_index in range(2, MAX_EXTRACT_MODEL_REQUESTS + 1):
        repair_response = _chat_with_system_prompt(agent, EXTRACT_PROMPT,
            _build_repair_request(
                original_problem=original_problem,
                raw_output=raw_output,
                partial_payload=merged_payload,
                parse_error=last_error,
            ),
            temperature=0.0,
            max_tokens=int(getattr(agent.config, "extractor_max_tokens", 1024)),
            thinking_mode=False,
        )
        diagnostics["repair_attempts"] = int(diagnostics["repair_attempts"]) + 1
        diagnostics["model_attempts"].append(
            {
                "stage": f"repair_{attempt_index - 1}",
                "model": _model_response_trace(repair_response),
            }
        )
        raw_output = str(repair_response.content or "")
        repair_payload, repair_error = _decode_payload(raw_output)
        merged_payload = _merge_payloads(
            merged_payload,
            _coerce_partial_payload(repair_payload, original_problem),
        )

        parsed, normalize_error = _try_normalize_payload(merged_payload)
        if parsed is not None:
            diagnostics["parse_ok"] = True
            diagnostics["parse_error"] = ""
            return parsed, diagnostics
        last_error = repair_error or normalize_error or last_error

    diagnostics["heuristic_used"] = True
    fallback_payload = _fill_payload_from_problem(merged_payload, original_problem)
    parsed, normalize_error = _try_normalize_payload(fallback_payload)
    if parsed is not None:
        diagnostics["parse_ok"] = True
        diagnostics["parse_error"] = ""
        return parsed, diagnostics

    raise ValueError(last_error or normalize_error or "题意抽取失败")


def _build_repair_request(
    *,
    original_problem: str,
    raw_output: str,
    partial_payload: Dict[str, Any],
    parse_error: str,
) -> str:
    return (
        REPAIR_PROMPT
        + "\n\n原题：\n"
        + original_problem
        + "\n\n上一次原始输出：\n"
        + raw_output
        + "\n\n已抢救出的部分字段：\n"
        + json.dumps(partial_payload, ensure_ascii=False, indent=2)
        + "\n\n当前发现的问题：\n"
        + str(parse_error or "字段不完整")
    )


def _chat_with_system_prompt(
    agent: Any,
    system_prompt: str,
    user_content: str,
    *,
    temperature: float,
    max_tokens: int,
    thinking_mode: bool,
) -> ModelResponse:
    return normalize_model_response(
        agent.client.chat(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
            thinking_mode=thinking_mode,
        )
    )


def _decode_payload(raw: str) -> tuple[Dict[str, Any], str]:
    text = str(raw or "").strip()
    if not text:
        return {}, "题意抽取模型返回为空"

    candidates = _json_candidates(text)
    last_error = "题意抽取返回不是合法 JSON"
    for candidate in candidates:
        for repaired in _repair_json_strings(candidate):
            parsed, error = _loads_json_object(repaired)
            if parsed is not None:
                return parsed, ""
            last_error = error or last_error
    return {}, last_error


def _json_candidates(raw: str) -> list[str]:
    text = _strip_code_fence(raw).strip()
    candidates: list[str] = [text]
    inline = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if inline:
        body = inline.group(0).strip()
        if body not in candidates:
            candidates.append(body)
    return candidates


def _repair_json_strings(raw: str) -> list[str]:
    candidates = [raw]
    text = raw
    text = text.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    text = re.sub(r"(?m)(^|\s|,)([A-Za-z_][A-Za-z0-9_]*)\"\s*:", r'\1"\2":', text)
    text = re.sub(r"(?m)(^|\s|,)([A-Za-z_][A-Za-z0-9_]*)\s*:", r'\1"\2":', text)
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text)
    if text not in candidates:
        candidates.append(text)
    return candidates


def _loads_json_object(raw: str) -> tuple[Dict[str, Any] | None, str]:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        try:
            payload = ast.literal_eval(raw)
        except (SyntaxError, ValueError):
            return None, f"题意抽取返回不是合法 JSON：{exc.msg}"
    except Exception as exc:  # noqa: BLE001
        return None, f"题意抽取解析失败：{type(exc).__name__}: {exc}"
    if not isinstance(payload, dict):
        return None, "题意抽取 JSON 顶层必须是对象"
    return payload, ""


def _coerce_partial_payload(payload: Dict[str, Any], original_problem: str) -> Dict[str, Any]:
    partial = dict(payload or {})
    partial["subject"] = _canonicalize_subject(
        str(partial.get("subject") or ""),
        original_problem,
        partial.get("subfield_candidates"),
    )
    for field_name in ("subfield_candidates", "variables", "conditions", "hard_constraints", "target"):
        partial[field_name] = _coerce_list(partial.get(field_name), field_name)
    partial["answer_type"] = _canonicalize_answer_type(
        str(partial.get("answer_type") or ""),
        original_problem,
        partial.get("target"),
    )
    return partial


def _try_normalize_payload(payload: Dict[str, Any]) -> tuple[ParsedProblem | None, str]:
    try:
        return _normalize_payload(payload), ""
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


def _fill_payload_from_problem(payload: Dict[str, Any], original_problem: str) -> Dict[str, Any]:
    filled = {
        "subject": "",
        "subfield_candidates": [],
        "variables": [],
        "conditions": [],
        "hard_constraints": [],
        "target": [],
        "answer_type": "",
        **dict(payload or {}),
    }
    text = str(original_problem or "").strip()

    filled["subject"] = _canonicalize_subject(
        str(filled.get("subject") or ""),
        text,
        filled.get("subfield_candidates"),
    )
    if not filled["subfield_candidates"]:
        filled["subfield_candidates"] = _infer_subfields(text, filled["subject"])
    if not filled["variables"]:
        filled["variables"] = _infer_variables(text)
    if not filled["conditions"]:
        filled["conditions"] = _infer_conditions(text)
    if not filled["hard_constraints"]:
        filled["hard_constraints"] = _infer_hard_constraints(
            filled.get("conditions", []),
            text,
        )
    if not filled["target"]:
        filled["target"] = _infer_targets(text)
    filled["answer_type"] = _canonicalize_answer_type(
        str(filled.get("answer_type") or ""),
        text,
        filled.get("target"),
    )
    return filled


def _merge_payloads(primary: Dict[str, Any], secondary: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(primary or {})
    for key in EXTRACTION_FIELDS:
        left = merged.get(key)
        right = secondary.get(key)
        if isinstance(left, list) or isinstance(right, list):
            merged[key] = _merge_lists(left, right)
        elif str(right or "").strip() and not str(left or "").strip():
            merged[key] = right
    if secondary.get("subject"):
        merged["subject"] = secondary["subject"]
    if secondary.get("answer_type"):
        merged["answer_type"] = secondary["answer_type"]
    return merged


def _merge_lists(left: Any, right: Any) -> list[str]:
    merged: list[str] = []
    for value in [*(left if isinstance(left, list) else []), *(right if isinstance(right, list) else [])]:
        item = str(value or "").strip()
        if item and item not in merged:
            merged.append(item)
    return merged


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

    answer_type = str(payload["answer_type"] or "").strip()
    if not answer_type:
        raise ValueError("answer_type 不能为空。")

    return ParsedProblem(
        subject=subject,
        subfield_candidates=subfields,
        variables=variables,
        conditions=conditions,
        hard_constraints=hard_constraints,
        target="\n".join(targets),
        answer_type=answer_type,
    )


def _coerce_list(value: Any, field_name: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        items = value
    elif isinstance(value, str):
        items = re.split(r"[\n;；]+", value)
    else:
        items = [value]
    cleaned: list[str] = []
    for item in items:
        text = re.sub(r"^\s*(?:[-*•]|[0-9]+[.)、])\s*", "", str(item or "").strip())
        if not text or text.lower() in {"none", "null", "n/a", "无"}:
            continue
        if field_name == "variables":
            text = text.replace("$", "")
        if text not in cleaned:
            cleaned.append(text)
    return cleaned[: LIST_FIELDS[field_name][1]]


def _normalized_list(value: Any, field_name: str) -> list[str]:
    minimum, maximum = LIST_FIELDS[field_name]
    cleaned = _coerce_list(value, field_name)
    if len(cleaned) < minimum:
        raise ValueError(f"{field_name} 至少需要 {minimum} 项。")
    return cleaned[:maximum]


def _canonicalize_subject(value: str, original_problem: str, subfields: Any = None) -> str:
    text = str(value or "").strip()
    if text in COMPETITION_CATEGORIES:
        heuristic = _infer_subject(original_problem, subfields)
        if text in {"概率论", "随机过程"} and heuristic == "离散数学":
            return heuristic
        return text
    aliases = {
        "组合数学": "离散数学",
        "图论": "离散数学",
        "数理逻辑": "离散数学",
        "概率": "概率论",
        "离散概率模型": "概率论",
        "线性代数": "高等代数",
    }
    if text in aliases:
        return aliases[text]
    return _infer_subject(original_problem, subfields)


def _infer_subject(original_problem: str, subfields: Any = None) -> str:
    text = f"{original_problem}\n{' '.join(_coerce_list(subfields, 'subfield_candidates'))}".lower()
    score = {
        "离散数学": 0,
        "概率论": 0,
        "随机过程": 0,
        "高等代数": 0,
        "数学分析": 0,
        "数值分析": 0,
        "运筹学": 0,
    }
    discrete_keywords = [
        "coin", "coins", "heads", "tails", "configuration", "finite", "sequence",
        "steps", "flip", "state", "2^n", "2^{n}", "combin", "graph", "game",
        "硬币", "正面", "反面", "构型", "状态", "步骤", "有限", "翻转", "序列",
    ]
    probability_keywords = [
        "probability", "random", "expectation", "variance", "distribution", "event",
        "概率", "随机", "期望", "方差", "分布",
    ]
    algebra_keywords = ["matrix", "vector", "eigen", "determinant", "矩阵", "向量", "行列式", "特征值"]
    analysis_keywords = ["limit", "continuous", "integral", "derivative", "极限", "连续", "积分", "导数"]
    numerical_keywords = ["algorithm", "approximation", "error", "iterate", "数值", "误差", "迭代"]
    or_keywords = ["optimal", "minimize", "maximize", "规划", "最优", "运输", "调度"]

    for word in discrete_keywords:
        if word in text:
            score["离散数学"] += 2
    for word in probability_keywords:
        if word in text:
            score["概率论"] += 2
    for word in algebra_keywords:
        if word in text:
            score["高等代数"] += 2
    for word in analysis_keywords:
        if word in text:
            score["数学分析"] += 2
    for word in numerical_keywords:
        if word in text:
            score["数值分析"] += 2
    for word in or_keywords:
        if word in text:
            score["运筹学"] += 2

    best = max(score.items(), key=lambda item: item[1])
    return best[0] if best[1] > 0 else "非基础及进阶课程"


def _canonicalize_answer_type(value: str, original_problem: str, targets: Any = None) -> str:
    text = str(value or "").strip()
    if text in ANSWER_TYPES:
        return text
    combined = f"{original_problem}\n{' '.join(_coerce_list(targets, 'target'))}".lower()
    if any(token in combined for token in ("prove", "show that", "证明")):
        if any(token in combined for token in ("average", "expression", "determine", "求平均", "表达式")):
            return "表达式"
        return "证明"
    if any(token in combined for token in ("average", "expectation", "formula", "expression", "平均", "表达式")):
        return "表达式"
    if any(token in combined for token in ("construct", "构造")):
        return "构造"
    if any(token in combined for token in ("counterexample", "反例")):
        return "反例"
    return "表达式"


def _infer_subfields(original_problem: str, subject: str) -> list[str]:
    text = original_problem.lower()
    if subject == "离散数学":
        if any(token in text for token in ("coin", "configuration", "state", "step", "flip", "硬币", "构型", "状态")):
            return ["组合数学", "离散动力系统", "计数问题"]
        if any(token in text for token in ("graph", "顶点", "边")):
            return ["图论"]
        return ["组合数学"]
    if subject == "概率论":
        return ["离散概率模型", "期望计算"]
    if subject == "高等代数":
        return ["线性代数"]
    if subject == "数学分析":
        return ["极限与连续"]
    return [subject]


def _infer_variables(original_problem: str) -> list[str]:
    matches = re.findall(
        r"\\[A-Za-z]+(?:\([A-Za-z]\))?|(?<![A-Za-z])[A-Z](?:\([A-Za-z]\))?(?![A-Za-z])|(?<![A-Za-z])[a-z]\([A-Za-z]\)(?![A-Za-z])|(?<![A-Za-z])[a-z](?:_\{?\\?[A-Za-z0-9]+\}?|_\d+|\^\d+)(?![A-Za-z])",
        original_problem,
    )
    cleaned: list[str] = []
    for item in matches:
        text = item.strip()
        if len(text) == 1 and not text.isalpha():
            continue
        if text.lower() in {"let", "for", "the", "and", "has", "his", "show", "that", "all"}:
            continue
        if text not in cleaned:
            cleaned.append(text)
    return cleaned[:8]


def _infer_conditions(original_problem: str) -> list[str]:
    sentences = re.split(r"(?<=[.!?。])\s+", original_problem.strip())
    conditions: list[str] = []
    for sentence in sentences:
        text = sentence.strip()
        if not text:
            continue
        lowered = text.lower()
        if any(
            token in lowered
            for token in ("let ", "if ", "when ", "where ", "given ", "suppose ", "assume ", "若", "设", "每一步", "否则")
        ):
            if text not in conditions:
                conditions.append(text)
    return conditions[:8]


def _infer_hard_constraints(conditions: Any, original_problem: str) -> list[str]:
    items = _coerce_list(conditions, "conditions")
    constraints: list[str] = []
    for item in items:
        lowered = item.lower()
        if any(token in lowered for token in ("if", "otherwise", "exactly", "only", "must", "若", "否则", "恰有", "严格")):
            if item not in constraints:
                constraints.append(item)
    if not constraints and "2^" in original_problem:
        constraints.append("初始配置总数由题面给定，不能改变。")
    return constraints[:8]


def _infer_targets(original_problem: str) -> list[str]:
    text = original_problem.strip()
    targets: list[str] = []
    patterns = [
        r"(Show that .*?)(?:\.|$)",
        r"(Determine .*?)(?:\.|$)",
        r"(Find .*?)(?:\.|$)",
        r"(Prove .*?)(?:\.|$)",
        r"(证明.*?)(?:。|$)",
        r"(求.*?)(?:。|$)",
    ]
    for pattern in patterns:
        for match in re.findall(pattern, text, flags=re.IGNORECASE | re.DOTALL):
            target = " ".join(str(match).split()).strip()
            if target and target not in targets:
                targets.append(target)
    if not targets:
        last_sentence = re.split(r"(?<=[.!?。])\s+", text)[-1].strip()
        if last_sentence:
            targets.append(last_sentence)
    return targets[:16]


def _strip_code_fence(raw: str) -> str:
    match = re.fullmatch(
        r"\s*```(?:json)?\s*(.*?)\s*```\s*",
        raw,
        flags=re.DOTALL | re.IGNORECASE,
    )
    return match.group(1).strip() if match else raw


def _model_response_trace(response: ModelResponse) -> Dict[str, Any]:
    content = str(response.content or "")
    return {
        "finish_reason": response.finish_reason or "",
        "content_length": len(content),
        "tool_call_count": len(response.tool_calls),
        "argument_error_count": sum(
            1 for call in response.tool_calls if call.argument_parse_error is not None
        ),
        "usage": response.usage.to_dict(),
    }


__all__ = [
    "ANSWER_TYPES",
    "COMPETITION_CATEGORIES",
    "EXTRACT_PROMPT",
    "extract_problem_node",
    "normalize_competition_category",
]
