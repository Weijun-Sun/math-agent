"""Results of hard checks and of the same CodeAgent's verification turn."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


PASS = "PASS"
REPAIR_CODE = "REPAIR_CODE"
REVISE_MODEL = "REVISE_MODEL"
STATUSES = {PASS, REPAIR_CODE, REVISE_MODEL}


@dataclass(slots=True)
class ValidationResult:
    status: str
    is_trustworthy: bool = False
    reason: str = ""
    model_valid: bool = False
    code_valid: bool = False
    result: str = ""
    model_issues: list[str] | None = None
    code_issues: list[str] | None = None
    model_feedback: str = ""
    repair_feedback: str = ""
    validation_summary: str = ""
    remaining_obligations: list[str] | None = None
    checks: list[str] | None = None

    def __post_init__(self) -> None:
        if self.status not in STATUSES:
            raise ValueError(f"invalid check status: {self.status}")
        self.reason = self.reason or self.validation_summary or self.status
        self.validation_summary = self.validation_summary or self.reason
        self.model_issues = list(self.model_issues or [])
        self.code_issues = list(self.code_issues or [])
        self.remaining_obligations = list(self.remaining_obligations or [])
        self.checks = list(self.checks or [])
        if self.status == REPAIR_CODE:
            self.repair_feedback = self.repair_feedback or self.reason
        if self.status == REVISE_MODEL:
            self.model_feedback = self.model_feedback or self.reason
        self.model_valid = self.status != REVISE_MODEL
        self.code_valid = self.status == PASS
        self.is_trustworthy = self.status == PASS and self.is_trustworthy

    @property
    def issues(self) -> list[str]:
        return [*self.model_issues, *self.code_issues]

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "issues": self.issues}
