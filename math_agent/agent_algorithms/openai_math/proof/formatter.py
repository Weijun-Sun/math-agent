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

    del parsed
    verified_records = [
        dict(conclusion)
        for conclusion in conclusions
        if isinstance(conclusion, dict) and conclusion.get("status") == "verified"
    ]
    explicit_finals = [
        record
        for record in verified_records
        if str(record.get("conclusion_id") or "") == "final"
        or str(record.get("conclusion_id") or "").startswith("final_part_")
    ]
    if explicit_finals:
        return _compile_dependency_proof(verified_records, explicit_finals)
    if any(
        str(record.get("conclusion_id") or "").startswith("lemma_")
        or bool(record.get("depends_on"))
        for record in verified_records
    ):
        return {
            "answer": "UNKNOWN",
            "parts": [],
            "part_count": 0,
            "missing_parts": [1],
            "missing_dependencies": ["final"],
            "dependency_order": [],
            "answer_valid": False,
            "needs_repair": True,
            "source": "verified_dependency_proof",
        }

    expected_ids = [1]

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
            conclusion_id=str(conclusion.get("conclusion_id") or "").strip(),
            tool_ids=[str(item) for item in conclusion.get("tool_ids", []) if str(item).strip()],
            depends_on=[str(item) for item in conclusion.get("depends_on", []) if str(item).strip()],
        )
        if proof.proof:
            by_part[part_id] = proof
            evidence_by_part[part_id] = proof.tool_ids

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
                    "tool_ids": [],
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
                "tool_ids": evidence_by_part.get(part_id, []),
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


def _compile_dependency_proof(
    records: list[dict[str, Any]],
    finals: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compile only verified dependency closures rooted at final nodes."""

    by_id = {
        str(record.get("conclusion_id") or "").strip(): record
        for record in records
        if str(record.get("conclusion_id") or "").strip()
    }
    missing_dependencies: list[str] = []
    cyclic_dependencies: list[str] = []

    def closure(root_id: str) -> list[str]:
        order: list[str] = []
        visited: set[str] = set()
        visiting: set[str] = set()

        def visit(conclusion_id: str) -> None:
            if conclusion_id in visited:
                return
            if conclusion_id in visiting:
                cyclic_dependencies.append(conclusion_id)
                return
            record = by_id.get(conclusion_id)
            if record is None:
                missing_dependencies.append(conclusion_id)
                return
            visiting.add(conclusion_id)
            for dependency in record.get("depends_on", []) or []:
                visit(str(dependency).strip())
            visiting.remove(conclusion_id)
            visited.add(conclusion_id)
            order.append(conclusion_id)

        visit(root_id)
        return order

    def final_sort_key(record: dict[str, Any]) -> tuple[int, int]:
        conclusion_id = str(record.get("conclusion_id") or "")
        if conclusion_id == "final":
            return 0, 1
        try:
            return 1, int(conclusion_id.rsplit("_", 1)[-1])
        except (TypeError, ValueError):
            return 1, 10**9

    parts: list[dict[str, Any]] = []
    dependency_order: list[str] = []
    for final_record in sorted(finals, key=final_sort_key):
        final_id = str(final_record.get("conclusion_id") or "")
        node_ids = closure(final_id)
        dependency_order.extend(node_id for node_id in node_ids if node_id not in dependency_order)
        texts: list[str] = []
        for node_id in node_ids:
            record = by_id[node_id]
            proof = ProofPart(
                part_id=_safe_int(record.get("part_id"), 1),
                statement=str(record.get("statement") or "").strip(),
                proof=str(record.get("proof") or record.get("content") or "").strip(),
                conclusion_id=node_id,
                tool_ids=[str(item) for item in record.get("tool_ids", []) if str(item).strip()],
                depends_on=[str(item) for item in record.get("depends_on", []) if str(item).strip()],
            )
            if proof.final_text:
                texts.append(f"[{node_id}]\n{proof.final_text}")
        if final_id.startswith("final_part_"):
            part_id = _safe_int(final_id.rsplit("_", 1)[-1], len(parts) + 1)
        else:
            part_id = 1
        answer = "\n\n".join(texts).strip()
        parts.append(
            {
                "part_id": part_id,
                "statement": str(final_record.get("statement") or "").strip(),
                "proof": answer,
                "answer": answer or "UNKNOWN",
                "status": "verified" if answer else "missing",
                "tool_ids": [str(item) for item in final_record.get("tool_ids", []) if str(item).strip()],
                "final_conclusion_id": final_id,
            }
        )

    valid = (
        bool(parts)
        and not missing_dependencies
        and not cyclic_dependencies
        and all(part["answer"] != "UNKNOWN" for part in parts)
    )
    answer = (
        parts[0]["answer"]
        if valid and len(parts) == 1
        else "\n\n".join(f"{part['part_id']}. {part['answer']}" for part in parts)
        if valid
        else "UNKNOWN"
    )
    return {
        "answer": answer,
        "parts": parts,
        "part_count": len(parts),
        "missing_parts": [],
        "missing_dependencies": sorted(set(missing_dependencies)),
        "cyclic_dependencies": sorted(set(cyclic_dependencies)),
        "dependency_order": dependency_order,
        "answer_valid": valid,
        "needs_repair": not valid,
        "source": "verified_dependency_proof",
    }


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


__all__ = ["compile_verified_proof"]
