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
    skills: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class RouteDecision:
    subject: str
    subfield: str
    methods: List[str] = field(default_factory=list)
    fallback_methods: List[str] = field(default_factory=list)
    rules: List[str] = field(default_factory=list)
    tools: List[str] = field(default_factory=list)

