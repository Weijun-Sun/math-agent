# OpenAI-Math 题意抽取节点：完成模型读题、结构校验和启发式降级。
from __future__ import annotations

import re
from dataclasses import asdict
from typing import Any, Dict

from math_agent.knowledge.taxonomy import subjects as taxonomy
from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.schemas import ParsedProblem, ProblemPart
from math_agent.schemas.model_response_adapter import ModelResponse

from ..state import NodeResult, facts_from_parsed, merge_solve_state, safe_int


PROOF_TASK_TYPES = {"proof", "construction", "counterexample"}


def extract_problem_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Understand one raw problem and commit the normalized problem resource."""

    idx = state.get("idx", 0)
    parsed, diagnostics = _extract_problem(agent, state["raw_problem"])
    payload = asdict(parsed)
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="extract",
        parsed=payload,
        problem_spec={
            "idx": idx,
            "target": parsed.target,
            "problem_type": parsed.problem_type,
            "variables": parsed.variables,
            "conditions": parsed.conditions,
            "part_count": parsed.part_count,
            "is_multi_part": parsed.is_multi_part,
            "answer_format": parsed.answer_format,
        },
        subproblems=[asdict(part) for part in parsed.parts],
        verified_facts=facts_from_parsed(parsed),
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


def _extract_problem(agent: Any, problem: str) -> tuple[ParsedProblem, Dict[str, Any]]:
    fallback = _heuristic_extract_problem(problem)
    try:
        response = agent.openai_extract_llm(
            f"题目：\n{problem}\n\n请只输出结构化 JSON。",
            temperature=0.0,
            max_tokens=int(agent.config.extractor_max_tokens),
            thinking_mode=False,
        )
    except Exception as exc:  # Model failure must not prevent the workflow from routing.
        return fallback, {
            "model": {},
            "parse_ok": False,
            "fallback_used": True,
            "parse_error": f"model_request_failed: {type(exc).__name__}",
        }

    data = mathmcp_protocol.extract_json_object(response.content or "")
    if not isinstance(data, dict):
        return fallback, {
            "model": _model_response_trace(response),
            "parse_ok": False,
            "fallback_used": True,
            "parse_error": "no_valid_problem_json",
        }

    parts = _parts_from_json(data.get("parts")) or fallback.parts
    if not parts:
        parts = [
            ProblemPart(
                id=1,
                label="",
                target=str(data.get("target") or fallback.target),
                answer_type="expression",
            )
        ]
    parts = _normalize_task_types(problem, parts)
    part_count = max(1, safe_int(data.get("part_count"), len(parts)))
    is_multi_part = bool(data.get("is_multi_part", part_count > 1)) or part_count > 1
    answer_format = str(data.get("answer_format") or fallback.answer_format or "single")
    if is_multi_part:
        answer_format = "multi_part"
    elif any(part.answer_type in PROOF_TASK_TYPES for part in parts):
        answer_format = "proof"

    parsed = ParsedProblem(
        problem_type=_string_list(data.get("problem_type")) or fallback.problem_type,
        variables=_string_list(data.get("variables")) or fallback.variables,
        conditions=_string_list(data.get("conditions")) or fallback.conditions,
        target=str(data.get("target") or fallback.target),
        domain=str(data.get("domain") or fallback.domain),
        difficulty=str(data.get("difficulty") or fallback.difficulty),
        possible_methods=_string_list(data.get("possible_methods")) or fallback.possible_methods,
        parts=parts,
        part_count=part_count,
        is_multi_part=is_multi_part,
        answer_format=answer_format,
    )
    return parsed, {
        "model": _model_response_trace(response),
        "parse_ok": True,
        "fallback_used": False,
        "parse_error": "",
    }


def _heuristic_extract_problem(problem: str) -> ParsedProblem:
    subject = taxonomy.classify_subject(problem)
    variables = sorted(set(re.findall(r"\b[a-zA-Z]\b|\\[a-zA-Z]+", problem)))
    conditions: list[str] = []
    for pattern in (
        r"[a-zA-Z]\s*[<>]=?\s*0",
        r"[a-zA-Z]\s*\+\s*[a-zA-Z](?:\s*\+\s*[a-zA-Z])?\s*=\s*[-+]?\d+(?:\.\d+)?",
        r"[a-zA-Z]\s*\\equiv\s*[-+]?\d+\s*\\pmod\s*\d+",
    ):
        conditions.extend(match.group(0) for match in re.finditer(pattern, problem))
    target = _heuristic_target(problem)
    parts = _normalize_task_types(problem, _heuristic_parts(problem, target))
    is_multi_part = len(parts) > 1
    return ParsedProblem(
        problem_type=[subject],
        variables=variables[:12],
        conditions=list(dict.fromkeys(conditions))[:12],
        target=target,
        domain=_infer_domain(problem),
        difficulty=_estimate_difficulty(problem, subject),
        possible_methods=taxonomy.methods_for_subject(subject),
        parts=parts,
        part_count=len(parts),
        is_multi_part=is_multi_part,
        answer_format=(
            "multi_part"
            if is_multi_part
            else "proof"
            if any(part.answer_type in PROOF_TASK_TYPES for part in parts)
            else "single"
        ),
    )


def _parts_from_json(value: Any) -> list[ProblemPart]:
    if not isinstance(value, list):
        return []
    parts: list[ProblemPart] = []
    for index, item in enumerate(value, start=1):
        if not isinstance(item, dict):
            continue
        target = str(item.get("target") or "").strip()
        if not target:
            continue
        part_id = safe_int(item.get("id"), index)
        label = str(item.get("label") or (str(part_id) if len(value) > 1 else "")).strip()
        answer_type = str(item.get("answer_type") or _infer_answer_type(target)).strip() or "expression"
        parts.append(ProblemPart(id=part_id, label=label, target=target, answer_type=answer_type))
    return parts


def _normalize_task_types(problem: str, parts: list[ProblemPart]) -> list[ProblemPart]:
    """Restore proof-like task types when extraction drops the task verb."""

    overall_type = _infer_answer_type(problem)
    if overall_type not in PROOF_TASK_TYPES:
        return parts
    if any(part.answer_type in PROOF_TASK_TYPES for part in parts):
        return parts
    return [
        ProblemPart(
            id=part.id,
            label=part.label,
            target=part.target,
            answer_type=overall_type,
        )
        for part in parts
    ]


def _heuristic_parts(problem: str, fallback_target: str) -> list[ProblemPart]:
    markers = list(re.finditer(r"(?<!\d)(\d+)[\.\)]\s+", problem))
    parts: list[ProblemPart] = []
    for index, marker in enumerate(markers):
        start = marker.end()
        end = markers[index + 1].start() if index + 1 < len(markers) else len(problem)
        target = problem[start:end].strip(" \n\r\t;；。")
        if target:
            label = marker.group(1)
            parts.append(
                ProblemPart(
                    id=safe_int(label, index + 1),
                    label=label,
                    target=target,
                    answer_type=_infer_answer_type(target),
                )
            )
    if parts:
        return parts

    derivative_r = re.search(
        r"d\s*z\s*/\s*d\s*r|\\frac\s*\{\s*d\s*z\s*\}\s*\{\s*d\s*r\s*\}",
        problem,
        flags=re.IGNORECASE,
    )
    derivative_theta = re.search(
        r"d\s*z\s*/\s*d\s*\\?theta|\\frac\s*\{\s*d\s*z\s*\}\s*\{\s*d\s*\\theta\s*\}",
        problem,
        flags=re.IGNORECASE,
    )
    if derivative_r and derivative_theta:
        return [
            ProblemPart(id=1, label="1", target="find dz/dr", answer_type="expression"),
            ProblemPart(id=2, label="2", target="find dz/dtheta", answer_type="expression"),
        ]
    if re.search(r"taylor|泰勒", problem, flags=re.IGNORECASE) and re.search(
        r"accuracy|error|remainder|estimate|误差|余项|估计",
        problem,
        flags=re.IGNORECASE,
    ):
        return [
            ProblemPart(id=1, label="1", target="write the Taylor expansion", answer_type="series"),
            ProblemPart(id=2, label="2", target="estimate the error or remainder", answer_type="bound"),
        ]
    return [ProblemPart(id=1, label="", target=fallback_target, answer_type=_infer_answer_type(fallback_target))]


def _infer_answer_type(text: str) -> str:
    lowered = text.lower()
    if re.search(r"证明|试证|prove|show\s+that|establish", lowered):
        return "proof"
    if re.search(r"反例|counterexample|disprove", lowered):
        return "counterexample"
    if re.search(r"构造|construct", lowered):
        return "construction"
    if re.search(r"fourier|series|sum|级数|求和", lowered):
        return "series"
    if re.search(r"coordinate|point|saddle|maximum|minimum|坐标|极值|鞍点", lowered):
        return "classification_or_points"
    if re.search(r"error|accuracy|remainder|误差|余项", lowered):
        return "bound"
    return "expression"


def _heuristic_target(problem: str) -> str:
    for pattern in (
        r"(?:求|计算|find|compute)\s*([^。；;\n]+)",
        r"(?:证明|prove)\s*([^。；;\n]+)",
        r"(?:最终答案|answer)\s*[:：]?\s*([^。；;\n]+)",
    ):
        match = re.search(pattern, problem, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return "unknown"


def _infer_domain(problem: str) -> str:
    if re.search(r"整数|正整数|integer|\\mathbb\{Z\}", problem, flags=re.IGNORECASE):
        return "integer"
    if re.search(r"复数|complex|\\mathbb\{C\}|z\b", problem, flags=re.IGNORECASE):
        return "complex"
    if re.search(r"矩阵|matrix", problem, flags=re.IGNORECASE):
        return "matrix"
    if re.search(r"实数|real|\\mathbb\{R\}", problem, flags=re.IGNORECASE):
        return "real"
    return "unknown"


def _estimate_difficulty(problem: str, subject: str) -> str:
    if len(problem) > 600:
        return "hard"
    return "medium" if taxonomy.is_medium_by_default(subject) else "easy"


def _string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [part.strip() for part in re.split(r"[,，;；]\s*", value) if part.strip()]
    text = str(value).strip()
    return [text] if text else []


def _model_response_trace(response: ModelResponse) -> Dict[str, Any]:
    content = response.content or ""
    return {
        "finish_reason": response.finish_reason or "",
        "content_length": len(content),
        "tool_call_count": len(response.tool_calls),
        "argument_error_count": sum(
            1 for call in response.tool_calls if call.argument_parse_error is not None
        ),
        "usage": response.usage.to_dict(),
    }
