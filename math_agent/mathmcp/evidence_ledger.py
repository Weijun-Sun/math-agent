from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from . import protocol as mathmcp_protocol


@dataclass
class EvidenceLedger:
    required_evidence: List[str] = field(default_factory=list)
    tool_feedback: List[Dict[str, Any]] = field(default_factory=list)
    claims: List[Dict[str, Any]] = field(default_factory=list)

    def append_tool_feedback(self, feedback: Dict[str, Any]) -> None:
        if isinstance(feedback, dict):
            self.tool_feedback.append(feedback)

    def append_claim(self, claim: Dict[str, Any]) -> None:
        if isinstance(claim, dict):
            self.claims.append(claim)

    def validate(self) -> Dict[str, Any]:
        return mathmcp_protocol.evidence_gate(
            route_required_evidence=list(self.required_evidence),
            tool_feedback=list(self.tool_feedback),
            claims=list(self.claims),
        )
