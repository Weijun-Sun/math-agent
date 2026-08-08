from __future__ import annotations

from dataclasses import asdict
from typing import Any

from . import answer_extractor


def sanitize(value: Any) -> str:
    return answer_extractor.sanitize(value)


def render_single(answer: Any) -> str:
    cleaned = sanitize(answer)
    return cleaned or "UNKNOWN"


def render_multi_part(parts: Any) -> str:
    normalized = _normalize_parts(parts)
    if not normalized:
        return "UNKNOWN"
    return "\n".join(f"{part_id}. {render_single(answer)}" for part_id, answer in normalized)


def render_solution_set(values: Any) -> str:
    if values is None:
        return "UNKNOWN"
    if isinstance(values, str):
        cleaned = sanitize(values)
        return cleaned or "UNKNOWN"
    if not isinstance(values, (list, tuple, set)):
        cleaned = sanitize(values)
        return cleaned or "UNKNOWN"
    items = []
    for item in values:
        cleaned = sanitize(item)
        if cleaned and cleaned not in items:
            items.append(cleaned)
    return "{" + ", ".join(items) + "}" if items else "UNKNOWN"


def render_interval(lower: Any, upper: Any, left_closed: bool = True, right_closed: bool = True) -> str:
    left = "[" if left_closed else "("
    right = "]" if right_closed else ")"
    return f"{left}{sanitize(lower)}, {sanitize(upper)}{right}"


def render_matrix(matrix: Any) -> str:
    if not isinstance(matrix, (list, tuple)) or not matrix:
        return "UNKNOWN"
    rows = []
    for row in matrix:
        if not isinstance(row, (list, tuple)):
            return "UNKNOWN"
        rows.append("[" + ", ".join(sanitize(item) for item in row) + "]")
    return "[" + ", ".join(rows) + "]"


def render_proof(text: Any) -> str:
    cleaned = sanitize(text)
    return cleaned or "UNKNOWN"


