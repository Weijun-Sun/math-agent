# OpenAI-Math 验证节点：对候选答案进行证据门控、评分和校验决策。
from __future__ import annotations

from typing import Any, Dict, List

from math_agent.agent_algorithms.openai_math.constants import CLAIM_TYPES_REQUIRING_EVIDENCE
from ..state import NodeResult


def verify_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    route = agent._route_from_graph_state(state)
    candidates = list(agent._state_value(state, "compiled_candidates", []) or [])
    if not candidates:
        error = {
            "round": int(agent._state_value(state, "round_id", 0) or 0),
            "type": "empty_generation",
            "message": "No candidates generated.",
        }
        return {
            "solve_state": agent._merge_solve_state(
                state.get("solve_state", {}),
                current_phase="verification",
                errors=[error],
            ),
            "trace": [{"step": "verify", "event_type": "verification_failed", "content": error}],
        }

    scored_candidates, scoring_trace = agent._verify_candidates(
        state["raw_problem"],
        candidates,
        state.get("idx", 0),
        route,
    )
    candidate_pool = list(agent._state_value(state, "candidate_pool", []) or []) + scored_candidates
    selected, best_observed = agent._select_candidate_from_pool(candidate_pool, scoring_trace, route)
    selected_policy = selected.get("policy_artifact") if isinstance(selected, dict) else {}
    if not isinstance(selected_policy, dict):
        selected_policy = {}
    best_policy = best_observed.get("policy_artifact") if isinstance(best_observed, dict) else {}
    if not isinstance(best_policy, dict):
        best_policy = {}

    selected_plan = selected_policy.get("plan") if isinstance(selected_policy.get("plan"), list) else []
    best_plan = best_policy.get("plan") if isinstance(best_policy.get("plan"), list) else []
    selected_reroute = selected_policy.get("reroute_request") if isinstance(selected_policy.get("reroute_request"), dict) else {}
    best_reroute = best_policy.get("reroute_request") if isinstance(best_policy.get("reroute_request"), dict) else {}

    policy_action = str(selected_policy.get("action") or best_policy.get("action") or "stop").strip().lower()
    policy_plan = list(selected_plan) if selected_plan else list(best_plan)
    policy_candidate_answer = str(
        (selected_policy.get("candidate_answer") if selected_policy else None)
        or (selected.get("answer", "") if isinstance(selected, dict) else "")
        or ""
    ).strip()
    policy_reroute_request = selected_reroute or best_reroute
    policy_decision_summary = str(selected_policy.get("decision_summary") or best_policy.get("decision_summary") or "").strip()
    policy_current_step = agent._safe_int(selected_policy.get("current_step"), agent._safe_int(best_policy.get("current_step"), 0))
    accepted = [candidate for candidate in scored_candidates if agent._candidate_is_acceptable(candidate, route)]
    repair_hint = ""
    errors: List[Dict[str, Any]] = []
    if not accepted:
        repair_hint = agent._latest_repair_hint(scoring_trace)
        errors.append(
            {
                "round": int(agent._state_value(state, "round_id", 0) or 0),
                "type": "verification_failed",
                "message": "No candidate passed verifier threshold.",
                "repair_hint": repair_hint,
            }
        )
        scoring_trace.append({"step": "verify", "event_type": "verification_failed", "content": errors[-1]})

    deterministic_verifications = [
        event
        for event in scoring_trace
        if event.get("step") == "verify" and event.get("event_type") == "deterministic_verifier"
    ]
    llm_fallback_verifications = [
        event
        for event in scoring_trace
        if event.get("step") == "verify" and event.get("event_type") == "llm_verifier"
        and event.get("content", {}).get("verification_mode") == "llm_fallback"
    ]
    verification_report = {
        "passed": bool(accepted),
        "accepted_count": len(accepted),
        "candidate_count": len(scored_candidates),
        "best_observed_candidate_id": best_observed.get("candidate_id") if best_observed else None,
        "selected_candidate_id": selected.get("candidate_id") if selected else None,
        "verification_policy": "deterministic_first",
        "deterministic_verification_count": len(deterministic_verifications),
        "llm_fallback_verification_count": len(llm_fallback_verifications),
        "llm_fallback_used": bool(llm_fallback_verifications),
        "verifier_profile": route.verifier_profile,
    }
    verified_facts = []
    if selected:
        verified_facts.append(f"selected_answer={selected.get('answer', '')}")
    if best_observed and best_observed is not selected:
        verified_facts.append(f"best_observed_answer={best_observed.get('answer', '')}")

    solve_state = agent._merge_solve_state(
        state.get("solve_state", {}),
        current_phase="verification",
        verification_status="passed" if accepted else "failed",
    )

    claim_entries: List[Dict[str, Any]] = []
    verified_claim_entries: List[Dict[str, Any]] = []
    failed_claim_entries: List[Dict[str, Any]] = []
    selected_is_accepted = bool(selected) and any(candidate.get("candidate_id") == selected.get("candidate_id") for candidate in accepted)
    for candidate in scored_candidates:
        content = candidate.get("policy_artifact", {})
        if not isinstance(content, dict):
            content = candidate.get("content", {})
        if not isinstance(content, dict):
            continue
        tool_feedback = candidate.get("tool_feedback", [])
        candidate_obs_ids: List[str] = []
        candidate_obs_by_request: Dict[str, str] = {}
        for fb_index, fb in enumerate(tool_feedback if isinstance(tool_feedback, list) else [], start=1):
            if not isinstance(fb, dict):
                continue
            status = str(fb.get("status") or "failed").strip().lower()
            observation_source = {
                "type": "tool",
                "name": fb.get("tool_name", ""),
            }
            request_id = str(fb.get("request_id") or fb.get("id") or f"tool_{candidate.get('candidate_id', 0)}_{fb_index}")
            solve_state, obs = agent._commit_observation(
                solve_state,
                request_id=request_id,
                source=observation_source,
                status=status,
                result=fb.get("result"),
                result_type=str(fb.get("result_type") or ""),
                verified=status == "success",
                error=str(fb.get("message") or fb.get("error") or ""),
                phase="verification",
            )
            observation_id = str(obs.get("observation_id") or "")
            candidate_obs_ids.append(observation_id)
            if request_id and observation_id:
                candidate_obs_by_request[request_id] = observation_id

        successful_obs_ids = [
            obs_id
            for obs_id in candidate_obs_ids
            if obs_id
            and isinstance(solve_state.get("observations", {}).get(obs_id), dict)
            and solve_state["observations"][obs_id].get("status") == "success"
            and solve_state["observations"][obs_id].get("verified")
        ]
        claim_list = content.get("derived_conclusions", []) if isinstance(content.get("derived_conclusions"), list) else []
        for claim_index, claim in enumerate(claim_list, start=1):
            if not isinstance(claim, dict):
                continue
            claim_type = agent._normalize_claim_type(claim.get("claim_type")) or "logical"
            role = "computed" if claim_type in CLAIM_TYPES_REQUIRING_EVIDENCE else "inferred"
            claim_id = str(claim.get("claim_id") or f"claim_{candidate.get('candidate_id', 0):03d}_{claim_index:03d}")
            depends_on = []
            if role == "inferred":
                depends_on = [
                    item.get("claim_id")
                    for item in verified_claim_entries
                    if isinstance(item, dict) and item.get("claim_id")
                ]
            evidence_refs = [str(ref).strip() for ref in claim.get("evidence_refs", []) if str(ref).strip()] if isinstance(claim.get("evidence_refs"), list) else []
            evidence_refs = [candidate_obs_by_request.get(ref, ref) for ref in evidence_refs]
            if role == "computed" and not evidence_refs:
                evidence_refs = successful_obs_ids
            claim_status = "verified" if selected_is_accepted and candidate.get("candidate_id") == selected.get("candidate_id") else "failed"
            solve_state, claim_record = agent._commit_claim(
                solve_state,
                part_id=agent._safe_int(claim.get("part_id"), claim_index),
                content=str(claim.get("conclusion") or ""),
                role=role,
                claim_type=claim_type,
                evidence_refs=evidence_refs,
                depends_on=depends_on,
                status=claim_status if selected_is_accepted else ("failed" if candidate.get("passed_threshold", False) else "unresolved"),
                verification_kind=claim_type,
                claim_id=claim_id,
            )
            claim_record["source_candidate_id"] = candidate.get("candidate_id", 0)
            claim_record["round"] = candidate.get("round", 0)
            claim_record["answer_formatter_used"] = bool(candidate.get("answer_formatter_used", False))
            claim_entries.append(claim_record)
            if claim_record.get("status") == "verified":
                verified_claim_entries.append(claim_record)
            else:
                failed_claim_entries.append(claim_record)

    if selected_is_accepted and selected:
        verified_facts.append(f"selected_claims={len(verified_claim_entries)}")

    verified_solution = selected if selected_is_accepted else (accepted[0] if accepted else {})
    solve_state = agent._merge_solve_state(
        solve_state,
        candidate_pool=scored_candidates,
        scored_candidates=scored_candidates,
        selected_candidate=selected or {},
        best_observed_candidate=best_observed or {},
        verified_solution=verified_solution,
        verification_report=verification_report,
        verified_facts=verified_facts,
        claims={str(item["claim_id"]): item for item in claim_entries if item.get("claim_id")},
        verified_claims={str(item["claim_id"]): item for item in verified_claim_entries if item.get("claim_id")},
        failed_claims={str(item["claim_id"]): item for item in failed_claim_entries if item.get("claim_id")},
        policy_action=policy_action,
        policy_plan=policy_plan,
        policy_current_step=policy_current_step,
        policy_decision_summary=policy_decision_summary,
        policy_candidate_answer=policy_candidate_answer,
        policy_reroute_request=policy_reroute_request,
        repair_hint=repair_hint,
        errors=errors,
    )

    return {
        "solve_state": solve_state,
        "trace": scoring_trace,
    }

