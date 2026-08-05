from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class RootGoalSpec:
    """Answer slot and closure contract without storing an answer value."""

    target_object: str = ""
    target_predicate: str = ""
    relation: str = "equals"
    value: str = "?"
    answer_type: str = "expression"
    # Entries may be legacy string IDs or structured obligation specs.  The
    # latter keeps proof goals distinct without encoding an answer value.
    required_obligations: list[Any] = field(default_factory=list)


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
    root_goal_spec: RootGoalSpec = field(default_factory=RootGoalSpec)