def compile_answer(
    policy_artifact: dict[str, Any],
    route: Any = None,
    parsed: Any = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    derived_map: dict[int, dict[str, Any]] = {}
    for item in policy_artifact.get("conclusions", []) if isinstance(policy_artifact, dict) else []:
        if not isinstance(item, dict):
            continue
        part_id = _safe_int(item.get("part_id"), 0)
        if part_id <= 0:
            continue
        derived_map[part_id] = item

    expected_count = max(
        1,
        _route_part_count(route, 1),
        max(derived_map.keys()) if derived_map else 1,
        len(getattr(parsed, "parts", []) or []) if parsed is not None else 1,
    )
    part_entries: list[dict[str, Any]] = []
    missing_parts: list[int] = []
    for part_id in range(1, expected_count + 1):
        source = derived_map.get(part_id, {})
        conclusion = sanitize(source.get("content") or "")
        status = str(source.get("status") or "unknown").lower()
        if not conclusion:
            conclusion = "UNKNOWN"
        if conclusion == "UNKNOWN":
            missing_parts.append(part_id)
        part_entries.append(
            {
                "part_id": part_id,
                "answer": conclusion,
                "status": status,
                "evidence": sanitize(source.get("evidence") or ""),
            }
        )

    answer_format = _route_answer_format(route)
    if expected_count == 1 and not _route_is_multi_part(route):
        answer = _render_by_format(answer_format, part_entries[0]["answer"] if part_entries else "UNKNOWN")
    else:
        answer = render_multi_part(part_entries)

    raw_answer = "\n".join(
        ["[[ANSWER_BEGIN]]"]
        + [f"[[PART_{entry['part_id']}]]\n{entry['answer']}" for entry in part_entries]
        + ["[[ANSWER_END]]"]
    )
    compiler_artifact = {
        "raw_protocol": raw_answer,
        "answer": answer,
        "parts": part_entries,
        "part_count": len(part_entries),
        "missing_parts": missing_parts,
        "protocol_valid": bool(raw_answer and answer),
        "answer_valid": bool(answer) and answer != "UNKNOWN",
        "needs_repair": bool(missing_parts) or not bool(answer) or answer == "UNKNOWN",
        "route_subject": _route_value(route, "subject", "general"),
        "route_subfield": _route_value(route, "subfield", "general"),
        "answer_format": answer_format,
        "policy_status": str(policy_artifact.get("status") or "partial"),
        "policy_method": str(policy_artifact.get("method") or "unknown"),
        "policy_confidence": _safe_float(policy_artifact.get("confidence"), 0.0),
        "policy_open_questions": list(policy_artifact.get("open_questions", [])) if isinstance(policy_artifact, dict) else [],
        "policy_notes": sanitize(policy_artifact.get("notes") or "") if isinstance(policy_artifact, dict) else "",
    }
    event = {
        "step": "answer_compile",
        "content": {
            "raw_answer": raw_answer,
            "answer": answer,
            "compiled_artifact": compiler_artifact,
        },
    }
    return compiler_artifact, event


def compile_from_verified_conclusions(
    *,
    problem: Any = None,
    conclusions: Any = None,
    route: Any = None,
    parsed: Any = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    verified_conclusions = []
    if isinstance(conclusions, list):
        for index, item in enumerate(conclusions, start=1):
            if not isinstance(item, dict):
                continue
            conclusion = sanitize(item.get("content") or "")
            if not conclusion:
                continue
            verified_conclusions.append(
                {
                    "part_id": _safe_int(item.get("part_id") or item.get("id"), index),
                    "status": str(item.get("status") or "complete").lower(),
                    "conclusion_type": str(item.get("conclusion_type") or "logical").strip().lower(),
                    "content": conclusion,
                    "evidence": sanitize(item.get("evidence") or ""),
                }
            )

    synthetic_policy_artifact = {
        "status": "complete" if verified_conclusions else "blocked",
        "method": "verified_conclusions",
        "confidence": 1.0 if verified_conclusions else 0.0,
        "conclusions": verified_conclusions,
        "open_questions": [],
        "notes": "final_answer compiled from verified_conclusions",
        "tool_requests": [],
    }
    compiler_artifact, event = compile_answer(synthetic_policy_artifact, route, parsed)
    event["step"] = "answer_compile_verified_conclusions"
    if isinstance(event.get("content"), dict):
        event["content"].update(
            {
                "problem": problem,
                "conclusions_count": len(verified_conclusions),
                "source": "verified_conclusions",
            }
        )
    compiler_artifact["source"] = "verified_conclusions"
    compiler_artifact["conclusions_count"] = len(verified_conclusions)
    return compiler_artifact, event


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


def _render_by_format(answer_format: str, answer: Any) -> str:
    normalized = (answer_format or "").strip().lower()
    if normalized == "solution_set":
        return render_solution_set(answer)
    if normalized == "interval":
        if isinstance(answer, dict):
            return render_interval(
                answer.get("lower"),
                answer.get("upper"),
                bool(answer.get("left_closed", True)),
                bool(answer.get("right_closed", True)),
            )
    if normalized == "matrix":
        return render_matrix(answer)
    if normalized == "proof":
        return render_proof(answer)
    return render_single(answer)


def _normalize_parts(parts: Any) -> list[tuple[int, Any]]:
    if isinstance(parts, dict):
        items = []
        for key, value in parts.items():
            part_id = _safe_int(key, 0)
            if part_id > 0:
                items.append((part_id, value))
        return sorted(items, key=lambda item: item[0])
    if not isinstance(parts, (list, tuple)):
        return []
    normalized: list[tuple[int, Any]] = []
    for index, item in enumerate(parts, start=1):
        if isinstance(item, dict):
            part_id = _safe_int(item.get("part_id") or item.get("id"), index)
            answer = item.get("answer") if "answer" in item else item.get("conclusion", item)
            normalized.append((part_id, answer))
        else:
            normalized.append((index, item))
    return normalized


def _route_value(route: Any, name: str, default: Any = None) -> Any:
    if route is None:
        return default
    if isinstance(route, dict):
        return route.get(name, default)
    return getattr(route, name, default)


def _route_answer_format(route: Any) -> str:
    return str(_route_value(route, "answer_format", "auto") or "auto")


def _route_is_multi_part(route: Any) -> bool:
    return bool(_route_value(route, "is_multi_part", False))


def _route_part_count(route: Any, default: int = 1) -> int:
    try:
        return max(1, int(_route_value(route, "part_count", default)))
    except (TypeError, ValueError):
        return max(1, default)


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 1) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default

