from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from .resources import CapabilityResource, ProblemResource


@dataclass
class MathMCPState:
    protocol_version: str = "mathmcp/0.1"
    session_id: str = ""
    problem_spec: Dict[str, Any] = field(default_factory=dict)
    route: Dict[str, Any] = field(default_factory=dict)
    active_capabilities: List[str] = field(default_factory=list)
    active_tools: List[str] = field(default_factory=list)
    tool_evidence: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    conclusions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    current_phase: str = "initialize"
    max_tool_calls: int = 0
    used_tool_calls: int = 0
    max_reasoning_rounds: int = 0
    used_reasoning_rounds: int = 0
    max_reroutes: int = 0
    used_reroutes: int = 0
    verification_status: str = "pending"
    remaining_budget: Dict[str, int] = field(default_factory=dict)
    verified_conclusions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    failed_conclusions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    unresolved_conclusions: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def remaining_tool_calls(self) -> int:
        return max(0, self.max_tool_calls - self.used_tool_calls)

    def remaining_reasoning_rounds(self) -> int:
        return max(0, self.max_reasoning_rounds - self.used_reasoning_rounds)

    def remaining_reroutes(self) -> int:
        return max(0, self.max_reroutes - self.used_reroutes)

    def refresh_remaining_budget(self) -> Dict[str, int]:
        self.remaining_budget = {
            "tool_calls": self.remaining_tool_calls(),
            "reasoning_rounds": self.remaining_reasoning_rounds(),
            "reroutes": self.remaining_reroutes(),
        }
        return dict(self.remaining_budget)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "protocol_version": self.protocol_version,
            "session_id": self.session_id,
            "problem_spec": dict(self.problem_spec),
            "route": dict(self.route),
            "active_capabilities": list(self.active_capabilities),
            "active_tools": list(self.active_tools),
            "tool_evidence": dict(self.tool_evidence),
            "conclusions": dict(self.conclusions),
            "current_phase": self.current_phase,
            "max_tool_calls": self.max_tool_calls,
            "used_tool_calls": self.used_tool_calls,
            "max_reasoning_rounds": self.max_reasoning_rounds,
            "used_reasoning_rounds": self.used_reasoning_rounds,
            "max_reroutes": self.max_reroutes,
            "used_reroutes": self.used_reroutes,
            "verification_status": self.verification_status,
            "remaining_budget": dict(self.remaining_budget),
            "verified_conclusions": dict(self.verified_conclusions),
            "failed_conclusions": dict(self.failed_conclusions),
            "unresolved_conclusions": dict(self.unresolved_conclusions),
        }


@dataclass
class ProblemResourceAdapter(ProblemResource):
    pass


@dataclass
class CapabilityResourceAdapter(CapabilityResource):
    pass
