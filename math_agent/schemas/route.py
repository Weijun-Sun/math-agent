from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class MethodRoute:
    method: str
    priority: float


@dataclass
class RuleContext:
    applicable_rules: List[Dict[str, str]] = field(default_factory=list)
    forbidden_steps: List[str] = field(default_factory=list)


@dataclass
class RouteDecision:
    subject: str
    subfield: str
    difficulty: str
    rule_priority: List[str]
    candidate_count: int
    verifier_enabled: bool
    verifier_profile: str = "llm_judge"
    answer_format: str = "auto"
    part_count: int = 1
    is_multi_part: bool = False
    part_formats: List[str] = field(default_factory=list)
    subroutes: List[MethodRoute] = field(default_factory=list)
    need_tools: List[str] = field(default_factory=list)
    fallback: List[str] = field(default_factory=list)
    subject_candidates: List[Dict[str, Any]] = field(default_factory=list)
    method_candidates: List[str] = field(default_factory=list)
    skills: List[str] = field(default_factory=list)
    knowledge_cards: List[str] = field(default_factory=list)
    verifiers: List[str] = field(default_factory=list)
    budgets: Dict[str, int] = field(default_factory=dict)
    capabilities: List[str] = field(default_factory=list)
    required_evidence: List[str] = field(default_factory=list)

