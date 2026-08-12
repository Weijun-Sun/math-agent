"""全系统共享数据结构的统一导出入口。"""

from __future__ import annotations

from .problem import ParsedProblem, RootGoalSpec
from .result import FinalResult, StructuredResult
from .route import MethodRoute, RouteDecision, SkillContext
from .state import MathState
from .verification import VerificationResult

__all__ = [
    "FinalResult",
    "MethodRoute",
    "MathState",
    "ParsedProblem",
    "RootGoalSpec",
    "SkillContext",
    "RouteDecision",
    "StructuredResult",
    "VerificationResult",
]
