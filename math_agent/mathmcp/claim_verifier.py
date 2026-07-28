from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

from ..answering import compiler as answer_compiler
from .evidence_ledger import EvidenceLedger


@dataclass
class ClaimVerifier:
    def verify(self, *, required_evidence: List[str], tool_feedback: List[Dict[str, Any]], claims: List[Dict[str, Any]]) -> Dict[str, Any]:
        ledger = EvidenceLedger(required_evidence=required_evidence, tool_feedback=tool_feedback, claims=claims)
        return ledger.validate()

    def compile_final(
        self,
        *,
        problem: Any = None,
        verified_claims: List[Dict[str, Any]] | None = None,
        route: Any = None,
        parsed: Any = None,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        return answer_compiler.compile(problem=problem, claims=verified_claims or [], route=route, parsed=parsed)
