# OpenAI-Math 答案编排模块：直接从结构化 Math conclusions 生成答案，不使用额外文本协议。
from __future__ import annotations

from typing import Any


def _value(source: Any, key: str, default: Any = None) -> Any:
    if isinstance(source, dict):
        return source.get(key, default)
    return getattr(source, key, default)


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _part_count(route: Any, parsed: Any) -> int:
    parsed_parts = _value(parsed, "parts", []) or []
    parsed_count = _safe_int(_value(parsed, "part_count", len(parsed_parts)), len(parsed_parts))
    route_count = _safe_int(_value(route, "part_count", parsed_count or 1), parsed_count or 1)
    return max(1, route_count, parsed_count, len(parsed_parts))


def _is_multi_part(route: Any, expected_count: int) -> bool:
    return bool(_value(route, "is_multi_part", False)) or expected_count > 1


def _requires_verified_proof_chain(parsed: Any) -> bool:
    root_goal = _value(parsed, "root_goal_spec", {}) or {}
    root_answer_type = str(_value(root_goal, "answer_type", "") or "").strip().lower()
    parsed_answer_type = str(_value(parsed, "answer_type", "") or "").strip().lower()
    return root_answer_type in {"proof", "proof_and_expression"} or parsed_answer_type == "proof"


def _conclusion_answer(conclusion: dict[str, Any]) -> str:
    return str(conclusion.get("content") or "").strip()


def _conclusion_priority(conclusion: dict[str, Any], index: int) -> tuple[int, int, int, int]:
    status = str(conclusion.get("status") or "unknown").strip().lower()
    status_score = {
        "verified": 4,
        "accepted": 3,
        "passed": 3,
        "unknown": 2,
        "unresolved": 1,
        "failed": 0,
    }.get(status, 1)
    answer = _conclusion_answer(conclusion)
    answer_score = int(bool(answer) and answer.upper() != "UNKNOWN")
    evidence_score = int(bool(conclusion.get("tool_ids")))
    return status_score, answer_score, evidence_score, index


def _compile_conclusions(
    conclusions: list[dict[str, Any]],
    *,
    route: Any = None,
    parsed: Any = None,
    source: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    expected_count = _part_count(route, parsed)
    conclusions_by_part: dict[int, dict[str, Any]] = {}
    conclusion_priorities: dict[int, tuple[int, int, int, int]] = {}
    ignored_conclusions: list[dict[str, Any]] = []
    duplicate_parts: list[int] = []
    for index, conclusion in enumerate(conclusions, start=1):
        if not isinstance(conclusion, dict):
            continue
        declared_part_id = _safe_int(conclusion.get("part_id"), index)
        if expected_count == 1:
            part_id = 1
        elif 1 <= declared_part_id <= expected_count:
            part_id = declared_part_id
        else:
            ignored_conclusions.append(
                {
                    "part_id": declared_part_id,
                    "reason": "part_id_out_of_range",
                }
            )
            continue

        priority = _conclusion_priority(conclusion, index)
        if part_id in conclusions_by_part:
            duplicate_parts.append(part_id)
        if part_id not in conclusions_by_part or priority > conclusion_priorities[part_id]:
            conclusions_by_part[part_id] = conclusion
            conclusion_priorities[part_id] = priority

    parts: list[dict[str, Any]] = []
    missing_parts: list[int] = []
    for part_id in range(1, expected_count + 1):
        conclusion = conclusions_by_part.get(part_id, {})
        answer = _conclusion_answer(conclusion)
        if not answer or answer.upper() == "UNKNOWN":
            answer = "UNKNOWN"
            missing_parts.append(part_id)
        parts.append(
            {
                "part_id": part_id,
                "answer": answer,
                "status": str(conclusion.get("status") or "unknown"),
                "conclusion_type": str(conclusion.get("conclusion_type") or "logical"),
                "tool_ids": list(conclusion.get("tool_ids", []) or []),
            }
        )

    if _is_multi_part(route, expected_count):
        answer = "\n".join(f"{part['part_id']}. {part['answer']}" for part in parts)
    else:
        answer = parts[0]["answer"] if parts else "UNKNOWN"

    artifact = {
        "answer": answer,
        "parts": parts,
        "part_count": len(parts),
        "missing_parts": missing_parts,
        "answer_valid": bool(answer and answer != "UNKNOWN" and not missing_parts),
        "needs_repair": bool(missing_parts),
        "ignored_conclusions": ignored_conclusions,
        "duplicate_parts": sorted(set(duplicate_parts)),
        "source": source,
    }
    event = {
        "step": "answer_compiled",
        "content": {
            "answer": answer,
            "part_count": len(parts),
            "missing_parts": missing_parts,
            "ignored_conclusion_count": len(ignored_conclusions),
            "duplicate_parts": sorted(set(duplicate_parts)),
            "source": source,
        },
    }
    return artifact, event


def compile_answer(
    policy_artifact: dict[str, Any],
    route: Any = None,
    parsed: Any = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    conclusions = policy_artifact.get("conclusions", []) if isinstance(policy_artifact, dict) else []
    return _compile_conclusions(
        [conclusion for conclusion in conclusions if isinstance(conclusion, dict)],
        route=route,
        parsed=parsed,
        source="policy_conclusions",
    )


def compile_from_verified_conclusions(
    *,
    problem: Any = None,
    conclusions: Any = None,
    route: Any = None,
    parsed: Any = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    del problem
    conclusion_list = [conclusion for conclusion in list(conclusions or []) if isinstance(conclusion, dict)]
    if (
        _part_count(route, parsed) == 1
        and len(conclusion_list) > 1
        and _requires_verified_proof_chain(parsed)
    ):
        # A single question may still require several verified plan steps
        # (for example, a termination proof followed by a computation).
        # Preserve the complete verified chain instead of treating each step
        # as a competing answer for part 1 and silently keeping only the last.
        contents = list(dict.fromkeys(
            content
            for content in (_conclusion_answer(item) for item in conclusion_list)
            if content and content.upper() != "UNKNOWN"
        ))
        merged = dict(conclusion_list[-1])
        merged.update(
            {
                "part_id": 1,
                "content": "\n\n".join(contents),
                "status": (
                    "verified"
                    if all(str(item.get("status") or "").lower() == "verified" for item in conclusion_list)
                    else str(merged.get("status") or "unknown")
                ),
                "tool_ids": list(dict.fromkeys(
                    str(tool_id).strip()
                    for item in conclusion_list
                    for tool_id in list(item.get("tool_ids", []) or [])
                    if str(tool_id).strip()
                )),
                "depends_on": list(dict.fromkeys(
                    str(dependency).strip()
                    for item in conclusion_list
                    for dependency in list(item.get("depends_on", []) or [])
                    if str(dependency).strip()
                )),
            }
        )
        conclusion_list = [merged]
    return _compile_conclusions(conclusion_list, route=route, parsed=parsed, source="verified_conclusions")


def compile(
    *,
    problem: Any = None,
    conclusions: Any = None,
    policy_artifact: dict[str, Any] | None = None,
    route: Any = None,
    parsed: Any = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if conclusions is not None:
        return compile_from_verified_conclusions(problem=problem, conclusions=conclusions, route=route, parsed=parsed)
    return compile_answer(policy_artifact or {}, route, parsed)


__all__ = ["compile", "compile_answer", "compile_from_verified_conclusions"]
