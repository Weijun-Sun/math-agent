# OpenAI-Math 答案编排模块：直接从结构化 Claims 生成答案，不使用额外文本协议。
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


def _part_count(route: Any, parsed: Any, claims: list[dict[str, Any]]) -> int:
    claim_count = max(
        (_safe_int(claim.get("part_id"), index) for index, claim in enumerate(claims, start=1)),
        default=1,
    )
    parsed_parts = _value(parsed, "parts", []) or []
    return max(1, _safe_int(_value(route, "part_count", 1), 1), len(parsed_parts), claim_count)


def _is_multi_part(route: Any, expected_count: int) -> bool:
    return bool(_value(route, "is_multi_part", False)) or expected_count > 1


def _claim_answer(claim: dict[str, Any]) -> str:
    return str(claim.get("content") or claim.get("conclusion") or claim.get("answer") or "").strip()


def _compile_claims(
    claims: list[dict[str, Any]],
    *,
    route: Any = None,
    parsed: Any = None,
    source: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    claims_by_part: dict[int, dict[str, Any]] = {}
    for index, claim in enumerate(claims, start=1):
        if not isinstance(claim, dict):
            continue
        claims_by_part[_safe_int(claim.get("part_id"), index)] = claim

    expected_count = _part_count(route, parsed, claims)
    parts: list[dict[str, Any]] = []
    missing_parts: list[int] = []
    for part_id in range(1, expected_count + 1):
        claim = claims_by_part.get(part_id, {})
        answer = _claim_answer(claim)
        if not answer or answer.upper() == "UNKNOWN":
            answer = "UNKNOWN"
            missing_parts.append(part_id)
        parts.append(
            {
                "part_id": part_id,
                "answer": answer,
                "status": str(claim.get("status") or "unknown"),
                "claim_type": str(claim.get("claim_type") or "logical"),
                "evidence_refs": list(claim.get("evidence_refs", []) or []),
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
        "source": source,
    }
    event = {
        "step": "answer_compiled",
        "content": {
            "answer": answer,
            "part_count": len(parts),
            "missing_parts": missing_parts,
            "source": source,
        },
    }
    return artifact, event


def compile_answer(
    policy_artifact: dict[str, Any],
    route: Any = None,
    parsed: Any = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    claims = policy_artifact.get("derived_conclusions", []) if isinstance(policy_artifact, dict) else []
    return _compile_claims(
        [claim for claim in claims if isinstance(claim, dict)],
        route=route,
        parsed=parsed,
        source="policy_claims",
    )


def compile_from_verified_claims(
    *,
    problem: Any = None,
    claims: Any = None,
    route: Any = None,
    parsed: Any = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    del problem
    claim_list = [claim for claim in list(claims or []) if isinstance(claim, dict)]
    return _compile_claims(claim_list, route=route, parsed=parsed, source="verified_claims")


def compile(
    *,
    problem: Any = None,
    claims: Any = None,
    policy_artifact: dict[str, Any] | None = None,
    route: Any = None,
    parsed: Any = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if claims is not None:
        return compile_from_verified_claims(problem=problem, claims=claims, route=route, parsed=parsed)
    return compile_answer(policy_artifact or {}, route, parsed)


__all__ = ["compile", "compile_answer", "compile_from_verified_claims"]
