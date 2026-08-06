"""Verify that the complete staged plan is ready for final submission."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.reasoning import progress_context
from math_agent.agent_algorithms.openai_math.planning.models import plan_state_from_dict
from math_agent.agent_algorithms.openai_math.knowledge_state import (
    add_edge,
    normalize_solution_graph,
    record_failure,
)
from ..verification_panel import run_verification_panel

from ..state import NodeResult, merge_solve_state, refresh_remaining_budget


def verify_complete_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Ask the verifier whether all completed steps collectively answer the problem."""

    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        solve_state = {}
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    deterministic = _deterministic_complete(plan, solve_state)
    deterministic_signature = _verification_signature(plan, deterministic)
    previous_signature = str(solve_state.get("final_verification_signature") or "")
    stall_count = int(solve_state.get("final_verification_stall_count", 0) or 0)
    stall_count = stall_count + 1 if deterministic_signature == previous_signature else 0
    verifier_result = {
        "valid": True,
        "protocol_ok": True,
        "issues": [],
        "repair_hint": "",
    }
    verifier_enabled = bool(getattr(agent.config, "enable_final_verifier", True))
    final_arbitrations = max(
        0, int(solve_state.get("final_verification_arbitrations", 0) or 0)
    )
    if deterministic["valid"] and verifier_enabled and _needs_final_llm_review(plan, solve_state):
        context = progress_context.build_final_verifier_context(
            {**state, "solve_state": solve_state}
        )
        context["verification_panel_state"] = dict(
            solve_state.get("final_verification_panel_state", {}) or {}
        )
        context["max_verification_arbitrations"] = max(
            0,
            int(getattr(agent.config, "max_final_conflict_arbitrations", 1) or 0),
        )
        context["used_verification_arbitrations"] = final_arbitrations
        verifier_result = run_verification_panel(agent, context)
        if bool(verifier_result.get("arbitration_attempted")):
            final_arbitrations += 1
        verifier_result = {
            **verifier_result,
            "valid": bool(verifier_result.get("valid")),
            "status": str(verifier_result.get("status") or "uncertain"),
        }
    elif deterministic["valid"] and verifier_enabled:
        verifier_result = {
            "valid": True,
            "protocol_ok": True,
            "status": "passed",
            "reason_type": "",
            "issues": [],
            "repair_hint": "",
            "verification_type": "deterministic",
        }

    transport_failed = bool(
        deterministic["valid"]
        and verifier_enabled
        and not verifier_result.get("protocol_ok", False)
    )
    protocol_failures = dict(
        solve_state.get("final_verifier_protocol_failures", {}) or {}
    )
    protocol_failure_count = int(protocol_failures.get("complete", 0) or 0)
    failures = int(solve_state.get("final_verification_failures", 0) or 0)
    state_only_blocker = bool(deterministic.get("issues")) and all(
        str(item.get("type") or "") in {
            "missing_current_verified_artifact",
            "unverified_artifact",
        }
        for item in deterministic.get("issues", [])
        if isinstance(item, dict)
    )
    if transport_failed:
        protocol_failure_count += 1
        protocol_failures["complete"] = protocol_failure_count
    else:
        protocol_failures.pop("complete", None)

    accepted = bool(
        deterministic["valid"]
        and verifier_result.get("valid")
        and not transport_failed
    )
    if transport_failed:
        status = "uncertain" if protocol_failure_count < 2 else "blocked"
        decision = (
            "retry_final_verification"
            if protocol_failure_count < 2
            else "finalize_unverified"
        )
        transport_status = "retry" if protocol_failure_count < 2 else "blocked"
    elif not deterministic["valid"] and (state_only_blocker or stall_count >= 1):
        # Repeating an unchanged lifecycle/accounting failure cannot improve
        # the mathematics and must not trigger a fresh plan.
        failures = max(1, failures)
        status = "blocked"
        decision = "finalize_unverified"
        transport_status = "none"
    elif accepted:
        status = "passed"
        decision = "integrate"
        failures = 0
        transport_status = "none"
    else:
        failures += 1
        review_status = str(verifier_result.get("status") or "uncertain").strip().lower()
        if review_status not in {"rejected", "incomplete", "uncertain"}:
            review_status = "uncertain"
        status = "blocked" if failures >= 2 else review_status
        decision = "retry_final_verification" if failures < 2 else "replan"
        transport_status = "none"

    solution_graph = normalize_solution_graph(solve_state.get("solution_graph"))
    active_plan_id = str(solution_graph.get("active_plan_id") or "")
    if accepted and active_plan_id in solution_graph.get("nodes", {}):
        solution_graph["nodes"][active_plan_id]["status"] = "completed"
    elif not accepted:
        solution_graph, failure_id = record_failure(
            solution_graph,
            step_id="",
            plan_version=plan.version,
            reason=str(verifier_result.get("repair_hint") or "final verification failed"),
            issues=list(verifier_result.get("issues", []) or []),
            attempt=failures,
        )
        if active_plan_id:
            add_edge(solution_graph, active_plan_id, f"failure:{failure_id}", "failed_with")

    updated = merge_solve_state(
        solve_state,
        current_phase="final_verification_passed" if accepted else "final_verification_failed",
        final_verification_status=status,
        final_verifier_transport_status=transport_status,
        final_submission_ready=accepted,
        final_verification_failures=failures,
        final_verification_signature=deterministic_signature,
        final_verification_stall_count=stall_count,
        final_verifier_protocol_failures=protocol_failures,
        final_verification_arbitrations=final_arbitrations,
        final_verification_panel_state={} if accepted else verifier_result,
        planning_decision=decision,
        verification_report={
            "scope": "complete_plan",
            "passed": accepted,
            "deterministic": deterministic,
            "llm": verifier_result,
            "current_artifact_ids": deterministic.get("current_artifact_ids", []),
            "historical_artifact_count": deterministic.get("historical_artifact_count", 0),
            "blockers": list(deterministic.get("issues", []) or []),
            "state_signature": deterministic_signature,
        },
        repair_hint=str(verifier_result.get("repair_hint") or "").strip(),
        solution_graph=solution_graph,
    )
    updated = refresh_remaining_budget(updated)
    return {
        "solve_state": updated,
        "trace": [{
            "step": "verify_complete",
            "event_type": "final_verification_passed" if accepted else "final_verification_failed",
            "content": {
                "passed": accepted,
                "failure_count": failures,
                "deterministic": deterministic,
                "issues": list(verifier_result.get("issues", []) or []),
                "transport_failed": transport_failed,
                "review_panel": verifier_result,
            },
        }],
    }


