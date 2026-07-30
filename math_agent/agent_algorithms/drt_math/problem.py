"""DRT-Math 算法专属的多任务题目结构。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ProblemPart:
    id: int
    label: str
    target: str
    answer_type: str = "expression"


@dataclass
class ParsedProblem:
    problem_type: list[str]
    variables: list[str]
    conditions: list[str]
    target: str
    domain: str
    difficulty: str
    possible_methods: list[str]
    parts: list[ProblemPart] = field(default_factory=list)
    part_count: int = 1
    is_multi_part: bool = False
    answer_format: str = "single"


__all__ = ["ParsedProblem", "ProblemPart"]
