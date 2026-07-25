from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class VerificationResult:
    verdict: str
    valid: bool
    issues: List[Dict[str, str]] = field(default_factory=list)
    repair_hint: str = ""

