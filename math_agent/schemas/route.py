from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class MethodRoute:
    method: str
    priority: float


@dataclass
class RuleContext:
    applicable_rules: List[Dict[str, str]] = field(default_factory=list)
    forbidden_steps: List[str] = field(default_factory=list)
    reference_files: List[str] = field(default_factory=list)
    reference_text: str = ""


@dataclass
class RouteDecision:
    subject: str
    subfield: str
    methods: List[str] = field(default_factory=list)
    fallback_methods: List[str] = field(default_factory=list)
    rules: List[str] = field(default_factory=list)
    tools: List[str] = field(default_factory=list)
    task_type: str = "compute"
    skill_name: str = ""
    reference_files: List[str] = field(default_factory=list)
    verifier_profile: str = "llm_judge"
    skill_confidence: float = 0.0
    secondary_domains: List[str] = field(default_factory=list)
    skill_review_required: bool = False
    skill_candidates: List[str] = field(default_factory=list)
    skill_routing_method: str = ""
    skill_routing_reason: str = ""
    skill_topic: str = ""
    skill_topic_candidates: List[str] = field(default_factory=list)
    skill_retrieval_candidates: List[str] = field(default_factory=list)
    skill_routing_trace: List[Dict] = field(default_factory=list)
    derived_skill: str = ""
    derived_skill_candidates: List[str] = field(default_factory=list)
    derived_routing_method: str = ""
    derived_routing_reason: str = ""

