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


def _part_count(route: Any, parsed: Any) -> int:
    parsed_parts = _value(parsed, "parts", []) or []
    parsed_count = _safe_int(_value(parsed, "part_count", len(parsed_parts)), len(parsed_parts))
    route_count = _safe_int(_value(route, "part_count", parsed_count or 1), parsed_count or 1)
    return max(1, route_count, parsed_count, len(parsed_parts))


def _is_multi_part(route: Any, expected_count: int) -> bool:
    return bool(_value(route, "is_multi_part", False)) or expected_count > 1


def _claim_answer(claim: dict[str, Any]) -> str:
    return str(claim.get("content") or claim.get("conclusion") or claim.get("answer") or "").strip()


def _claim_priority(claim: dict[str, Any], index: int) -> tuple[int, int, int, int]:
    status = str(claim.get("status") or "unknown").strip().lower()
    status_score = {
        "verified": 4,
        "accepted": 3,
        "passed": 3,
        "unknown": 2,
        "unresolved": 1,
        "failed": 0,
    }.get(status, 1)
    answer = _claim_answer(claim)
    answer_score = int(bool(answer) and answer.upper() != "UNKNOWN")
    evidence_score = int(bool(claim.get("evidence_refs")))
    return status_score, answer_score, evidence_score, index


def _compile_claims(
    claims: list[dict[str, Any]],
    *,
    route: Any = None,
    parsed: Any = None,
    source: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    expected_count = _part_count(route, parsed)
    claims_by_part: dict[int, dict[str, Any]] = {}
    claim_priorities: dict[int, tuple[int, int, int, int]] = {}
    ignored_claims: list[dict[str, Any]] = []
    duplicate_parts: list[int] = []
    for index, claim in enumerate(claims, start=1):
        if not isinstance(claim, dict):
            continue
        declared_part_id = _safe_int(claim.get("part_id"), index)
        if expected_count == 1:
            part_id = 1
        elif 1 <= declared_part_id <= expected_count:
            part_id = declared_part_id
        else:
            ignored_claims.append(
                {
                    "part_id": declared_part_id,
                    "reason": "part_id_out_of_range",
                }
            )
            continue

        priority = _claim_priority(claim, index)
        if part_id in claims_by_part:
            duplicate_parts.append(part_id)
        if part_id not in claims_by_part or priority > claim_priorities[part_id]:
            claims_by_part[part_id] = claim
            claim_priorities[part_id] = priority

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
        "ignored_claims": ignored_claims,
        "duplicate_parts": sorted(set(duplicate_parts)),
        "source": source,
    }
    event = {
        "step": "answer_compiled",
        "content": {
            "answer": answer,
            "part_count": len(parts),
            "missing_parts": missing_parts,
            "ignored_claim_count": len(ignored_claims),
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
