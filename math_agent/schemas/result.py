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
    rule: str = ""
    engine: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_rule(
        cls,
        answer: str,
        *,
        subject: str,
        subfield: str,
        rule: str,
        engine: str,
        summary: str,
        hint: str,
        checks: list[dict[str, Any]] | None = None,
        confidence: float = 1.0,
        metadata: dict[str, Any] | None = None,
    ) -> "StructuredResult":
        return cls(
            final_answer=str(answer),
            subject=subject,
            subfield=subfield,
            method="rule_solver",
            confidence=confidence,
            solution_summary=summary,
            learning_hint=hint,
            checks=checks or [],
            source="rule_agent",
            rule=rule,
            engine=engine,
            metadata=metadata or {},
        )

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
            source="policy_agent",
            metadata=metadata or {},
        )


FinalResult = StructuredResult

__all__ = ["FinalResult", "StructuredResult"]
