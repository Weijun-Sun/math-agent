# OpenAI-Math 证明答案编排：只从验证通过的结构化证明生成最终文本。
from __future__ import annotations

from typing import Any, Iterable

from .models import ProofPart


def compile_verified_proof(
    conclusions: Iterable[dict[str, Any]],
    *,
    parsed: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Preserve complete proofs and reject missing or unverified parts."""

    parsed_data = parsed if isinstance(parsed, dict) else {}
    parsed_parts = [item for item in parsed_data.get("parts", []) if isinstance(item, dict)]
    expected_ids = [_safe_int(item.get("id"), index) for index, item in enumerate(parsed_parts, start=1)]
    if not expected_ids:
        expected_count = max(1, _safe_int(parsed_data.get("part_count"), 1))
        expected_ids = list(range(1, expected_count + 1))

    by_part: dict[int, ProofPart] = {}
    evidence_by_part: dict[int, list[str]] = {}
    for index, conclusion in enumerate(conclusions, start=1):
        if not isinstance(conclusion, dict) or conclusion.get("status") != "verified":
            continue
        part_id = _safe_int(conclusion.get("part_id"), index)
        proof = ProofPart(
            part_id=part_id,
            statement=str(conclusion.get("statement") or "").strip(),
            proof=str(conclusion.get("proof") or conclusion.get("content") or "").strip(),
            evidence_ids=[str(item) for item in conclusion.get("evidence_ids", []) if str(item).strip()],
            depends_on=[str(item) for item in conclusion.get("depends_on", []) if str(item).strip()],
        )
        if proof.proof:
            by_part[part_id] = proof
            evidence_by_part[part_id] = proof.evidence_ids

    parts: list[dict[str, Any]] = []
    missing_parts: list[int] = []
    for part_id in expected_ids:
        proof = by_part.get(part_id)
        if proof is None:
            missing_parts.append(part_id)
            parts.append(
                {
                    "part_id": part_id,
                    "statement": "",
                    "proof": "",
                    "answer": "UNKNOWN",
                    "status": "missing",
                    "evidence_ids": [],
                }
            )
            continue
        parts.append(
            {
                "part_id": part_id,
                "statement": proof.statement,
                "proof": proof.proof,
                "answer": proof.final_text,
                "status": "verified",
                "evidence_ids": evidence_by_part.get(part_id, []),
            }
        )

    if len(parts) == 1:
        answer = parts[0]["answer"]
    else:
        answer = "\n\n".join(f"{part['part_id']}. {part['answer']}" for part in parts)
    valid = bool(parts) and not missing_parts and all(part["answer"] != "UNKNOWN" for part in parts)
    return {
        "answer": answer if valid else "UNKNOWN",
        "parts": parts,
        "part_count": len(parts),
        "missing_parts": missing_parts,
        "answer_valid": valid,
        "needs_repair": not valid,
        "source": "verified_proof",
    }


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


__all__ = ["compile_verified_proof"]
