from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class ProblemResource:
    idx: int = 0
    raw_problem: str = ""
    target: str = ""
    problem_type: List[str] = field(default_factory=list)
    variables: List[str] = field(default_factory=list)
    conditions: List[str] = field(default_factory=list)
    part_count: int = 1
    is_multi_part: bool = False
    answer_format: str = "single"


@dataclass
class CapabilityResource:
    subject: str = "general"
    subfield: str = "general"
    methods: List[str] = field(default_factory=list)
    skills: List[str] = field(default_factory=list)
    tools: List[str] = field(default_factory=list)
    required_evidence: List[str] = field(default_factory=list)
    budgets: Dict[str, int] = field(default_factory=dict)


@dataclass
class SkillResource:
    name: str
    description: str = ""
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolResource:
    name: str
    description: str = ""
    exposure: str = "reasoning"
    domains: List[str] = field(default_factory=list)
    subfields: List[str] = field(default_factory=list)
    operations: List[str] = field(default_factory=list)
    input_schema: Dict[str, Any] = field(default_factory=dict)
    output_type: str = "json_serializable"

