from __future__ import annotations

import operator
from dataclasses import dataclass, field
from typing import Any, Annotated, Dict, List, TypedDict

from .problem import ParsedProblem, ProblemPart
from .route import MethodRoute, RouteDecision, RuleContext
from .verification import VerificationResult


@dataclass
class SolveState:
    problem_spec: Dict[str, Any] = field(default_factory=dict)
    subproblems: List[Dict[str, Any]] = field(default_factory=list)
    capabilities: List[str] = field(default_factory=list)
    loaded_tools: List[str] = field(default_factory=list)
    required_evidence: List[str] = field(default_factory=list)
    observations: List[Dict[str, Any]] = field(default_factory=list)
    claims: List[Dict[str, Any]] = field(default_factory=list)
    verified_claims: List[Dict[str, Any]] = field(default_factory=list)
    failed_claims: List[Dict[str, Any]] = field(default_factory=list)
    remaining_budget: Dict[str, int] = field(default_factory=dict)


@dataclass
class MathState:
    raw_problem: str
    parsed: Dict[str, Any] = field(default_factory=dict)
    routes: List[Dict[str, Any]] = field(default_factory=list)
    rules: List[Dict[str, Any]] = field(default_factory=list)
    active_tools: List[str] = field(default_factory=list)
    capabilities: List[str] = field(default_factory=list)
    loaded_tools: List[str] = field(default_factory=list)
    required_evidence: List[str] = field(default_factory=list)
    verified_facts: List[str] = field(default_factory=list)
    claims: List[Dict[str, Any]] = field(default_factory=list)
    verified_claims: List[Dict[str, Any]] = field(default_factory=list)
    failed_claims: List[Dict[str, Any]] = field(default_factory=list)
    latest_observations: List[Dict[str, Any]] = field(default_factory=list)
    attempts: List[Dict[str, Any]] = field(default_factory=list)
    candidate_pool: List[Dict[str, Any]] = field(default_factory=list)
    best_observed_candidate: Dict[str, Any] | None = None
    verified_solution: Dict[str, Any] | None = None
    verification_report: Dict[str, Any] = field(default_factory=dict)
    budgets: Dict[str, int] = field(default_factory=dict)
    solve_state: Dict[str, Any] = field(default_factory=dict)
    policy_action: str = ""
    policy_plan: List[str] = field(default_factory=list)
    policy_current_step: int = 0
    policy_decision_summary: str = ""
    tool_feedback: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[Dict[str, Any]] = field(default_factory=list)
    history: List[Dict[str, Any]] = field(default_factory=list)


class MathGraphState(TypedDict, total=False):
    raw_problem: str
    idx: Any
    parsed: Dict[str, Any]
    route: Dict[str, Any]
    solve_state: Dict[str, Any]
    rule_context: Dict[str, Any]
    rule_result: Dict[str, Any]
    active_tools: List[str]
    capabilities: List[str]
    loaded_tools: List[str]
    required_evidence: List[str]
    verified_facts: Annotated[List[str], operator.add]
    latest_observations: Annotated[List[Dict[str, Any]], operator.add]
    claims: Annotated[List[Dict[str, Any]], operator.add]
    verified_claims: Annotated[List[Dict[str, Any]], operator.add]
    failed_claims: Annotated[List[Dict[str, Any]], operator.add]
    budgets: Dict[str, int]
    verification_report: Dict[str, Any]
    policy_artifact: Dict[str, Any]
    action_request: Dict[str, Any]
    action_request_error: Dict[str, Any]
    policy_action: str
    policy_plan: List[str]
    policy_current_step: int
    policy_decision_summary: str
    policy_candidate_answer: str
    policy_reroute_request: Dict[str, Any]
    pending_tool_requests: List[Dict[str, Any]]
    executed_tool_request_ids: List[str]
    tool_round_id: int
    fallback_calls_used: int
    fallback_reason_used: bool
    tool_feedback: List[Dict[str, Any]]
    compiled_artifact: Dict[str, Any]
    round_id: int
    repair_hint: str
    policy_candidates: List[Dict[str, Any]]
    compiled_candidates: List[Dict[str, Any]]
    scored_candidates: List[Dict[str, Any]]
    candidate_pool: Annotated[List[Dict[str, Any]], operator.add]
    attempts: Annotated[List[Dict[str, Any]], operator.add]
    routes: Annotated[List[Dict[str, Any]], operator.add]
    rules: Annotated[List[Dict[str, Any]], operator.add]
    errors: Annotated[List[Dict[str, Any]], operator.add]
    trace: Annotated[List[Dict[str, Any]], operator.add]
    best_observed_candidate: Dict[str, Any]
    selected_candidate: Dict[str, Any]
    verified_solution: Dict[str, Any]
    final_response: str
    structured_result: Dict[str, Any]
    done: bool

