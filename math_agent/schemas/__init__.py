"""全系统共享数据结构的统一导出入口。"""

from __future__ import annotations

from .problem import ParsedProblem, ProblemPart, ProblemSpec
from .result import FinalResult, StructuredResult
from .route import MethodRoute, RouteDecision, RuleContext
from .state import MathState
from .verification import VerificationResult

__all__ = [
    "FinalResult",
    "MethodRoute",
    "MathState",
    "ParsedProblem",
    "ProblemPart",
    "ProblemSpec",
    "RuleContext",
    "RouteDecision",
    "StructuredResult",
    "VerificationResult",
]
