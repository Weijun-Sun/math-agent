from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class StructuredResult:
    final_answer: str
    subject: str = "general"
    subfield: str = "general"
    method: str = "unknown"
    confidence: float = 0.0
    solution_summary: str = ""
    learning_hint: str = ""
    checks: list[dict[str, Any]] = field(default_factory=list)
    source: str = "unknown"
    engine: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def llm(
        cls,
        answer: str,
        *,
        subject: str,
        subfield: str = "general",
        confidence: float = 0.0,
        summary: str = "",
        hint: str = "",
        checks: list[dict[str, Any]] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> "StructuredResult":
        return cls(
            final_answer=str(answer),
            subject=subject,
            subfield=subfield,
            method="llm_generate_verify",
            confidence=confidence,
            solution_summary=summary,
            learning_hint=hint,
            checks=checks or [],
            source="reason",
            metadata=metadata or {},
        )


FinalResult = StructuredResult

__all__ = ["FinalResult", "StructuredResult"]
