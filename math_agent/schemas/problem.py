from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ParsedProblem:
    """一道单问数学题的稳定事实描述。"""

    problem_type: str = "general"
    subfield_candidates: list[str] = field(default_factory=list)
    variables: list[str] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)
    hard_constraints: list[str] = field(default_factory=list)
    target: str = "unknown"
    domain: str = "unknown"
    answer_type: str = "expression"

