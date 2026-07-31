"""两个解题算法共享的只读运行摘要结构。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class MathState:
    """从算法权威状态派生的诊断视图，不参与 Workflow 状态迁移。"""

    parsed: dict[str, Any] = field(default_factory=dict)
    routes: list[dict[str, Any]] = field(default_factory=list)
    rules: list[dict[str, Any]] = field(default_factory=list)
    hard_constraints: list[str] = field(default_factory=list)
    active_tools: list[str] = field(default_factory=list)
    capabilities: list[str] = field(default_factory=list)
    loaded_tools: list[str] = field(default_factory=list)
    required_evidence: list[str] = field(default_factory=list)
    verified_facts: list[str] = field(default_factory=list)
    conclusions: list[dict[str, Any]] = field(default_factory=list)
    verified_conclusions: list[dict[str, Any]] = field(default_factory=list)
    failed_conclusions: list[dict[str, Any]] = field(default_factory=list)
    latest_tool_evidence: list[dict[str, Any]] = field(default_factory=list)
    attempts: list[dict[str, Any]] = field(default_factory=list)
    candidate_pool: list[dict[str, Any]] = field(default_factory=list)
    best_observed_candidate: dict[str, Any] | None = None
    verified_solution: dict[str, Any] | None = None
    verification_report: dict[str, Any] = field(default_factory=dict)
    budgets: dict[str, int] = field(default_factory=dict)
    solve_state: dict[str, Any] = field(default_factory=dict)
    policy_action: str = ""
    policy_plan: list[str] = field(default_factory=list)
    policy_current_step: int = 0
    policy_decision_summary: str = ""
    current_strategy: str = ""
    active_hypothesis: str = ""
    failed_strategies: list[dict[str, Any]] = field(default_factory=list)
    counterexamples: list[dict[str, Any]] = field(default_factory=list)
    proof_obligations: list[dict[str, Any]] = field(default_factory=list)
    unresolved_obligations: list[dict[str, Any]] = field(default_factory=list)
    tool_feedback: list[dict[str, Any]] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)


__all__ = ["MathState"]
