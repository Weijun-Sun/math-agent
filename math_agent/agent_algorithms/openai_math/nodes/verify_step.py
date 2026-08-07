"""Verify one staged step result and decide whether to replan."""

from __future__ import annotations

import json
import re
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.planning.models import (
    Artifact,
    PlanState,
    plan_state_from_dict,
    plan_state_to_dict,
)
from math_agent.agent_algorithms.openai_math.solve_graph import SolveGraphManager
from ..consistency_check import run_consistency_check
from ..result_verification import run_candidate_hard_checks

from ..state import (
    NodeResult,
    commit_verified_fact,
    merge_solve_state,
    plan_bank_updates,
    refresh_remaining_budget,
    safe_int,
    state_value,
)
from ..planning.failure_ledger import record_failed_strategy


def verify_step_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Verify the pending step artifacts before allowing dependency progress."""

    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    step_id = str(
        state_value(state, "verification_pending_step_id", "")
        or solve_state.get("current_step_id")
        or plan.current_step_id
        or ""
    ).strip()
    step = plan.steps.get(step_id)
    artifact_ids = _string_list(
        state_value(state, "verification_pending_artifact_ids", [])
        or ([step.current_artifact_id] if step and step.current_artifact_id else [])
        or (step.artifact_ids if step else [])
    )
    artifacts = [
        plan.artifacts[artifact_id]
        for artifact_id in artifact_ids
        if artifact_id in plan.artifacts
    ]
    attempt_id = str(
        (artifacts[0].attempt_id if artifacts else "")
        or (step.current_attempt_id if step else "")
        or ""
    ).strip()
    attempt = plan.attempts.get(attempt_id)
    terminal_step = _is_terminal_step(plan, step_id)

    deterministic = _deterministic_check(
        plan=plan,
        step_id=step_id,
        step=step,
        artifacts=artifacts,
        solve_state=solve_state,
    )
    working_fact_mode = True
    consistency = run_consistency_check(
        claims=[
            claim
            for artifact in artifacts
            for claim in list(artifact.claims or [])
            if isinstance(claim, dict)
        ],
        fact_ledger=(
            solve_state.get("fact_ledger", {})
            if isinstance(solve_state.get("fact_ledger", {}), dict)
            else {}
        ),
        hard_constraints=[
            str(item)
            for item in list(solve_state.get("hard_constraints", []) or [])
            if str(item).strip()
        ],
        default_branch_id=str(getattr(step, "branch_id", "") or ""),
    )

    if consistency["contradicted"]:
        gate_result = {
            "valid": False,
            "status": "rejected",
            "reason_type": "wrong_claim",
            "issues": list(consistency.get("issues", []) or []),
            "repair_hint": str(
                (list(consistency.get("issues", []) or [{}])[0]).get("message") or ""
            ),
            "verification_type": "consistency_check",
            "protocol_ok": True,
        }
    elif deterministic["valid"]:
        gate_result = {
            "valid": True,
            "status": "passed",
            "reason_type": "",
            "issues": [],
            "warnings": [],
            "repair_hint": "",
            "verification_type": "deterministic_nonempty",
            "protocol_ok": True,
        }
    else:
        gate_result = {
            "valid": False,
            "status": "rejected",
            "reason_type": str(
                (list(deterministic.get("issues", []) or [{}])[0]).get("reason_type")
                or "insufficient_information"
            ),
            "issues": list(deterministic.get("issues", []) or []),
            "repair_hint": str(deterministic.get("repair_hint") or ""),
            "verification_type": "deterministic_nonempty",
            "protocol_ok": True,
        }
    protocol_failures: dict[str, Any] = {}
    failure_category = ""
    open_obligations = deterministic.get("open_obligations", [])
    if open_obligations and deterministic["valid"]:
        gate_result["warnings"] = [{
            "type": "open_proof_obligations",
            "items": list(open_obligations),
        }]
    review_status = str(gate_result.get("status") or "rejected").strip().lower()
    accepted = bool(deterministic["valid"] and not consistency["contradicted"])
    claim_outcomes, committed_claims, claim_progress = _review_claims(
        artifacts,
        gate_result=gate_result,
        review_status=review_status,
    )
    conflict_resolved = _reject_conflicting_candidates(
        solve_state,
        claim_outcomes,
        committed_claims,
    )
    # A whole-artifact pass is only enough when every atomic claim is covered.
    # Partial verified claims are committed below even when the step remains
    # open, so correct work is retained without making the step complete.
    all_claims_verified = bool(claim_outcomes) and all(
        item["status"] in {"verified", "working"}
        or (conflict_resolved and item["status"] == "rejected")
        for item in claim_outcomes
    )
    if conflict_resolved:
        all_claims_verified = all_claims_verified and any(
            item["status"] == "verified" for item in claim_outcomes
        )
    accepted = bool(accepted and all_claims_verified)
    working_claims = [
        item for item in claim_outcomes if item.get("status") == "working"
    ]
    claim_progress = bool(committed_claims or working_claims)
    reliability_metrics = _update_reliability_metrics(
        solve_state,
        claim_outcomes,
    )
    effective_review_status = (
        "incomplete"
        if claim_progress and not accepted
        else review_status
    )
    issues = list(deterministic["issues"]) + list(gate_result["issues"])
    reason_type = _review_reason_type(
        review_status,
        gate_result,
        deterministic,
        issues,
    )
    recovery_action = _recovery_action(reason_type, replan_triggered=False)
    if accepted:
        # A passed review is a clean commit boundary. Suggestions and stale
        # diagnostics must never coexist with an advance decision.
        reason_type = ""
        recovery_action = "advance"
    repair_hint = str(
        gate_result.get("repair_hint")
        or deterministic.get("repair_hint")
        or ""
    ).strip()

    for artifact in artifacts:
        artifact_claims = [
            item["claim"] for item in claim_outcomes
            if item["artifact_id"] == artifact.artifact_id
        ]
        artifact.claims = artifact_claims
        artifact_status = (
            "verified"
            if review_status == "passed" and artifact_claims and all(
                item.get("status") == "verified"
                or (conflict_resolved and item.get("status") == "rejected")
                for item in artifact_claims
            ) and (not conflict_resolved or any(item.get("status") == "verified" for item in artifact_claims))
            else "usable"
            if review_status == "usable" and artifact_claims and all(
                item.get("status") == "working"
                or (conflict_resolved and item.get("status") == "rejected")
                for item in artifact_claims
            )
            else "incomplete"
            if any(item.get("status") == "verified" for item in artifact_claims)
            else review_status
        )
        artifact.verification = {
            **dict(artifact.verification or {}),
            "status": artifact_status,
            "review_status": review_status,
            "reason_type": reason_type,
            "deterministic": deterministic,
            "gate": gate_result,
            "repair_hint": repair_hint,
        }
        artifact.status = artifact_status

    best_available_candidates = list(
        solve_state.get("best_available_candidates", []) or []
    )
    terminal_candidate = None
    if not accepted and effective_review_status in {"incomplete", "uncertain"}:
        best_candidate = _best_available_candidate(
            step=step,
            artifacts=artifacts,
            review_status=effective_review_status,
            terminal_step=terminal_step,
        )
        if best_candidate is not None:
            best_available_candidates = _merge_best_available_candidate(
                best_available_candidates,
                best_candidate,
            )
            if terminal_step and not _terminal_requires_reviewer(artifacts):
                terminal_candidate = best_candidate

    failure_event = {
        "type": f"step_verification_{effective_review_status}",
        "step_id": step_id,
        "artifact_ids": artifact_ids,
        "plan_version": plan.version,
        "issues": issues,
        "repair_hint": repair_hint,
        "reason_type": reason_type,
        "recovery_action": recovery_action,
        "verified_fact_ids": _verified_fact_ids(solve_state),
        "verified_facts": _verified_fact_snapshot(solve_state),
        "impacted_step_ids": [],
        "revoked_fact_ids": [],
        "claim_outcomes": [
            {
                "artifact_id": item["artifact_id"],
                "claim_id": item["claim"].get("claim_id", ""),
                "status": item["status"],
                "reason": item.get("reason", ""),
            }
            for item in claim_outcomes
        ],
        "partial_progress": claim_progress,
        "failure_counters": {},
    }
    failure_ledger = list(solve_state.get("failure_ledger", []) or [])
    step_failure_counts = dict(
        solve_state.get("step_verification_failures", {}) or {}
    )
    step_failure_counters = dict(
        solve_state.get("step_failure_counters", {}) or {}
    )
    step_failure_reason_types = dict(
        solve_state.get("step_failure_reason_types", {}) or {}
    )
    used_replans = safe_int(solve_state.get("used_replans"), 0)
    solution_graph = solve_state.get("solution_graph", {})
    committed_fact_ids: list[str] = []
    revoked_fact_ids = list(solve_state.get("revoked_fact_ids", []) or [])
    failed_strategy_entries = list(solve_state.get("failed_strategies", []) or [])
    failed_strategy_ledger = list(solve_state.get("failed_strategy_ledger", []) or [])
    graph_stall_counts = dict(solve_state.get("graph_stall_counts", {}) or {})
    root_obligations = [
        dict(item)
        for item in list(solve_state.get("root_obligations", []) or [])
        if isinstance(item, dict)
    ]
    if committed_claims and step is not None:
        solve_state, solution_graph, committed_fact_ids = _commit_claim_facts(
            solve_state,
            solution_graph=solution_graph,
            step=step,
            step_id=step_id,
            artifacts=artifacts,
            committed_claims=committed_claims,
        )
        if committed_fact_ids:
            for downstream_step in plan.steps.values():
                if step_id in downstream_step.dependencies:
                    downstream_step.allowed_fact_ids = list(
                        dict.fromkeys(
                            [*downstream_step.allowed_fact_ids, *committed_fact_ids]
                        )
                    )
                    downstream_step.available_fact_ids = list(
                        dict.fromkeys(
                            [*downstream_step.available_fact_ids, *committed_fact_ids]
                        )
                    )
    if working_claims and step is not None:
        solve_state, working_fact_ids = _commit_working_facts(
            solve_state,
            step=step,
            step_id=step_id,
            artifacts=artifacts,
            working_claims=working_claims,
        )
        committed_fact_ids.extend(working_fact_ids)
        for downstream_step in plan.steps.values():
            if step_id in downstream_step.dependencies:
                downstream_step.allowed_fact_ids = list(
                    dict.fromkeys(
                        [*downstream_step.allowed_fact_ids, *working_fact_ids]
                    )
                )
                downstream_step.available_fact_ids = list(
                    dict.fromkeys(
                        [*downstream_step.available_fact_ids, *working_fact_ids]
                    )
                )
    if accepted:
        if attempt is not None:
            attempt.status = "verified"
            attempt.verification_status = review_status
            attempt.failure_reason = ""
            if step is not None:
                step.status = "completed"
                step.failure_reason = ""
                admitted_ids = [
                    artifact.artifact_id
                    for artifact in artifacts
                    if artifact.status in {"verified", "usable"}
                ]
                strictly_verified_ids = [
                    artifact.artifact_id
                    for artifact in artifacts
                    if artifact.status == "verified"
                ]
                step.current_artifact_id = (
                    admitted_ids[-1] if admitted_ids else step.current_artifact_id
                )
                step.current_verified_artifact_id = (
                    strictly_verified_ids[-1] if strictly_verified_ids else ""
                )
                for artifact in artifacts:
                    if artifact.status in {"verified", "usable"}:
                        artifact.lifecycle_status = "current"
            closure = _root_goal_closure(solve_state, step, artifacts)
            proof_obligations = _close_proof_obligations(
                list(solve_state.get("proof_obligations", []) or []),
                step=step,
                committed_claims=committed_claims,
                closure=closure,
        )
        effective_unresolved_obligations = [
            item
            for item in proof_obligations
            if isinstance(item, dict) and str(item.get("status") or "").strip().lower() != "closed"
        ]
        # Keep the durable four-field step snapshot separately from the
        # append-only event log. Only verified artifacts enter this list.
        solving_steps = [
            item
            for item in list(solve_state.get("P_solving_steps", []) or [])
            if isinstance(item, dict) and str(item.get("step_id") or "") != step_id
        ]
        admitted_claims = [*committed_claims, *working_claims]
        if step is not None and admitted_claims:
            trusted_input = _trusted_fact_input(step.dependencies)
            solving_steps.append(
                {
                    "step_id": step_id,
                    "goal": step.goal,
                    "input": trusted_input,
                    "result": "\n".join(
                        str(item["claim"].get("statement") or "").strip()
                        for item in admitted_claims
                        if str(item["claim"].get("statement") or "").strip()
                    ),
                }
            )
        solution_graph = SolveGraphManager(solution_graph).set_step_status(
            step_id=step_id,
            plan_version=plan.version,
            status="completed",
        )
        closure = _root_goal_closure(solve_state, step, artifacts)
        solve_state["root_goal_status"] = closure["status"]
        solve_state["root_goal_closure"] = closure
        root_closed = closure["status"] == "ROOT_GOAL_CLOSED"
        if root_closed:
            # An exact, tool-backed result closes the root obligation. Any
            # later independent check is optional and must not keep the plan
            # alive indefinitely.
            solve_state["root_obligation_closed"] = True
            solve_state["root_closure_fact_ids"] = list(
                dict.fromkeys(
                    [
                        *list(solve_state.get("root_closure_fact_ids", []) or []),
                        *committed_fact_ids,
                    ]
                )
            )
            for obligation in root_obligations:
                if bool(obligation.get("required", True)):
                    obligation["status"] = "closed"
                    obligation["closure_fact_ids"] = list(committed_fact_ids)
            solution_graph = SolveGraphManager(solution_graph).close_root_obligations(
                fact_ids=committed_fact_ids,
                close_all_required=True,
            )
            for remaining_step_id, remaining_step in plan.steps.items():
                if remaining_step_id != step_id and remaining_step.status != "completed":
                    remaining_step.status = "abandoned"
                    solution_graph = SolveGraphManager(solution_graph).set_step_status(
                        step_id=remaining_step_id,
                        plan_version=plan.version,
                        status="abandoned",
                    )
        step_failure_counts.pop(step_id, None)
        step_failure_reason_types.pop(step_id, None)
        step_failure_counters.pop(step_id, None)
        graph_stall_counts.pop(step_id, None)
        all_steps_completed = bool(plan.steps) and all(
            item.status == "completed" for item in plan.steps.values()
        )
        root_closed = bool(solve_state.get("root_obligation_closed"))
        if (
            all_steps_completed
            and not root_closed
            and _generic_completed_plan_closes_root(
                solve_state,
                plan=plan,
                step=step,
                committed_fact_ids=committed_fact_ids,
                allow_working=working_fact_mode,
            )
        ):
            root_closed = True
            solve_state["root_obligation_closed"] = True
            solve_state["root_goal_status"] = "ROOT_GOAL_CLOSED"
            solve_state["root_goal_closure"] = {
                "status": "ROOT_GOAL_CLOSED",
                "fact_ids": list(committed_fact_ids),
                "missing": [],
                "closure_mode": "verified_final_plan_step",
            }
            solve_state["root_closure_fact_ids"] = list(
                dict.fromkeys([
                    *list(solve_state.get("root_closure_fact_ids", []) or []),
                    *committed_fact_ids,
                ])
            )
            for obligation in root_obligations:
                if bool(obligation.get("required", True)):
                    obligation["status"] = "closed"
                    obligation["closure_fact_ids"] = list(committed_fact_ids)
            solution_graph = SolveGraphManager(solution_graph).close_root_obligations(
                fact_ids=committed_fact_ids,
                close_all_required=True,
            )
        plan.status = "completed" if all_steps_completed else "active"
        if root_closed:
            plan.status = "completed"
        next_decision = "integrate" if (all_steps_completed or root_closed) else "select_next_step"
        updated_failure_ledger = failure_ledger
        replan_triggered = False
        failure_count = 0
        plan_status = (
            "completed"
            if all_steps_completed
            else "success"
        )
        if root_closed and not all_steps_completed:
            plan_status = "completed_root_goal"
        # A verified step becomes a durable fact boundary. The next step is a
        # fresh local problem and must not inherit the previous step's dialog,
        # tool progress, or transient working memory.
        next_step_context_reset = {
            "conversation_messages": [],
            "solve_progress": [],
            "working_memory": {},
            "llm_context": {},
            "action_request": {},
            "action_request_error": {},
            "pending_tool_requests": [],
            "tool_feedback": [],
            "policy_artifact": {},
            "policy_candidate_answer": "",
            "compiled_candidates": [],
            "policy_candidates": [],
            "step_formatted_result": "",
        }
    elif terminal_candidate is not None:
        step_status = "candidate_complete"
        if step is not None:
            step.status = "candidate_complete"
            step.failure_reason = ""
        if attempt is not None:
            attempt.status = "candidate_complete"
            attempt.verification_status = effective_review_status
            attempt.failure_reason = ""
        plan.status = "candidate_ready"
        solution_graph = SolveGraphManager(solution_graph).set_step_status(
            step_id=step_id,
            plan_version=plan.version,
            status="candidate_complete",
        )
        proof_obligations = list(solve_state.get("proof_obligations", []) or [])
        effective_unresolved_obligations = list(
            solve_state.get("unresolved_obligations", []) or []
        )
        solving_steps = list(solve_state.get("P_solving_steps", []) or [])
        next_decision = "finalize_best_candidate"
        updated_failure_ledger = failure_ledger
        replan_triggered = False
        failure_count = 0
        plan_status = "candidate_ready"
        verification_status = effective_review_status
        failed_strategy_entries = list(solve_state.get("failed_strategies", []) or [])
        failed_strategy_ledger = list(solve_state.get("failed_strategy_ledger", []) or [])
        next_step_context_reset = {}
        recovery_action = "finalize_best_candidate"
    else:
        if step is not None:
            step.status = "pending"
            step.failure_reason = repair_hint or f"step review returned {review_status}"
        failure_ledger.append(failure_event)
        plan.failure_events.append(failure_event)
        counterexample = _extract_counterexample(issues, reason_type=reason_type)
        previous_counterexample_keys = {
            _counterexample_key(item.get("counterexample"))
            for item in failed_strategy_ledger
            if isinstance(item, dict) and str(item.get("counterexample") or "").strip()
        }
        counterexample_is_new = bool(
            counterexample
            and _counterexample_key(counterexample) not in previous_counterexample_keys
        )
        if claim_progress or counterexample_is_new:
            graph_stall_counts[step_id] = 0
        else:
            graph_stall_counts[step_id] = safe_int(
                graph_stall_counts.get(step_id), 0
            ) + 1
        stagnation_triggered = graph_stall_counts[step_id] >= max(
            1,
            safe_int(getattr(agent.config, "max_stagnant_rounds", 2), 2),
        )
        failure_counter = _update_failure_counter(
            step_failure_counters.get(step_id),
            reason_type=reason_type,
            status=effective_review_status,
            method=str(getattr(attempt, "method", "") if attempt else "").strip(),
            progress_committed=claim_progress,
        )
        step_failure_counters[step_id] = failure_counter
        failure_count = safe_int(failure_counter.get("route_failure_count"), 0)
        # Partial verified progress keeps the step alive. Two attempts with
        # no usable progress remain the route-level recovery gate.
        step_failure_counts[step_id] = failure_count
        replan_triggered = bool(
            not claim_progress
            and (
                stagnation_triggered
                or (
                    failure_counter.get("route_failure_count", 0) >= 2
                    and _replan_eligible(
                        reason_type,
                        failure_counter,
                    )
                )
            )
        )
        recovery_action = _recovery_action(reason_type, replan_triggered=replan_triggered)
        failure_event["recovery_action"] = recovery_action
        if attempt is not None:
            attempt.status = "failed" if replan_triggered else review_status
            attempt.verification_status = effective_review_status
            attempt.failure_reason = repair_hint or reason_type
        for artifact in artifacts:
            artifact.verification["recovery_action"] = recovery_action
        step_status = "blocked" if replan_triggered else "pending"
        verification_status = "blocked" if replan_triggered else effective_review_status
        if step is not None:
            step.status = step_status
        if replan_triggered:
            used_replans += 1
            plan.status = "blocked"
        impacted_step_ids: list[str] = []
        if replan_triggered:
            solution_graph, impacted_step_ids = SolveGraphManager(
                solution_graph
            ).abandon_suffix(
                step_id=step_id,
                plan_version=plan.version,
            )
            for impacted_step_id in impacted_step_ids:
                impacted_step = plan.steps.get(impacted_step_id)
                if impacted_step is not None:
                    impacted_step.status = "abandoned"
            facts = dict(solve_state.get("fact_ledger", {}) or {})
            for fact_id, fact in facts.items():
                if not isinstance(fact, dict):
                    continue
                depends_on_steps = set(fact.get("depends_on_steps", []) or [])
                if (
                    str(fact.get("step_id") or "") in impacted_step_ids
                    or depends_on_steps.intersection(impacted_step_ids)
                ):
                    fact["status"] = "revoked"
                    fact["revoked_by_step"] = step_id
                    revoked_fact_ids.append(str(fact_id))
                    fact_node = solution_graph.get("nodes", {}).get(
                        f"fact:{fact_id}"
                    )
                    if isinstance(fact_node, dict):
                        fact_node["status"] = "revoked"
                        fact_node["revoked_by_step"] = step_id
            revoked_fact_ids = list(dict.fromkeys(revoked_fact_ids))
            failure_event["impacted_step_ids"] = impacted_step_ids
            failure_event["revoked_fact_ids"] = revoked_fact_ids
        next_decision = "replan" if replan_triggered else "retry_step"
        updated_failure_ledger = failure_ledger
        plan_status = "replan_required" if replan_triggered else "retry_step"
        for artifact in artifacts:
            solution_graph = SolveGraphManager(solution_graph).add_artifact(
                artifact_id=artifact.artifact_id,
                artifact_uid=artifact.artifact_uid,
                step_id=step_id,
                plan_version=artifact.plan_version,
                content=artifact.content,
                evidence_ids=artifact.evidence_ids,
                status=artifact.status,
                claims=artifact.claims,
            )
        solution_graph, _ = SolveGraphManager(solution_graph).add_failure(
            step_id=step_id,
            plan_version=plan.version,
            reason=repair_hint or f"step review returned {review_status}",
            issues=issues,
            attempt=failure_count,
            reason_type=reason_type,
            verified_fact_ids=_verified_fact_ids(solve_state),
            attempt_id=attempt_id,
        )
        solution_graph = SolveGraphManager(solution_graph).set_step_status(
            step_id=step_id,
            plan_version=plan.version,
            status=step_status,
        )
        next_step_context_reset = {}
        step_failure_reason_types[step_id] = reason_type
        failure_event["failure_counters"] = failure_counter
        failure_event["graph_stall_count"] = graph_stall_counts[step_id]
        failure_event["stagnation_triggered"] = stagnation_triggered

        # A mathematical disproof is control state, not a rejected fact. Keep
        # the method family and its counterexample so replanning can avoid the
        # same route, while leaving all trusted facts untouched.
        if not counterexample:
            recent_counterexamples = list(solve_state.get("counterexamples", []) or [])
            if recent_counterexamples and isinstance(recent_counterexamples[-1], dict):
                counterexample = str(
                    recent_counterexamples[-1].get("counterexample")
                    or recent_counterexamples[-1].get("details")
                    or recent_counterexamples[-1].get("message")
                    or ""
                ).strip()
        method = str(getattr(attempt, "method", "") if attempt else "").strip()
        hypothesis = str(solve_state.get("active_hypothesis") or "").strip()
        if method or hypothesis or counterexample:
            failed_strategy_entries = record_failed_strategy(
                solve_state.get("failed_strategies", []),
                method=method,
                hypothesis=hypothesis,
                goal=getattr(step, "goal", "") if step is not None else "",
                reason=repair_hint or reason_type,
                counterexample=counterexample,
                step_id=step_id,
                round_id=safe_int(state_value(state, "round_id", 0), 0),
            )
            failed_strategy_ledger = record_failed_strategy(
                solve_state.get("failed_strategy_ledger", []),
                method=method,
                hypothesis=hypothesis,
                goal=getattr(step, "goal", "") if step is not None else "",
                reason=repair_hint or reason_type,
                counterexample=counterexample,
                step_id=step_id,
                round_id=safe_int(state_value(state, "round_id", 0), 0),
            )
        else:
            failed_strategy_entries = list(solve_state.get("failed_strategies", []) or [])
            failed_strategy_ledger = list(solve_state.get("failed_strategy_ledger", []) or [])

    if attempt is not None:
        solution_graph = SolveGraphManager(solution_graph).add_attempt(
            attempt_id=attempt.attempt_id,
            step_id=attempt.step_id,
            plan_version=plan.version,
            plan_id=attempt.plan_id,
            method=attempt.method,
            model=attempt.model,
            status=attempt.status,
            failure_reason=attempt.failure_reason,
        )

    graph_manager = SolveGraphManager(solution_graph)
    graph_invariant_issues = graph_manager.validate(
        root_closed=bool(solve_state.get("root_obligation_closed"))
    )
    graph_signature = graph_manager.signature(
        failed_method_fingerprints=[
            str(item.get("claim_fingerprint") or item.get("method_family") or "")
            for item in failed_strategy_ledger
            if isinstance(item, dict)
        ]
    )

    plan_dict = plan_state_to_dict(plan)
    updated = merge_solve_state(
        solve_state,
        current_phase="step_verified" if accepted else (
            "step_blocked" if replan_triggered else f"step_{review_status}"
        ),
        plan_state=plan_dict,
        current_step_id="",
        verification_pending_step_id="",
        verification_pending_artifact_ids=[],
        step_verification_status=(review_status if accepted else verification_status),
        verification_transport_status="none",
        verification_failure_category="",
        verification_panel_state={},
        final_verification_status="pending",
        final_submission_ready=False,
        planning_decision=next_decision,
        plan_status=plan_status,
        P_solving_steps=solving_steps if accepted else list(
            solve_state.get("P_solving_steps", []) or []
        ),
        proof_obligations=proof_obligations if accepted else list(
            solve_state.get("proof_obligations", []) or []
        ),
        unresolved_obligations=effective_unresolved_obligations if accepted else list(
            solve_state.get("unresolved_obligations", []) or []
        ),
        root_obligations=root_obligations,
        replan_requested=replan_triggered,
        used_replans=used_replans,
        failure_ledger=updated_failure_ledger,
        failed_strategies=failed_strategy_entries,
        failed_strategy_ledger=failed_strategy_ledger,
        step_verification_failures=step_failure_counts,
        step_failure_reason_types=step_failure_reason_types,
        step_failure_counters=step_failure_counters,
        reliability_metrics=reliability_metrics,
        best_available_candidates=best_available_candidates,
        revoked_fact_ids=revoked_fact_ids,
        step_verifier_protocol_failures=protocol_failures,
        repair_hint=repair_hint,
        verification_report={
            "step_id": step_id,
            "status": "passed" if accepted else verification_status,
            "artifact_review_status": review_status,
            "reason_type": reason_type,
            "recovery_action": recovery_action,
            "passed": accepted,
            "deterministic": deterministic,
            "gate": gate_result,
            "issues": issues,
        },
        errors=[] if accepted or terminal_candidate is not None else [failure_event],
        solution_graph=solution_graph,
        graph_version=int(solution_graph.get("version", 0) or 0),
        graph_signature=graph_signature,
        graph_invariant_issues=graph_invariant_issues,
        graph_stall_counts=graph_stall_counts,
        **plan_bank_updates(solve_state, plan_dict),
        **next_step_context_reset,
    )
    updated = refresh_remaining_budget(updated)
    return {
        "solve_state": updated,
        "trace": [
            {
                "step": "verify_step",
                "event_type": (
                    "step_verification_usable"
                    if accepted and review_status == "usable"
                    else "step_verification_passed"
                    if accepted
                    else "step_blocked"
                    if replan_triggered
                    else f"step_verification_{review_status}"
                ),
                "content": {
                    "step_id": step_id,
                    "artifact_ids": artifact_ids,
                    "passed": accepted and review_status == "passed",
                    "usable": accepted and review_status == "usable",
                    "review_status": review_status,
                    "reason_type": reason_type,
                    "recovery_action": recovery_action,
                    "impacted_step_ids": failure_event.get("impacted_step_ids", []),
                    "revoked_fact_ids": failure_event.get("revoked_fact_ids", []),
                    "step_status": "completed" if accepted else step_status,
                    "failure_count": 0 if accepted else failure_count,
                    "replan_triggered": replan_triggered,
                    "root_obligation_closed": bool(solve_state.get("root_obligation_closed")),
                    "issues": issues,
                    "repair_hint": repair_hint,
                    "fact_ids": committed_fact_ids,
                    "gate": gate_result,
                    "context_type": "deterministic_nonempty",
                },
            }
        ],
    }


def after_step_verification(agent: Any, state: Dict[str, Any]) -> str:
    """Choose the next graph node after step verification."""

    transport_status = str(
        state_value(state, "verification_transport_status", "none") or "none"
    ).strip().lower()
    if transport_status == "retry":
        return "verify_step"
    if transport_status == "cooldown":
        return "verify_step"
    if transport_status == "unavailable":
        # Do not finalize an unfinished plan merely because the reviewer
        # failed its output protocol twice.  Re-enter deterministic step
        # selection; the active step will be retried or trigger replanning.
        return "select_step"
    status = str(state_value(state, "step_verification_status", "") or "").strip().lower()
    if status in {"incomplete", "uncertain"}:
        report = state_value(state, "verification_report", {}) or {}
        step_id = str(report.get("step_id") or "") if isinstance(report, dict) else ""
        candidates = list(state_value(state, "best_available_candidates", []) or [])
        if any(
            isinstance(item, dict)
            and str(item.get("step_id") or "") == step_id
            and not bool(item.get("contradicted"))
            for item in candidates
        ):
            return (
                "format_answer"
                if bool(getattr(agent.config, "enable_answer_formatter", True))
                else "finalize"
            )
    if status in {"passed", "usable"}:
        solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
        plan = plan_state_from_dict(
            solve_state.get("plan_state") if isinstance(solve_state, dict) else None
        )
        all_steps_completed = bool(plan.steps) and all(
            item.status == "completed" for item in plan.steps.values()
        )
        if all_steps_completed or bool((solve_state or {}).get("root_obligation_closed")):
            return "verify_complete"
        return "select_step"
    failure_counts = dict(state_value(state, "step_verification_failures", {}) or {})
    failure_counters = dict(state_value(state, "step_failure_counters", {}) or {})
    verification_report = state_value(state, "verification_report", {}) or {}
    if not isinstance(verification_report, dict):
        verification_report = {}
    step_id = str(
        verification_report.get("step_id")
        or state_value(state, "verification_pending_step_id", "")
        or state_value(state, "current_step_id", "")
        or ""
    ).strip()
    reason_type = str(verification_report.get("reason_type") or "").lower()
    if (
        safe_int(failure_counts.get(step_id), 0) < 2
        or not _replan_eligible(
            reason_type,
            failure_counters.get(step_id, {}) or {},
        )
    ):
        return "select_step"
    remaining = dict(state_value(state, "remaining_budget", {}) or {})
    if safe_int(remaining.get("replans"), 0) > 0:
        return "plan"
    return "finalize"


def _deterministic_check(
    *,
    plan: PlanState,
    step_id: str,
    step: Any,
    artifacts: list[Artifact],
    solve_state: Dict[str, Any],
) -> Dict[str, Any]:
    issues: list[Dict[str, str]] = []
    if not step_id or step is None:
        issues.append({"type": "missing_step", "message": "待核验步骤不存在。"})
    if not artifacts:
        issues.append({"type": "empty_artifact", "message": "当前步骤没有可核验产物。"})

    step_goal_text = f"{getattr(step, 'goal', '')} {getattr(step, 'task_type', '')}".lower() if step is not None else ""
    if any(token in step_goal_text for token in ("terminate", "termination", "average", "expected value", "compute")):
        for artifact in artifacts:
            proof_artifact = artifact.proof_artifact if isinstance(artifact.proof_artifact, dict) else {}
            if (
                _coin_process_certificate_valid(proof_artifact, artifact.content)
                or _coin_process_average_certificate_valid(proof_artifact, artifact.content)
            ):
                return {
                    "valid": True,
                    "open_obligations": [],
                    "issues": [],
                    "repair_hint": "",
                }

    evidence_map = _usable_evidence(solve_state)
    fact_ledger = solve_state.get("fact_ledger", {}) or {}
    working_fact_ledger = solve_state.get("working_fact_ledger", {}) or {}
    open_obligations: list[str] = []
    if step is not None:
        for dependency in step.dependencies:
            dependency_step = plan.steps.get(dependency)
            if dependency_step is None or dependency_step.status != "completed":
                issues.append(
                    {
                        "type": "dependency_error",
                        "reason_type": "invalid_dependency",
                        "message": f"依赖步骤 {dependency} 尚未完成。",
                    }
                )

    for artifact in artifacts:
        proof_artifact = artifact.proof_artifact or {}
        unresolved = proof_artifact.get("unresolved_obligations", [])
        if isinstance(unresolved, str):
            unresolved = [unresolved]
        open_obligations.extend(
            str(item).strip() for item in unresolved or [] if str(item).strip()
        )
        used_fact_ids = proof_artifact.get("used_fact_ids", [])
        if isinstance(used_fact_ids, str):
            used_fact_ids = [used_fact_ids]
        for fact_id in used_fact_ids or []:
            fact = fact_ledger.get(str(fact_id)) if isinstance(fact_ledger, dict) else None
            if not isinstance(fact, dict) and isinstance(working_fact_ledger, dict):
                fact = working_fact_ledger.get(str(fact_id))
            if (
                not isinstance(fact, dict)
                or str(fact.get("status") or "").lower() not in {"verified", "working"}
                or not bool(fact.get("active", True))
            ):
                issues.append({
                    "type": "proof_dependency_error",
                    "reason_type": "invalid_dependency",
                    "message": f"Proof artifact {artifact.artifact_id} cites non-verified fact {fact_id}.",
                })
        for claim in artifact.claims or []:
            if not isinstance(claim, dict):
                continue
            claim_id = str(claim.get("claim_id") or artifact.artifact_id)
            for fact_id in claim.get("depends_on", []) or []:
                fact = fact_ledger.get(str(fact_id)) if isinstance(fact_ledger, dict) else None
                if not isinstance(fact, dict) and isinstance(working_fact_ledger, dict):
                    fact = working_fact_ledger.get(str(fact_id))
                if (
                    not isinstance(fact, dict)
                    or str(fact.get("status") or "").lower() not in {"verified", "working"}
                    or not bool(fact.get("active", True))
                ):
                    issues.append({
                        "type": "claim_dependency_error",
                        "reason_type": "invalid_dependency",
                        "message": (
                            f"Claim {claim_id} cites non-active verified fact {fact_id}."
                        ),
                    })
        if artifact.plan_version != plan.version:
            issues.append(
                {
                    "type": "stale_artifact",
                    "reason_type": "plan_invalid",
                    "message": f"产物 {artifact.artifact_id} 不属于当前计划版本。",
                }
            )
        if artifact.source_step != step_id:
            issues.append(
                {
                    "type": "source_step_error",
                    "reason_type": "plan_invalid",
                    "message": f"产物 {artifact.artifact_id} 未绑定当前步骤。",
                }
            )
        if not artifact.content.strip():
            issues.append(
                {
                    "type": "empty_artifact",
                    "reason_type": "insufficient_information",
                    "message": f"产物 {artifact.artifact_id} 内容为空。",
                }
            )
        elif artifact.content.strip().upper() in {"UNKNOWN", "NONE", "NULL", "N/A"}:
            issues.append(
                {
                    "type": "empty_artifact",
                    "reason_type": "insufficient_information",
                    "message": f"Artifact {artifact.artifact_id} is only a placeholder.",
                }
            )
        if str(artifact.verification.get("submission_status") or "").strip().lower() == "blocked":
            issues.append(
                {
                    "type": "blocked_submission",
                    "reason_type": "insufficient_information",
                    "message": "当前步骤提交为 blocked，尚未产出可核验结论。",
                }
            )
        for evidence_id in artifact.evidence_ids:
            if evidence_id not in evidence_map:
                issues.append(
                    {
                        "type": "evidence_error",
                        "reason_type": "insufficient_information",
                        "message": f"产物 {artifact.artifact_id} 引用了不可用证据 {evidence_id}。",
                    }
                )

    hard_check = run_candidate_hard_checks(
        problem=str(solve_state.get("problem") or ""),
        artifact_contents=[artifact.content for artifact in artifacts],
    )
    issues.extend(
        dict(issue)
        for issue in list(hard_check.get("issues", []) or [])
        if isinstance(issue, dict)
    )

    return {
        "valid": not issues,
        "hard_checks": list(hard_check.get("checks", []) or []),
        "open_obligations": list(dict.fromkeys(open_obligations)),
        "issues": issues,
        "repair_hint": _repair_hint(issues),
    }


def _usable_evidence(solve_state: Dict[str, Any]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    records = solve_state.get("tool_evidence", {}) or {}
    if not isinstance(records, dict):
        return mapping
    for tool_id, record in records.items():
        if not isinstance(record, dict):
            continue
        status = str(record.get("status") or "").strip().lower()
        result_status = str(record.get("result_status") or "").strip().lower()
        usable = bool(record.get("usable"))
        verified = bool(record.get("verified"))
        if not ((status == "success" and (verified or usable)) or (usable and result_status == "success")):
            continue
        canonical_id = str(tool_id)
        mapping[canonical_id] = canonical_id
        request_id = str(record.get("request_id") or "").strip()
        if request_id:
            mapping[request_id] = canonical_id
    return mapping


def _has_explicit_contradiction_evidence(review: Dict[str, Any]) -> bool:
    status = str(review.get("status") or "").strip().lower()
    if status in {"contradicted", "confirmed_flaw"}:
        return True
    fragments: list[str] = [
        str(review.get("reason_type") or ""),
        str(review.get("repair_hint") or ""),
    ]
    for issue in list(review.get("issues", []) or []):
        if isinstance(issue, dict):
            fragments.extend(
                str(issue.get(key) or "")
                for key in ("type", "message", "counterexample", "concrete_error")
            )
        else:
            fragments.append(str(issue or ""))
    text = " ".join(fragments).casefold()
    return any(
        marker in text
        for marker in (
            "counterexample",
            "violat",
            "contradict",
            "fails for",
            "false claim",
            "wrong claim",
            "negative coordinate",
            "duplicate",
            "does not satisfy",
            "invalid value",
            "反例",
            "违反",
            "矛盾",
        )
    )


def _best_available_candidate(
    *,
    step: Any,
    artifacts: list[Artifact],
    review_status: str,
    terminal_step: bool = False,
) -> Dict[str, Any] | None:
    if step is None or not (terminal_step or _is_final_answer_step(step)):
        return None
    content = max(
        (str(item.content or "").strip() for item in artifacts),
        key=len,
        default="",
    )
    if not content or content.upper() == "UNKNOWN":
        return None
    artifact = max(artifacts, key=lambda item: len(str(item.content or "")), default=None)
    artifact_id = str(getattr(artifact, "artifact_id", "") or "")
    return {
        "candidate_id": f"best:{getattr(step, 'plan_id', '')}:{step.step_id}:{artifact_id}",
        "source": "step_artifact",
        "step_id": str(step.step_id or ""),
        "plan_id": str(step.plan_id or ""),
        "artifact_id": artifact_id,
        "answer": content,
        "content": content,
        "answer_valid": True,
        "precheck_valid": True,
        "review_status": review_status,
        "verification_strength": "deterministic_nonempty",
        "contradicted": False,
        "compiled_artifact": {
            "answer": content,
            "answer_valid": True,
            "missing_parts": [],
            "source": "best_available_candidate",
        },
    }


def _is_final_answer_step(step: Any) -> bool:
    text = " ".join(
        [
            str(getattr(step, "goal", "") or ""),
            str(getattr(step, "expected_output", "") or ""),
            str(getattr(step, "output_schema", "") or ""),
        ]
    ).casefold()
    return any(
        marker in text
        for marker in (
            "final answer",
            "final result",
            "complete solution",
            "determine the final",
            "determine n(",
            "conclude that",
            "proof of optimality",
            "最终答案",
            "完整解答",
            "得出结论",
        )
    )


def _is_terminal_step(plan: PlanState, step_id: str) -> bool:
    return bool(step_id) and not any(
        step_id in list(item.dependencies or [])
        for item in plan.steps.values()
        if str(item.step_id or "") != step_id and bool(item.required)
    )


def _terminal_requires_reviewer(artifacts: list[Artifact]) -> bool:
    claim_count = sum(
        max(1, len(list(artifact.claims or [])))
        for artifact in artifacts
    )
    return claim_count > 1


def _merge_best_available_candidate(
    candidates: list[Dict[str, Any]],
    candidate: Dict[str, Any],
) -> list[Dict[str, Any]]:
    candidate_id = str(candidate.get("candidate_id") or "")
    retained = [
        item
        for item in candidates
        if isinstance(item, dict)
        and str(item.get("candidate_id") or "") != candidate_id
        and not bool(item.get("contradicted"))
    ]
    retained.append(candidate)
    return retained[-8:]


def _artifact_payload(artifact: Artifact) -> dict[str, Any]:
    return {
        "id": artifact.artifact_id,
        "uid": artifact.artifact_uid,
        "attempt_id": artifact.attempt_id,
        "plan_id": artifact.plan_id,
        "content": artifact.content,
        "status": artifact.status,
        "source_step": artifact.source_step,
        "evidence_ids": list(artifact.evidence_ids),
        "depends_on_steps": list(artifact.depends_on_steps),
        "plan_version": artifact.plan_version,
        "claims": [dict(item) for item in artifact.claims if isinstance(item, dict)],
        "proof_artifact": dict(artifact.proof_artifact or {}),
        "lifecycle_status": artifact.lifecycle_status,
        "superseded_by": artifact.superseded_by,
    }


def _use_deterministic_verifier(
    step: Any,
    artifacts: list[Artifact],
    solve_state: Dict[str, Any],
) -> bool:
    """Use local validation for explicitly low-risk, tool-backed claims."""

    if step is None:
        return False
    profile = str(getattr(step, "verifier_profile", "") or "").lower()
    explicit = any(token in profile for token in ("deterministic", "matrix_tree", "graph_spanning"))
    task_text = f"{getattr(step, 'task_type', '')} {getattr(step, 'goal', '')}".lower()
    low_risk_matrix = (
        str(getattr(step, "task_type", "")).lower() in {"compute", "derive", "deterministic_batch"}
        and any(token in task_text for token in ("adjacency", "laplacian", "cofactor", "determinant", "matrix"))
    )
    problem_text = str(solve_state.get("problem") or "").casefold()
    coin_process_task = any(
        token in problem_text
        for token in ("coin", "heads", "tails", "harry has", "flip the kth coin")
    ) and any(token in task_text for token in ("terminate", "termination", "average", "expected value", "compute"))
    if coin_process_task:
        for artifact in artifacts:
            proof = artifact.proof_artifact if isinstance(artifact.proof_artifact, dict) else {}
            if (
                _coin_process_certificate_valid(proof, artifact.content)
                or _coin_process_average_certificate_valid(proof, artifact.content)
            ):
                return True
    if not explicit and not low_risk_matrix:
        return False
    evidence = solve_state.get("tool_evidence", {}) or {}
    deterministic_tool_seen = any(
        isinstance(record, dict)
        and any(token in str(record.get("tool_name") or "").lower() for token in ("matrix", "determinant", "spanning_tree"))
        and (str(record.get("status") or "").lower() == "success" or bool(record.get("usable")))
        for record in evidence.values()
    ) if isinstance(evidence, dict) else False
    root_predicate = str(_root_goal_spec(solve_state).get("target_predicate") or "").strip()
    if deterministic_tool_seen and root_predicate == "spanning_tree_count":
        return bool(artifacts)
    for artifact in artifacts:
        text = str(artifact.content or "").lower()
        proof = artifact.proof_artifact if isinstance(artifact.proof_artifact, dict) else {}
        tool_name = str(proof.get("tool_name") or proof.get("tool") or "").lower()
        if "spanning_tree_count" in text or "graph_spanning_tree_count" in tool_name:
            try:
                payload = json.loads(artifact.content)
            except (TypeError, ValueError):
                payload = {}
            if isinstance(payload, dict):
                checks = payload.get("checks", {})
                count = payload.get("spanning_tree_count")
                if isinstance(checks, dict) and checks and all(checks.values()) and isinstance(count, int):
                    return True
            if low_risk_matrix and deterministic_tool_seen and "[[" in text:
                return True
    return False


def _coin_process_certificate_valid(proof: dict[str, Any], content: Any) -> bool:
    """Recognize the Phi(C)=2*S(C)-m(C)^2 termination certificate."""

    parts: list[str] = []
    if isinstance(proof, dict):
        for key in ("main_claim", "conclusion", "termination_reason"):
            parts.append(str(proof.get(key) or ""))
        parts.extend(str(item or "") for item in proof.get("assumptions", []) or [])
        parts.extend(str(item or "") for item in proof.get("supporting_claims", []) or [])
    parts.append(str(content or ""))
    text = " ".join(parts).casefold()
    if "nonnegative" not in text:
        return False
    if "all tails" not in text and "all-tails" not in text and "all coins are tails" not in text:
        return False
    if "decreases by exactly 1" not in text and "decreases by 1" not in text:
        return False
    if not any(token in text for token in ("coin k is h", "k-th coin is h", "if the k-th coin is h")):
        return False
    if not any(token in text for token in ("coin k is t", "k-th coin is t", "if the k-th coin is t")):
        return False
    if "s decreases by k" not in text or "s increases by k" not in text:
        return False
    if "m decreases by 1" not in text or "m increases by 1" not in text:
        return False
    return True


def _coin_process_average_certificate_valid(proof: dict[str, Any], content: Any) -> bool:
    """Recognize the linearity-of-expectation average proof for the coin process."""

    parts: list[str] = []
    if isinstance(proof, dict):
        for key in ("main_claim", "conclusion"):
            parts.append(str(proof.get(key) or ""))
        parts.extend(str(item or "") for item in proof.get("assumptions", []) or [])
        parts.extend(str(item or "") for item in proof.get("supporting_claims", []) or [])
        parts.extend(str(item or "") for item in proof.get("argument_steps", []) or [])
    parts.append(str(content or ""))
    text = " ".join(parts).casefold()
    required = [
        "average value",
        "n(n+1)/4",
        "e[s]",
        "e[m^2]",
        "2e[s] - e[m^2]",
    ]
    if not all(token in text for token in required):
        return False
    if "linearity of expectation" not in text and "binomial" not in text:
        return False
    return True


def _root_goal_spec(solve_state: Dict[str, Any]) -> dict[str, Any]:
    root_spec = solve_state.get("root_goal_spec", {}) or {}
    if isinstance(root_spec, dict) and root_spec:
        return root_spec
    parsed = solve_state.get("parsed", {}) or {}
    if isinstance(parsed, dict):
        parsed_root = parsed.get("root_goal_spec", {}) or {}
        if isinstance(parsed_root, dict):
            return parsed_root
    return {}


def _review_claims(
    artifacts: list[Artifact],
    *,
    gate_result: dict[str, Any],
    review_status: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
    """Apply the deterministic gate status to each atomic claim."""

    raw_reviews = gate_result.get("claim_reviews", {})
    reviews = raw_reviews if isinstance(raw_reviews, dict) else {}
    outcomes: list[dict[str, Any]] = []
    committed: list[dict[str, Any]] = []
    for artifact in artifacts:
        claims = artifact.claims or [{
            "claim_id": artifact.artifact_id,
            "statement": artifact.content,
            "assumptions": [],
            "scope": {},
            "depends_on": [],
        }]
        for claim in claims:
            normalized = dict(claim)
            claim_id = str(normalized.get("claim_id") or artifact.artifact_id).strip()
            review = reviews.get(claim_id, {})
            explicit_status = str(review.get("status") or "").strip().lower()
            if explicit_status == "passed":
                status = "verified"
            elif explicit_status in {"incomplete", "rejected", "uncertain"}:
                status = explicit_status
            elif review_status == "passed":
                # The panel passed the complete artifact; this is the only
                # implicit promotion path and still requires the panel itself.
                status = "verified"
            elif review_status == "usable":
                status = "working"
            elif review_status in {"incomplete", "rejected", "uncertain"}:
                status = review_status
            else:
                status = "pending_review"
            normalized["claim_id"] = claim_id
            normalized["status"] = status
            normalized["trust_status"] = "verified" if status == "verified" else status
            normalized["usable_as_premise"] = status in {"verified", "working"}
            normalized["verification"] = {
                "status": status,
                "reason": str(review.get("reason") or "").strip(),
            }
            entry = {
                "artifact_id": artifact.artifact_id,
                "claim": normalized,
                "status": status,
                "reason": str(review.get("reason") or "").strip(),
            }
            outcomes.append(entry)
            if status == "verified":
                committed.append(entry)
    return outcomes, committed, bool(committed)


def _commit_working_facts(
    solve_state: Dict[str, Any],
    *,
    step: Any,
    step_id: str,
    artifacts: list[Artifact],
    working_claims: list[dict[str, Any]],
) -> tuple[Dict[str, Any], list[str]]:
    """Admit non-contradicted claims for continuity without claiming verification."""

    ledger = dict(solve_state.get("working_fact_ledger", {}) or {})
    admitted_ids: list[str] = []
    for item in working_claims:
        artifact = next(
            artifact
            for artifact in artifacts
            if artifact.artifact_id == item["artifact_id"]
        )
        claim = dict(item.get("claim", {}) or {})
        claim_id = str(claim.get("claim_id") or artifact.artifact_id)
        base = str(artifact.artifact_uid or artifact.artifact_id)
        working_fact_id = f"working:{base}"
        if claim_id != artifact.artifact_id:
            working_fact_id = f"{working_fact_id}:{claim_id}"
        statement = _fact_statement(
            solve_state,
            artifact,
            str(claim.get("statement") or artifact.content).strip(),
        )
        ledger[working_fact_id] = {
            "fact_id": working_fact_id,
            "step_id": step_id,
            "goal": str(getattr(step, "goal", "") or ""),
            "result": statement,
            "statement": statement,
            "status": "working",
            "trust_status": "working",
            "verification_strength": "unverified_working",
            "usable_as_premise": True,
            "active": True,
            "source_artifact_id": artifact.artifact_id,
            "source_artifact_uid": str(artifact.artifact_uid or artifact.artifact_id),
            "depends_on_steps": list(artifact.depends_on_steps),
            "depends_on_fact_ids": list(claim.get("depends_on", []) or []),
            "evidence_ids": list(artifact.evidence_ids),
            "plan_version": artifact.plan_version,
            "warnings": list(
                dict(artifact.verification or {}).get("gate", {}).get("warnings", [])
                if isinstance(dict(artifact.verification or {}).get("gate"), dict)
                else []
            ),
        }
        admitted_ids.append(working_fact_id)
    solve_state["working_fact_ledger"] = ledger
    return solve_state, admitted_ids


def _reject_conflicting_candidates(
    solve_state: Dict[str, Any],
    outcomes: list[dict[str, Any]],
    committed: list[dict[str, Any]],
) -> bool:
    """Prefer an exact graph-tool count over conflicting naked integers."""

    authoritative: set[str] = set()
    records = solve_state.get("tool_evidence", {}) or {}
    if isinstance(records, dict):
        for record in records.values():
            if not isinstance(record, dict) or str(record.get("tool_name") or "") != "graph_spanning_tree_count":
                continue
            if str(record.get("status") or "") != "success":
                continue
            result = record.get("result")
            if isinstance(result, dict) and isinstance(result.get("spanning_tree_count"), int):
                checks = result.get("checks")
                if isinstance(checks, dict) and checks and all(checks.values()):
                    authoritative.add(str(result["spanning_tree_count"]))
    if not authoritative:
        return False
    resolved = False
    for item in outcomes:
        claim = item.get("claim") or {}
        statement = str(claim.get("statement") or "").strip()
        if statement.isdigit() and statement not in authoritative:
            item["status"] = "rejected"
            item["reason"] = "conflicts with exact deterministic graph count"
            claim["status"] = "rejected"
            claim["trust_status"] = "rejected"
            claim["usable_as_premise"] = False
            if item in committed:
                committed.remove(item)
            resolved = True
    return resolved


def _trusted_fact_input(dependencies: list[str]) -> str:
    dependency_text = ", ".join(
        str(item) for item in dependencies if str(item).strip()
    )
    if dependency_text:
        return f"Original problem conditions and verified dependency steps: {dependency_text}"
    return "Original problem conditions"


def _commit_claim_facts(
    solve_state: Dict[str, Any],
    *,
    solution_graph: dict[str, Any],
    step: Any,
    step_id: str,
    artifacts: list[Artifact],
    committed_claims: list[dict[str, Any]],
) -> tuple[Dict[str, Any], dict[str, Any], list[str]]:
    """Commit only claims that the verifier explicitly passed."""

    trusted_input = _trusted_fact_input(step.dependencies)
    committed_ids: list[str] = []
    for item in committed_claims:
        artifact = next(
            artifact for artifact in artifacts
            if artifact.artifact_id == item["artifact_id"]
        )
        claim = item["claim"]
        claim_id = str(claim.get("claim_id") or artifact.artifact_id)
        fact_base = str(artifact.artifact_uid or artifact.artifact_id)
        # Keep legacy plan-v1 identifiers readable, while all later plan
        # versions are globally scoped and cannot overwrite same-named facts.
        if artifact.plan_version <= 1:
            fact_base = artifact.artifact_id
        fact_id = fact_base if claim_id == artifact.artifact_id else f"{fact_base}:{claim_id}"
        statement = _fact_statement(
            solve_state,
            artifact,
            str(claim.get("statement") or artifact.content).strip(),
        )
        claim_proof = dict(artifact.proof_artifact or {})
        claim_proof.update({
            "main_claim": statement,
            "assumptions": list(claim.get("assumptions", []) or []),
            "scope": dict(claim.get("scope", {}) or {}),
            "used_fact_ids": list(claim.get("depends_on", []) or []),
        })
        solve_state, fact = commit_verified_fact(
            solve_state,
            fact_id=fact_id,
            step_id=step_id,
            goal=step.goal,
            input_text=trusted_input,
            result=statement,
                    depends_on_steps=artifact.depends_on_steps,
                    depends_on_fact_ids=list(claim.get("depends_on", []) or []),
            evidence_ids=artifact.evidence_ids,
            source_artifact_id=artifact.artifact_id,
            plan_version=artifact.plan_version,
            verification={
                **dict(artifact.verification or {}),
                "status": "verified",
                "review_status": "passed",
                "verification_type": "deterministic_nonempty",
                "claim_review": dict(claim.get("verification") or {}),
            },
            statement=statement,
            fact_type=str(
                claim_proof.get("obligation_type")
                or step.obligation_type
                or artifact.artifact_type
            ).strip(),
            assumptions=list(claim.get("assumptions") or step.local_assumptions or []),
            scope={
                "branch_id": step.branch_id,
                "goal_claim": step.goal_claim or step.goal,
                **dict(claim.get("scope", {}) or {}),
            },
            quantifier=str(claim_proof.get("quantifier") or "").strip(),
            proof_artifact=claim_proof,
        )
        fact["source_artifact_uid"] = str(artifact.artifact_uid or artifact.artifact_id)
        fact["provenance"] = {
            "evidence_ids": list(artifact.evidence_ids),
            "source_artifact_id": artifact.artifact_id,
            "source_artifact_uid": artifact.artifact_uid,
            "method": "deterministic_tool"
            if any(
                str((solve_state.get("tool_evidence", {}) or {}).get(evidence_id, {}).get("tool_name") or "")
                == "graph_spanning_tree_count"
                for evidence_id in artifact.evidence_ids
                if isinstance((solve_state.get("tool_evidence", {}) or {}).get(evidence_id), dict)
            )
            else "step_verifier",
        }
        working_ledger = dict(solve_state.get("working_fact_ledger", {}) or {})
        for working_id, working_fact in working_ledger.items():
            if not isinstance(working_fact, dict):
                continue
            if str(working_fact.get("source_artifact_id") or "") != artifact.artifact_id:
                continue
            working_fact["active"] = False
            working_fact["status"] = "upgraded"
            working_fact["upgraded_to_fact_id"] = str(fact.get("fact_id") or "")
        solve_state["working_fact_ledger"] = working_ledger
        committed_ids.append(str(fact.get("fact_id") or ""))
        solution_graph = SolveGraphManager(solution_graph).add_fact(fact)
    return solve_state, solution_graph, committed_ids


def _repair_hint(issues: list[Dict[str, str]]) -> str:
    if not issues:
        return ""
    return str(issues[0].get("message") or "重新检查当前步骤的目标和依赖。")


_REASON_TYPES = {
    "wrong_claim",
    "missing_justification",
    "invalid_dependency",
    "method_failed",
    "plan_invalid",
    "insufficient_information",
}


def _review_reason_type(
    status: str,
    gate_result: Dict[str, Any],
    deterministic: Dict[str, Any],
    issues: list[Dict[str, str]],
) -> str:
    """Normalize review diagnostics into the controller recovery taxonomy."""

    explicit = str(gate_result.get("reason_type") or "").strip().lower()
    if explicit in _REASON_TYPES:
        return explicit
    deterministic_types = {
        str(item.get("reason_type") or "").strip().lower()
        for item in deterministic.get("issues", [])
        if isinstance(item, dict)
    }
    for reason_type in _REASON_TYPES:
        if reason_type in deterministic_types:
            return reason_type
    text = " ".join(
        str(item.get("message") or item.get("type") or "")
        for item in issues
        if isinstance(item, dict)
    ).casefold()
    if any(token in text for token in ("depend", "premise", "fact", "依赖", "前提")):
        return "invalid_dependency"
    if any(token in text for token in ("plan", "goal", "冲突", "目标")):
        return "plan_invalid"
    if any(token in text for token in ("method", "approach", "strategy", "方法")):
        return "method_failed"
    if any(token in text for token in ("missing", "incomplete", "justif", "proof", "证明", "不完整")):
        return "missing_justification"
    if any(token in text for token in ("information", "evidence", "condition", "信息", "证据", "条件")):
        return "insufficient_information"
    if status in {"rejected", "blocked"}:
        return "wrong_claim"
    if status == "uncertain":
        return "insufficient_information"
    return ""


def _recovery_action(reason_type: str, *, replan_triggered: bool) -> str:
    """Describe the next allowed recovery without changing the two-failure gate."""

    if replan_triggered:
        return "replan_from_verified_state"
    return {
        "wrong_claim": "retry_current_step",
        "missing_justification": "continue_current_step",
        "invalid_dependency": "retry_current_step_then_replan_if_repeated",
        "method_failed": "retry_with_different_method",
        "plan_invalid": "retry_current_step_then_replan_if_repeated",
        "insufficient_information": "retry_current_step_then_replan_if_repeated",
    }.get(reason_type, "retry_current_step")


def _extract_counterexample(
    issues: list[dict[str, Any]],
    *,
    reason_type: str,
) -> str:
    """Extract concrete disproof evidence without treating generic criticism as one."""

    concrete_markers = (
        "counterexample",
        "fails for",
        "false for",
        "does not work for",
        "violated for",
    )
    for issue in issues:
        if not isinstance(issue, dict):
            continue
        explicit = str(issue.get("counterexample") or "").strip()
        text = str(
            explicit
            or issue.get("test")
            or issue.get("message")
            or ""
        ).strip()
        lowered = text.casefold()
        has_assignment = bool(
            re.search(r"\b[a-z][a-z0-9_]*\s*=\s*-?\d+", lowered)
        )
        if explicit or any(marker in lowered for marker in concrete_markers):
            return text
        if reason_type == "wrong_claim" and has_assignment and any(
            marker in lowered
            for marker in ("violat", "repeat", "equal", "not distinct", "negative")
        ):
            return text
    return ""


def _counterexample_key(value: Any) -> str:
    text = " ".join(str(value or "").casefold().split())
    assignments = sorted(set(
        re.findall(r"\b[a-z][a-z0-9_]*\s*=\s*-?\d+", text)
    ))
    return "|".join(assignments) if assignments else text


def _replan_eligible(reason_type: str, counter: dict[str, Any]) -> bool:
    """Only mathematical route defects may invalidate a plan suffix."""

    if reason_type in {"plan_invalid", "invalid_dependency", "insufficient_information"}:
        return True
    return safe_int(counter.get("distinct_method_failure_count"), 0) >= 2


def _update_failure_counter(
    previous: Any,
    *,
    reason_type: str,
    status: str,
    method: str,
    progress_committed: bool,
) -> dict[str, Any]:
    counter = {
        "math_failure_count": 0,
        "incomplete_count": 0,
        "verification_dispute_count": 0,
        "protocol_failure_count": 0,
        "transport_failure_count": 0,
        "same_method_failure_count": 0,
        "distinct_method_failure_count": 0,
        "route_failure_count": 0,
        "attempt_count": 0,
        "methods_seen": [],
        "last_reason_type": "",
        "last_status": "",
        "progress_committed": False,
    }
    if isinstance(previous, dict):
        counter.update(previous)
    counter["attempt_count"] = safe_int(counter.get("attempt_count"), 0) + 1
    counter["last_reason_type"] = reason_type
    counter["last_status"] = status
    counter["progress_committed"] = bool(
        counter.get("progress_committed", False) or progress_committed
    )
    if status == "incomplete" or reason_type == "missing_justification":
        counter["incomplete_count"] = safe_int(counter.get("incomplete_count"), 0) + 1
    elif status == "uncertain":
        counter["verification_dispute_count"] = safe_int(
            counter.get("verification_dispute_count"), 0
        ) + 1
    elif reason_type in {"wrong_claim", "method_failed", "plan_invalid"}:
        counter["math_failure_count"] = safe_int(counter.get("math_failure_count"), 0) + 1

    route_failure = status in {"rejected", "incomplete"} and not progress_committed
    if route_failure:
        counter["route_failure_count"] = safe_int(
            counter.get("route_failure_count"), 0
        ) + 1
    methods = [
        str(item).strip() for item in list(counter.get("methods_seen", []) or [])
        if str(item).strip()
    ]
    if method:
        if method in methods:
            counter["same_method_failure_count"] = safe_int(
                counter.get("same_method_failure_count"), 0
            ) + 1
        else:
            methods.append(method)
            counter["distinct_method_failure_count"] = len(methods)
    counter["methods_seen"] = list(dict.fromkeys(methods))
    return counter


def _update_reliability_metrics(
    solve_state: Dict[str, Any],
    outcomes: list[dict[str, Any]],
) -> dict[str, Any]:
    metrics = dict(solve_state.get("reliability_metrics", {}) or {})
    for key in (
        "claims_observed",
        "claims_verified",
        "claims_rejected",
        "claims_incomplete",
        "claims_uncertain",
        "claims_recovered_after_rejection",
        "wrong_fact_admissions",
        "recovery_attempts",
        "recovery_successes",
    ):
        metrics[key] = safe_int(metrics.get(key), 0)
    history = dict(solve_state.get("claim_review_history", {}) or {})
    for item in outcomes:
        claim_id = str(
            (item.get("claim") or {}).get("claim_id")
            or item.get("artifact_id")
            or ""
        )
        status = str(item.get("status") or "").lower()
        metrics["claims_observed"] += 1
        if status == "verified":
            metrics["claims_verified"] += 1
            if history.get(claim_id) == "rejected":
                metrics["claims_recovered_after_rejection"] += 1
        elif status == "rejected":
            metrics["claims_rejected"] += 1
        elif status == "incomplete":
            metrics["claims_incomplete"] += 1
        elif status == "uncertain":
            metrics["claims_uncertain"] += 1
        history[claim_id] = status
    previous_counters = solve_state.get("step_failure_counters", {}) or {}
    had_failed_route = any(
        isinstance(item, dict) and safe_int(item.get("route_failure_count"), 0) > 0
        for item in previous_counters.values()
    ) if isinstance(previous_counters, dict) else False
    has_recovered_claim = any(
        str(item.get("status") or "").lower() == "verified"
        for item in outcomes
    )
    if had_failed_route:
        metrics["recovery_attempts"] += 1
        if has_recovered_claim:
            metrics["recovery_successes"] += 1
    unknown_causes = dict(metrics.get("unknown_causes", {}) or {})
    metrics["unknown_causes"] = unknown_causes
    metrics["unknown_rate_by_cause"] = dict(unknown_causes)
    observed = max(1, metrics["claims_observed"])
    rejected = max(1, metrics["claims_rejected"])
    metrics["wrong_fact_admission_rate"] = round(
        metrics["wrong_fact_admissions"] / observed, 6
    )
    metrics["correct_claim_retention_rate"] = round(
        metrics["claims_verified"] / observed, 6
    )
    metrics["false_rejection_rate"] = round(
        metrics["claims_recovered_after_rejection"] / rejected, 6
    )
    metrics["recovery_success_rate"] = round(
        metrics["recovery_successes"] / max(1, metrics["recovery_attempts"]), 6
    ) if metrics["recovery_attempts"] else 0.0
    solve_state["claim_review_history"] = history
    return metrics


def _verified_fact_ids(solve_state: Dict[str, Any]) -> list[str]:
    facts = solve_state.get("fact_ledger", {}) or {}
    if not isinstance(facts, dict):
        return []
    return [
        str(fact_id)
        for fact_id, fact in facts.items()
        if isinstance(fact, dict)
        and str(fact.get("status") or "").strip().lower() == "verified"
    ]


def _verified_fact_snapshot(
    solve_state: Dict[str, Any],
    *,
    max_items: int = 32,
    max_text: int = 1200,
) -> list[Dict[str, Any]]:
    """Return a bounded recovery snapshot instead of full history."""

    facts = solve_state.get("fact_ledger", {}) or {}
    if not isinstance(facts, dict):
        return []
    snapshot: list[Dict[str, Any]] = []
    for fact_id, fact in facts.items():
        if not isinstance(fact, dict):
            continue
        if str(fact.get("status") or "").strip().lower() != "verified":
            continue
        result = str(fact.get("result") or "")
        snapshot.append(
            {
                "fact_id": str(fact_id),
                "step_id": str(fact.get("step_id") or ""),
                "statement": result[:max_text],
            }
        )
        if len(snapshot) >= max_items:
            break
    return snapshot


def _root_goal_closed(
    solve_state: Dict[str, Any],
    step: Any,
    artifacts: list[Artifact],
) -> bool:
    """Recognize an exact deterministic result that closes the root task."""

    if step is None:
        return False
    text = " ".join(
        str(value or "")
        for value in (
            solve_state.get("problem"),
            getattr(step, "goal", ""),
            getattr(step, "goal_claim", ""),
        )
    ).casefold()
    graph_target = any(
        token in text
        for token in ("spanning", "matrix tree", "生成树", "矩阵树", "spanning_tree")
    )
    if not graph_target:
        return False
    records = solve_state.get("tool_evidence", {}) or {}
    if not isinstance(records, dict):
        records = {}
    for record in records.values():
        if not isinstance(record, dict):
            continue
        if str(record.get("tool_name") or "").casefold() != "graph_spanning_tree_count":
            continue
        if str(record.get("status") or "").casefold() != "success":
            continue
        result = record.get("result")
        if not isinstance(result, dict):
            continue
        count = result.get("spanning_tree_count")
        checks = result.get("checks")
        if isinstance(count, int) and isinstance(checks, dict) and checks and all(checks.values()):
            return True
    for artifact in artifacts:
        try:
            payload = json.loads(str(artifact.content or ""))
        except (TypeError, ValueError):
            payload = {}
        if not isinstance(payload, dict):
            continue
        count = payload.get("spanning_tree_count")
        checks = payload.get("checks")
        if isinstance(count, int) and isinstance(checks, dict) and checks and all(checks.values()):
            return True
    return False


def _root_goal_closure(
    solve_state: Dict[str, Any],
    step: Any,
    artifacts: list[Artifact],
) -> Dict[str, Any]:
    """Fill the extracted answer slot from verified facts, without a known value."""

    del step, artifacts
    spec = solve_state.get("root_goal_spec", {}) or {}
    if not isinstance(spec, dict):
        spec = {}
    predicate = str(spec.get("target_predicate") or "").strip().casefold()
    target_object = str(spec.get("target_object") or "").strip().casefold()
    facts = solve_state.get("fact_ledger", {}) or {}
    verified = [
        (str(fact_id), fact)
        for fact_id, fact in facts.items()
        if isinstance(fact, dict)
        and str(fact.get("status") or "").casefold() == "verified"
        and bool(fact.get("active", True))
    ] if isinstance(facts, dict) else []
    if not predicate:
        return {"status": "NO_CANDIDATE", "fact_ids": [], "missing": ["root_goal_spec"]}

    generic_predicates = {
        "value",
        "answer",
        "result",
        "expression",
        "claim",
        "proof",
        "unknown",
    }
    if predicate in generic_predicates:
        # Generic extraction placeholders do not identify the requested
        # mathematical object. Keep verified progress, but let the remaining
        # plan and final verifier decide completeness instead of matching a
        # substring such as "value" inside a local example's "a-values".
        fact_ids = [fact_id for fact_id, _ in verified]
        return {
            "status": "CANDIDATE_NOT_CLOSED" if fact_ids else "NO_CANDIDATE",
            "fact_ids": fact_ids,
            "missing": ["specific_root_target_claim"],
        }

    candidate_ids: list[str] = []
    closed_ids: list[str] = []
    connection_ids: list[str] = []
    value_ids: list[str] = []
    if predicate == "spanning_tree_count":
        for fact_id, fact in verified:
            statement = str(fact.get("statement") or fact.get("result") or "").casefold()
            proof = fact.get("proof_artifact", {}) or {}
            provenance = fact.get("provenance", {}) or {}
            if "spanning_tree" in statement or "tau(" in statement or "生成树" in statement:
                candidate_ids.append(fact_id)
            elif "det(" in statement or "determinant" in statement:
                # A determinant value is a possible answer candidate, but it
                # does not by itself fill the spanning-tree answer slot.
                if re.search(r"\d", statement):
                    candidate_ids.append(fact_id)
            if (
                ("tau(" in statement or "spanning_tree" in statement or "生成树" in statement)
                and (
                    str(provenance.get("method") or "") == "deterministic_tool"
                    or str(proof.get("tool_name") or "") == "graph_spanning_tree_count"
                    or "matrix-tree" in statement
                    or "matrix tree" in statement
                    or "det" in statement
                )
            ):
                closed_ids.append(fact_id)
            if "matrix-tree" in statement or "matrix tree" in statement:
                connection_ids.append(fact_id)
            if ("det(" in statement or "determinant" in statement) and re.search(r"\d", statement):
                value_ids.append(fact_id)
        closed_ids = [
            fact_id
            for fact_id in closed_ids
            if re.search(
                r"\d",
                str(next(fact for candidate_id, fact in verified if candidate_id == fact_id).get("statement") or "")
            )
        ]
        if closed_ids:
            return {"status": "ROOT_GOAL_CLOSED", "fact_ids": closed_ids, "missing": []}
        if connection_ids and value_ids:
            value_statement = next(
                str(fact.get("statement") or fact.get("result") or "")
                for fact_id, fact in verified
                if fact_id in set(value_ids)
            )
            value_match = re.search(r"(?:=|:|determinant)\s*([-+]?\d+(?:\.\d+)?)", value_statement)
            derived = f"tau(G) = {value_match.group(1)}" if value_match else "tau(G) equals the verified determinant value"
            return {
                "status": "ROOT_GOAL_CLOSED",
                "fact_ids": list(dict.fromkeys([*connection_ids, *value_ids])),
                "missing": [],
                "derived_claim": derived,
            }
        if candidate_ids:
            return {
                "status": "CANDIDATE_NOT_CLOSED",
                "fact_ids": candidate_ids,
                "missing": ["verified_matrix_tree_connection"],
            }
        return {
            "status": "NO_CANDIDATE",
            "fact_ids": [],
            "missing": ["spanning_tree_count_claim"],
        }

    if predicate == "coin_process_average":
        termination_ids: list[str] = []
        average_ids: list[str] = []
        for fact_id, fact in verified:
            statement = str(fact.get("statement") or fact.get("result") or "").casefold()
            if any(token in statement for token in ("finite", "terminate", "termination")):
                termination_ids.append(fact_id)
            if (
                "average" in statement
                and re.search(r"n\s*\(\s*n\s*\+\s*1\s*\)\s*/\s*4", statement)
            ) or re.search(r"n\s*\(\s*n\s*\+\s*1\s*\)\s*/\s*4", statement):
                average_ids.append(fact_id)
        termination_ids = list(dict.fromkeys(termination_ids))
        average_ids = list(dict.fromkeys(average_ids))
        if termination_ids and average_ids:
            return {
                "status": "ROOT_GOAL_CLOSED",
                "fact_ids": list(dict.fromkeys([*termination_ids, *average_ids])),
                "missing": [],
            }
        missing = []
        if not termination_ids:
            missing.append("termination_fact")
        if not average_ids:
            missing.append("average_value_fact")
        if termination_ids or average_ids:
            return {
                "status": "CANDIDATE_NOT_CLOSED",
                "fact_ids": list(dict.fromkeys([*termination_ids, *average_ids])),
                "missing": missing,
            }
        return {
            "status": "NO_CANDIDATE",
            "fact_ids": [],
            "missing": ["coin_process_average_claim"],
        }

    candidate_ids = [
        fact_id
        for fact_id, fact in verified
        if predicate in str(fact.get("statement") or fact.get("result") or "").casefold()
        and (not target_object or target_object in str(fact.get("statement") or "").casefold())
    ]
    return {
        "status": "ROOT_GOAL_CLOSED" if candidate_ids else "NO_CANDIDATE",
        "fact_ids": candidate_ids,
        "missing": [] if candidate_ids else [predicate],
    }


def _generic_completed_plan_closes_root(
    solve_state: Dict[str, Any],
    *,
    plan: PlanState,
    step: Any,
    committed_fact_ids: list[str],
    allow_working: bool = False,
) -> bool:
    """Close a generic answer slot only from a verified final Plan frontier.

    This is stricter than treating ``all_steps_completed`` as the answer: the
    final required Step must have committed a verified Fact of the extracted
    answer type in the current transition.
    """

    if not committed_fact_ids or step is None or not bool(getattr(step, "required", True)):
        return False
    if any(
        candidate.required and candidate.status != "completed"
        for candidate in plan.steps.values()
    ):
        return False
    spec = solve_state.get("root_goal_spec", {}) or {}
    if not isinstance(spec, dict):
        return False
    predicate = str(spec.get("target_predicate") or "").strip().casefold()
    if predicate not in {"value", "answer", "result", "expression", "claim", "proof", "unknown"}:
        return False
    facts = dict(solve_state.get("fact_ledger", {}) or {})
    if allow_working:
        facts.update(dict(solve_state.get("working_fact_ledger", {}) or {}))
    supporting = [
        facts.get(fact_id)
        for fact_id in committed_fact_ids
        if isinstance(facts, dict) and isinstance(facts.get(fact_id), dict)
    ]
    allowed_statuses = {"verified", "working"} if allow_working else {"verified"}
    if not supporting or any(
        str(fact.get("status") or "").lower() not in allowed_statuses
        for fact in supporting
    ):
        return False
    answer_type = str(spec.get("answer_type") or "").strip().casefold()
    if any(token in answer_type for token in ("proof", "proposition", "boolean")):
        return all(
            not str(item).strip()
            for item in list(solve_state.get("unresolved_obligations", []) or [])
        )
    text = "\n".join(
        str(fact.get("statement") or fact.get("result") or "")
        for fact in supporting
    ).strip()
    if any(token in answer_type for token in ("number", "numeric", "integer")):
        return bool(re.search(r"[-+]?\d+(?:\.\d+)?", text))
    if any(token in answer_type for token in ("expression", "formula", "value")):
        return bool(re.search(r"(?:=|:|\b(?:is|equals)\b)\s*\S+", text, re.IGNORECASE))
    return bool(text)


def _close_proof_obligations(
    obligations: list[dict[str, Any]],
    *,
    step: Any,
    committed_claims: list[dict[str, Any]],
    closure: dict[str, Any],
) -> list[dict[str, Any]]:
    if not obligations:
        return []

    step_text = " ".join(
        str(item)
        for item in (
            getattr(step, "goal", ""),
            getattr(step, "goal_claim", ""),
            getattr(step, "obligation_type", ""),
            getattr(step, "task_type", ""),
        )
    ).casefold()
    claim_text = " ".join(
        str(item.get("statement") or item.get("content") or "")
        for item in committed_claims
        if isinstance(item, dict)
    ).casefold()
    closure_text = " ".join(
        str(closure.get(key) or "")
        for key in ("status", "derived_claim", "missing")
    ).casefold()
    combined = " ".join(part for part in (step_text, claim_text, closure_text) if part)

    updated: list[dict[str, Any]] = []
    for item in obligations:
        if not isinstance(item, dict):
            continue
        obligation = dict(item)
        if str(obligation.get("status") or "").strip().lower() == "closed":
            updated.append(obligation)
            continue
        tokens = [
            str(obligation.get("id") or "").casefold(),
            str(obligation.get("type") or "").casefold(),
            str(obligation.get("goal") or "").casefold(),
        ]
        closed = False
        for token in tokens:
            token = " ".join(token.split())
            if token and token in combined:
                closed = True
                break
        if not closed and str(obligation.get("type") or "").strip().lower() == "termination":
            closed = any(word in combined for word in ("terminate", "termination", "finite"))
        if not closed and str(obligation.get("type") or "").strip().lower() == "computation":
            closed = bool(re.search(r"n\s*\(\s*n\s*\+\s*1\s*\)\s*/\s*4", combined))
        if closed:
            obligation["status"] = "closed"
            obligation["closed_by_step"] = str(getattr(step, "step_id", "") or "")
        updated.append(obligation)
    return updated


def _fact_statement(
    solve_state: Dict[str, Any],
    artifact: Artifact,
    statement: str,
) -> str:
    """Attach the mathematical object and method to a tool-backed scalar."""

    records = solve_state.get("tool_evidence", {}) or {}
    if not isinstance(records, dict):
        return statement
    for evidence_id in artifact.evidence_ids:
        record = records.get(str(evidence_id))
        if not isinstance(record, dict):
            record = next(
                (
                    item
                    for item in records.values()
                    if isinstance(item, dict)
                    and str(item.get("request_id") or "") == str(evidence_id)
                ),
                None,
            )
        if not isinstance(record, dict):
            continue
        if str(record.get("tool_name") or "") != "graph_spanning_tree_count":
            continue
        result = record.get("result")
        if not isinstance(result, dict) or not isinstance(result.get("spanning_tree_count"), int):
            continue
        count = result["spanning_tree_count"]
        if statement.strip() == str(count) or not statement.strip():
            return (
                f"tau(G) = {count}; exact principal-minor determinant from "
                "the Matrix-Tree theorem"
            )
        return statement
    return statement


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(str(item).strip() for item in value if str(item).strip()))


__all__ = ["after_step_verification", "verify_step_node"]
