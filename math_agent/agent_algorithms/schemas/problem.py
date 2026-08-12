from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class RootGoalSpec:
    """不保存答案值的答案槽位与闭合契约。"""

    target_object: str = ""
    target_predicate: str = ""
    relation: str = "equals"
    value: str = "?"
    answer_type: str = "表达式"
    required_obligations: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class ParsedProblem:
    """一道单问数学题的稳定事实描述。"""

    subject: str = ""
    subfield_candidates: list[str] = field(default_factory=list)
    variables: list[str] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)
    hard_constraints: list[str] = field(default_factory=list)
    problem: str = ""
    target: str = "unknown"
    answer_type: str = "表达式"
    root_goal_spec: RootGoalSpec = field(default_factory=RootGoalSpec)

