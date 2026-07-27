from __future__ import annotations

from dataclasses import dataclass, field
from typing import List



#表示一个小问
@dataclass
class ProblemPart:
    id: int
    label: str
    target: str
    answer_type: str = "expression"




#表示整道题的结构化题意
@dataclass
class ParsedProblem:
    problem_type: List[str]
    variables: List[str]
    conditions: List[str]
    target: str
    domain: str
    difficulty: str
    possible_methods: List[str]
    parts: List[ProblemPart] = field(default_factory=list)
    part_count: int = 1
    is_multi_part: bool = False
    answer_format: str = "single"


ProblemSpec = ParsedProblem

