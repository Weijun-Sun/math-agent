# OpenAI-Math 证明数据结构：保存证明命题、完整论证和依赖证据。
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Iterable


@dataclass
class ProofPart:
    part_id: int
    statement: str
    proof: str
    conclusion_id: str = ""
    tool_ids: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)

    @property
    def final_text(self) -> str:
        statement = self.statement.strip()
        proof = self.proof.strip()
        if statement and proof:
            return f"命题：{statement}\n证明：{proof}"
        return proof or statement

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["content"] = self.final_text
        return payload


def proof_parts_from_conclusions(conclusions: Iterable[dict[str, Any]]) -> list[ProofPart]:
    parts: list[ProofPart] = []
    for index, conclusion in enumerate(conclusions, start=1):
        if not isinstance(conclusion, dict):
            continue
        try:
            part_id = int(conclusion.get("part_id") or index)
        except (TypeError, ValueError):
            part_id = index
        statement = str(conclusion.get("statement") or "").strip()
        proof = str(conclusion.get("proof") or conclusion.get("content") or "").strip()
        parts.append(
            ProofPart(
                part_id=part_id,
                statement=statement,
                proof=proof,
                conclusion_id=str(conclusion.get("conclusion_id") or "").strip(),
                tool_ids=[str(item) for item in conclusion.get("tool_ids", []) if str(item).strip()],
                depends_on=[str(item) for item in conclusion.get("depends_on", []) if str(item).strip()],
            )
        )
    return parts