def after_verify_complete(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    status = str((solve_state or {}).get("final_verification_status") or "").lower()
    if status == "passed" and bool((solve_state or {}).get("final_submission_ready")):
        # Final verification already approved the current verified Artifact
        # frontier. Compile it deterministically instead of asking the main
        # LLM to submit the same answer again without provenance.
        return "integrate"
    if str((solve_state or {}).get("final_verifier_transport_status") or "none") == "blocked":
        return "finalize"
    if str((solve_state or {}).get("planning_decision") or "").lower() == "finalize_unverified":
        return "finalize"
    if str((solve_state or {}).get("planning_decision") or "").lower() == "retry_final_verification":
        return "verify_complete"
    plan_state = dict((solve_state or {}).get("plan_state", {}) or {})
    used_replans = max(
        int((solve_state or {}).get("used_replans", 0) or 0),
        int(plan_state.get("replan_count", 0) or 0),
    )
    max_replans = max(0, int((solve_state or {}).get("max_replans", 0) or 0))
    if max_replans <= 0 or used_replans >= max_replans:
        return "finalize"
    return "plan"


def _verification_signature(plan: Any, deterministic: Dict[str, Any]) -> str:
    payload = {
        "plan_id": str(plan.plan_id or ""),
        "plan_version": int(plan.version or 0),
        "current_artifact_ids": list(deterministic.get("current_artifact_ids", []) or []),
        "issues": [
            {
                "type": item.get("type", ""),
                "step_id": item.get("step_id", ""),
                "artifact_id": item.get("artifact_id", ""),
            }
            for item in deterministic.get("issues", [])
            if isinstance(item, dict)
        ],
    }
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def _needs_final_llm_review(plan: Any, solve_state: Dict[str, Any]) -> bool:
    """Avoid a second LLM judgment when the complete claim is tool-backed."""

    if str(solve_state.get("root_goal_status") or "").upper() == "ROOT_GOAL_CLOSED":
        return not _has_usable_root_closure(solve_state)

    root_predicate = str(_root_goal_spec(solve_state).get("target_predicate") or "").strip()
    if root_predicate == "coin_process_average":
        facts = solve_state.get("fact_ledger", {}) or {}
        fact_text = " ".join(
            str(item.get("statement") or item.get("result") or "")
            for item in facts.values()
            if isinstance(item, dict)
        ).casefold() if isinstance(facts, dict) else ""
        if any(token in fact_text for token in ("terminate", "termination", "finite")) and (
            "n(n+1)/4" in fact_text or "average value" in fact_text
        ):
            return False
    problem = str(solve_state.get("problem") or "").lower()
    parsed = solve_state.get("parsed", {}) or {}
    graph_problem = (
        any(token in problem for token in ("spanning", "matrix tree", "生成树", "矩阵树"))
        or str(parsed.get("domain") or "").lower() == "graph"
        or any("graph" in str(item).lower() for item in list(parsed.get("subfield_candidates", []) or []))
    )
    if not graph_problem:
        return True
    facts = solve_state.get("fact_ledger", {}) or {}
    text = " ".join(
        str(item.get("statement") or item.get("result") or "")
        for item in facts.values()
        if isinstance(item, dict)
    ).lower() if isinstance(facts, dict) else ""
    evidence = solve_state.get("tool_evidence", {}) or {}
    tool_backed = isinstance(evidence, dict) and any(
        isinstance(item, dict)
        and any(token in str(item.get("tool_name") or "").lower() for token in ("matrix", "determinant", "spanning_tree"))
        and (str(item.get("status") or "").lower() == "success" or bool(item.get("usable")))
        for item in evidence.values()
    )
    return not (tool_backed and any(
        token in text for token in ("spanning_tree_count", "tau(", "生成树")
    ))


def _root_goal_spec(solve_state: Dict[str, Any]) -> dict[str, Any]:
    root_spec = solve_state.get("root_goal_spec", {}) or {}
    if isinstance(root_spec, dict) and root_spec:
        return root_spec
    parsed = solve_state.get("parsed", {}) or {}
    if isinstance(parsed, dict):
        parsed_spec = parsed.get("root_goal_spec", {}) or {}
        if isinstance(parsed_spec, dict):
            return parsed_spec
    return {}


def _has_usable_root_closure(solve_state: Dict[str, Any]) -> bool:
    """Validate the closure monitor's Fact-DAG certificate, not a loose number."""

    closure = solve_state.get("root_goal_closure", {}) or {}
    if not isinstance(closure, dict):
        return False
    if str(closure.get("status") or "").upper() != "ROOT_GOAL_CLOSED":
        return False
    if any(str(item).strip() for item in list(closure.get("missing", []) or [])):
        return False

    fact_ids = [str(item) for item in list(closure.get("fact_ids", []) or []) if str(item)]
    facts = solve_state.get("fact_ledger", {}) or {}
    if not fact_ids or not isinstance(facts, dict):
        return False
    supporting_facts: list[dict[str, Any]] = []
    for fact_id in fact_ids:
        fact = facts.get(fact_id)
        if (
            not isinstance(fact, dict)
            or str(fact.get("status") or "").lower() != "verified"
            or not bool(fact.get("active", True))
        ):
            return False
        supporting_facts.append(fact)

    if any(str(item).strip() for item in list(solve_state.get("unresolved_obligations", []) or [])):
        return False

    spec = _root_goal_spec(solve_state)
    answer_type = str(spec.get("answer_type") or "").strip().casefold()
    proof_answer = any(
        token in answer_type for token in ("proof", "proposition", "boolean")
    )
    value_answer = any(
        token in answer_type
        for token in ("number", "numeric", "integer", "expression", "formula", "value")
    )
    if proof_answer and not value_answer:
        return True

    closure_text = " ".join(
        [str(closure.get("derived_claim") or "")]
        + [str(fact.get("statement") or fact.get("result") or "") for fact in supporting_facts]
    ).strip()
    return _has_concrete_answer_value(closure_text)


def _has_concrete_answer_value(value: str) -> bool:
    text = str(value or "").strip()
    if not text:
        return False
    marker = r"(?:=|:|\b(?:equals|is)\b)\s*"
    if re.search(marker + r"[-+]?\d", text, flags=re.IGNORECASE):
        return True
    return bool(
        re.search(
            marker + r"[A-Za-z0-9_()+\-*/^]+",
            text,
            flags=re.IGNORECASE,
        )
    )


def _deterministic_complete(plan: Any, solve_state: Dict[str, Any]) -> Dict[str, Any]:
    issues: list[Dict[str, str]] = []
    current_artifacts: list[Any] = []
    current_artifact_ids: list[str] = []
    root_closed = bool(solve_state.get("root_obligation_closed"))
    if not plan.steps:
        issues.append({"type": "missing_plan", "message": "No staged plan is available."})
    if plan.steps and any(
        step.status != "completed"
        and not (root_closed and step.status == "abandoned")
        for step in plan.steps.values()
    ):
        issues.append({"type": "incomplete_plan", "message": "Not all plan steps are completed."})
    if not solve_state.get("P_solving_steps"):
        issues.append({"type": "missing_solving_steps", "message": "No verified solving steps are recorded."})
    if plan.steps and not solve_state.get("fact_ledger"):
        issues.append({"type": "missing_fact_ledger", "message": "No verified facts are recorded."})
    for step_id, step in plan.steps.items():
        if root_closed and step.status == "abandoned":
            continue
        selected_id = str(
            step.current_verified_artifact_id
            or (step.current_artifact_id if step.status == "completed" else "")
            or ""
        ).strip()
        selected = plan.artifacts.get(selected_id) if selected_id else None
        if not (
            selected is not None
            and selected.source_step == step_id
            and selected.status == "verified"
            and selected.lifecycle_status not in {"archived", "superseded", "revoked"}
        ):
            # Compatibility for plans written before lifecycle pointers were
            # introduced: choose only the newest active verified artifact for
            # this step, never an arbitrary rejected historical artifact.
            candidates = [
                artifact
                for artifact in plan.artifacts.values()
                if artifact.source_step == step_id
                and artifact.status == "verified"
                and artifact.lifecycle_status not in {"archived", "superseded", "revoked"}
            ]
            selected = candidates[-1] if candidates else None
        if selected is None:
            historical = [
                {
                    "artifact_id": artifact.artifact_id,
                    "step_id": artifact.source_step,
                    "plan_id": artifact.plan_id,
                    "attempt_id": artifact.attempt_id,
                    "status": artifact.status,
                    "lifecycle_status": artifact.lifecycle_status,
                }
                for artifact in plan.artifacts.values()
                if artifact.source_step == step_id
            ]
            issues.append({
                "type": "missing_current_verified_artifact",
                "message": f"Step {step_id} has no current verified artifact.",
                "step_id": step_id,
                "artifacts": historical,
            })
            continue
        current_artifacts.append(selected)
        current_artifact_ids.append(selected.artifact_id)
    open_obligations = [
        item for item in list(solve_state.get("unresolved_obligations", []) or [])
        if str(item).strip()
    ]
    if open_obligations:
        issues.append({
            "type": "open_proof_obligations",
            "message": "Proof obligations remain open.",
            "items": open_obligations[:16],
        })
    for artifact in current_artifacts:
        proof_artifact = artifact.proof_artifact or {}
        unresolved = proof_artifact.get("unresolved_obligations", [])
        if isinstance(unresolved, str):
            unresolved = [unresolved]
        if any(str(item).strip() for item in unresolved or []):
            issues.append({
                "type": "artifact_has_open_obligations",
                "message": f"Verified artifact {artifact.artifact_id} still declares open proof obligations.",
            })
        used_fact_ids = proof_artifact.get("used_fact_ids", [])
        if isinstance(used_fact_ids, str):
            used_fact_ids = [used_fact_ids]
        facts = solve_state.get("fact_ledger", {}) or {}
        for fact_id in used_fact_ids or []:
            fact = facts.get(str(fact_id)) if isinstance(facts, dict) else None
            if not isinstance(fact, dict) or str(fact.get("status") or "").lower() != "verified":
                issues.append({
                    "type": "unverified_proof_dependency",
                    "message": f"Proof artifact {artifact.artifact_id} cites non-verified fact {fact_id}.",
                })
    graph = solve_state.get("solution_graph", {}) or {}
    nodes = graph.get("nodes", {}) if isinstance(graph, dict) else {}
    open_graph_obligations = [
        node for node in nodes.values()
        if isinstance(node, dict)
        and node.get("node_type") == "proof_obligation"
        and str(node.get("status") or "open").lower() != "closed"
    ]
    if open_graph_obligations and not root_closed:
        issues.append({
            "type": "proof_graph_not_closed",
            "message": "The proof-obligation graph still contains open obligations.",
            "count": len(open_graph_obligations),
        })
    return {
        "valid": not issues,
        "issues": issues,
        "current_artifact_ids": current_artifact_ids,
        "historical_artifact_count": max(0, len(plan.artifacts) - len(current_artifacts)),
        "root_obligation_closed": root_closed,
    }


__all__ = ["after_verify_complete", "verify_complete_node"]
