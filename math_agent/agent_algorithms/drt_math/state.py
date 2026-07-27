"""DRT-Math 的 LangGraph 状态契约。"""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class MathGraphState(TypedDict, total=False):
    """DRT-Math 节点间传递的算法专属状态。"""

    raw_problem: str
    idx: Any
    session_id: str
    protocol_version: str
    parsed: dict[str, Any]
    route: dict[str, Any]
    solve_state: dict[str, Any]
    rule_context: dict[str, Any]
    rule_result: dict[str, Any]
    active_tools: list[str]
    capabilities: list[str]
    loaded_tools: list[str]
    required_evidence: list[str]
    verified_facts: Annotated[list[str], operator.add]
    latest_observations: Annotated[list[dict[str, Any]], operator.add]
    claims: Annotated[list[dict[str, Any]], operator.add]
    verified_claims: Annotated[list[dict[str, Any]], operator.add]
    failed_claims: Annotated[list[dict[str, Any]], operator.add]
    budgets: dict[str, int]
    verification_report: dict[str, Any]
    policy_artifact: dict[str, Any]
    action_request: dict[str, Any]
    action_request_error: dict[str, Any]
    policy_action: str
    policy_plan: list[str]
    policy_current_step: int
    policy_decision_summary: str
    policy_candidate_answer: str
    policy_reroute_request: dict[str, Any]
    pending_tool_requests: list[dict[str, Any]]
    executed_tool_request_ids: list[str]
    tool_round_id: int
    fallback_calls_used: int
    fallback_reason_used: bool
    tool_feedback: list[dict[str, Any]]
    compiled_artifact: dict[str, Any]
    round_id: int
    repair_hint: str
    policy_candidates: list[dict[str, Any]]
    compiled_candidates: list[dict[str, Any]]
    scored_candidates: list[dict[str, Any]]
    candidate_pool: Annotated[list[dict[str, Any]], operator.add]
    attempts: Annotated[list[dict[str, Any]], operator.add]
    routes: Annotated[list[dict[str, Any]], operator.add]
    rules: Annotated[list[dict[str, Any]], operator.add]
    errors: Annotated[list[dict[str, Any]], operator.add]
    trace: Annotated[list[dict[str, Any]], operator.add]
    best_observed_candidate: dict[str, Any]
    selected_candidate: dict[str, Any]
    verified_solution: dict[str, Any]
    final_response: str
    structured_result: dict[str, Any]
    done: bool


__all__ = ["MathGraphState"]
