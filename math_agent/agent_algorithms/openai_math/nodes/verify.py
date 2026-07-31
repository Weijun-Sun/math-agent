# OpenAI-Math 验证节点：先做确定性结构与证据校验，再核对数学答案。
from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.mathmcp import protocol as mathmcp_protocol

from .reason import model_response_trace
from ..state import (
    NodeResult,
    commit_conclusion,
    merge_solve_state,
    safe_int,
    state_value,
)


def verify_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Verify one formatted candidate without allowing LLM votes to bypass evidence."""

    candidates = [item for item in list(state_value(state, "compiled_candidates", []) or []) if isinstance(item, dict)]
    if not candidates:
        return _empty_verification(state)

    candidate = _select_candidate(candidates)
    policy = candidate.get("policy_artifact", {}) or {}
    if not isinstance(policy, dict):
        policy = {}
    conclusions = [item for item in list(policy.get("conclusions", []) or []) if isinstance(item, dict)]
    answer = str(candidate.get("answer") or "").strip()
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="verification",
        verification_status="running",
    )
    hard_constraints = list(state_value(state, "hard_constraints", []) or [])
    evidence_map = _successful_evidence(solve_state)
    deterministic = _deterministic_check(
        answer=answer,
        candidate=candidate,
        conclusions=conclusions,
        expected_parts=1,
        evidence_map=evidence_map,
        hard_constraints=hard_constraints,
    )

    model_response = None
    llm_result = {"valid": False, "verdict": "B", "issues": [], "repair_hint": ""}
    if deterministic["valid"] and agent.config.enable_verifier:
        try:
            prompt = _build_verifier_prompt(
                problem=state["problem"],
                answer=answer,
                conclusions=conclusions,
                evidence_map=evidence_map,
                hard_constraints=hard_constraints,
            )
            model_response = agent.openai_verifier_agent(
                prompt,
                temperature=float(agent.config.verifier_temperature),
                max_tokens=min(2048, int(agent.config.max_tokens)),
            )
            llm_result = _parse_verifier_response(model_response.content or "")
        except Exception as exc:
            llm_result = {
                "valid": False,
                "verdict": "B",
                "issues": [{"type": "verifier_request_failed", "message": f"{type(exc).__name__}: {exc}"}],
                "repair_hint": "Verifier request failed; retry verification or use fallback reasoning.",
            }
    elif deterministic["valid"]:
        llm_result = {"valid": True, "verdict": "A", "issues": [], "repair_hint": ""}

    accepted = bool(deterministic["valid"] and llm_result["valid"])
    repair_hint = "" if accepted else str(
        deterministic.get("repair_hint") or llm_result.get("repair_hint") or "Revise the final mathematical conclusion."
    )
    candidate = dict(candidate)
    candidate.update(
        {
            "verification": {
                "deterministic": deterministic,
                "llm": llm_result,
            },
            "passed_threshold": accepted,
            "score": 1.0 if accepted else 0.0,
        }
    )

    conclusion_records: list[Dict[str, Any]] = []
    for index, conclusion in enumerate(conclusions, start=1):
        tool_ids = [
            evidence_map[ref]
            for ref in [str(item).strip() for item in list(conclusion.get("tool_ids", []) or [])]
            if ref in evidence_map
        ]
        conclusion_type = mathmcp_protocol.normalize_conclusion_type(conclusion.get("conclusion_type")) or "logical"
        role = str(conclusion.get("role") or "").strip().lower()
        if not role:
            role = "computed" if conclusion_type in mathmcp_protocol.CONCLUSION_TYPES_REQUIRING_EVIDENCE else "inferred"
        solve_state, record = commit_conclusion(
            solve_state,
            part_id=safe_int(conclusion.get("part_id"), index),
            content=str(conclusion.get("content") or ""),
            role=role,
            conclusion_type=conclusion_type,
            tool_ids=tool_ids,
            depends_on=list(conclusion.get("depends_on", []) or []),
            status="verified" if accepted else "failed",
            verification_kind=conclusion_type,
            conclusion_id=str(conclusion.get("conclusion_id") or ""),
        )
        record["source_candidate_id"] = candidate.get("candidate_id", 0)
        record["answer_formatter_used"] = bool(candidate.get("answer_formatter_used", False))
        record["round"] = candidate.get("round", 0)
        conclusion_records.append(record)

    verified_conclusions = {
        str(item["conclusion_id"]): item
        for item in conclusion_records
        if item.get("conclusion_id") and item.get("status") == "verified"
    }
    failed_conclusions = {
        str(item["conclusion_id"]): item
        for item in conclusion_records
        if item.get("conclusion_id") and item.get("status") != "verified"
    }
    report = {
        "passed": accepted,
        "accepted_count": 1 if accepted else 0,
        "candidate_count": len(candidates),
        "selected_candidate_id": candidate.get("candidate_id"),
        "verification_policy": "deterministic_evidence_then_llm",
        "deterministic_valid": bool(deterministic["valid"]),
        "llm_verifier_used": model_response is not None,
        "llm_valid": bool(llm_result["valid"]),
    }
    error = {
        "round": safe_int(state_value(state, "round_id", 0), 0),
        "type": "verification_failed",
        "message": "Candidate did not pass verification.",
        "repair_hint": repair_hint,
        "deterministic_issues": deterministic["issues"],
        "llm_issues": llm_result["issues"],
    }
    solve_state = merge_solve_state(
        solve_state,
        verification_status="passed" if accepted else "failed",
        candidate_pool=[candidate],
        scored_candidates=[candidate],
        selected_candidate=candidate,
        best_observed_candidate=candidate,
        verified_solution=candidate if accepted else {},
        verification_report=report,
        verified_facts=[f"selected_answer={answer}"] if accepted else [],
        counterexamples=[{"type": "hard_constraint_violation", "constraints": hard_constraints}] if not deterministic["valid"] and hard_constraints else [],
        conclusions={str(item["conclusion_id"]): item for item in conclusion_records if item.get("conclusion_id")},
        verified_conclusions=verified_conclusions,
        failed_conclusions=failed_conclusions,
        repair_hint=repair_hint,
        errors=[] if accepted else [error],
    )
    trace = [
        {
            "step": "verify",
            "event_type": "deterministic_verifier",
            "content": deterministic,
        }
    ]
    if model_response is not None:
        trace.append(
            {
                "step": "verify",
                "event_type": "llm_verifier",
                "content": {**llm_result, "model": model_response_trace(model_response)},
            }
        )
    if not accepted:
        trace.append({"step": "verify", "event_type": "verification_failed", "content": error})
    return {"solve_state": solve_state, "trace": trace}


def _empty_verification(state: Dict[str, Any]) -> NodeResult:
    error = {
        "round": safe_int(state_value(state, "round_id", 0), 0),
        "type": "empty_generation",
        "message": "No candidate was available for verification.",
        "repair_hint": "Run fallback reasoning and submit nonempty conclusions.",
    }
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="verification",
        verification_status="failed",
        verification_report={"passed": False, "candidate_count": 0},
        repair_hint=error["repair_hint"],
        errors=[error],
    )
    return {
        "solve_state": solve_state,
        "trace": [{"step": "verify", "event_type": "verification_failed", "content": error}],
    }


def _select_candidate(candidates: list[Dict[str, Any]]) -> Dict[str, Any]:
    return max(
        candidates,
        key=lambda item: (
            int(bool(item.get("precheck_valid"))),
            int(bool(item.get("answer_valid"))),
            len(str(item.get("answer") or "")),
        ),
    )


def _successful_evidence(solve_state: Dict[str, Any]) -> Dict[str, str]:
    mapping: Dict[str, str] = {}
    for tool_id, tool_evidence_record in dict(solve_state.get("tool_evidence", {}) or {}).items():
        if not isinstance(tool_evidence_record, dict):
            continue
        if tool_evidence_record.get("status") != "success" or not tool_evidence_record.get("verified"):
            continue
        if (tool_evidence_record.get("source") or {}).get("type") != "tool":
            continue
        mapping[str(tool_id)] = str(tool_id)
        request_id = str(tool_evidence_record.get("request_id") or "")
        if request_id:
            mapping[request_id] = str(tool_id)
    return mapping


def _deterministic_check(
    *,
    answer: str,
    candidate: Dict[str, Any],
    conclusions: list[Dict[str, Any]],
    expected_parts: int,
    evidence_map: Dict[str, str],
    hard_constraints: list[str],
) -> Dict[str, Any]:
    issues: list[Dict[str, Any]] = []
    if not answer or answer.strip().upper() in {"UNKNOWN", "NONE", "NULL", "N/A"}:
        issues.append({"type": "empty_answer", "message": "Final answer is empty or a placeholder."})
    compiled = candidate.get("compiled_artifact", {}) or {}
    missing_parts = list(compiled.get("missing_parts", []) or []) if isinstance(compiled, dict) else []
    if missing_parts:
        issues.append({"type": "missing_parts", "message": f"Missing answer parts: {missing_parts}"})
    covered_parts = {
        safe_int(conclusion.get("part_id"), index)
        for index, conclusion in enumerate(conclusions, start=1)
        if str(conclusion.get("content") or "").strip()
    }
    if expected_parts > 1 and any(part_id not in covered_parts for part_id in range(1, expected_parts + 1)):
        issues.append({"type": "conclusion_parts_incomplete", "message": "Math conclusions do not cover every problem part."})

    for index, conclusion in enumerate(conclusions, start=1):
        conclusion_type = mathmcp_protocol.normalize_conclusion_type(conclusion.get("conclusion_type")) or "logical"
        if conclusion_type not in mathmcp_protocol.CONCLUSION_TYPES_REQUIRING_EVIDENCE:
            continue
        refs = [str(ref).strip() for ref in list(conclusion.get("tool_ids", []) or []) if str(ref).strip()]
        if refs and any(ref not in evidence_map for ref in refs):
            issues.append({"type": "invalid_evidence_ref", "message": f"MathConclusion {index} references unknown evidence."})
    if _violates_hard_constraints(answer=answer, conclusions=conclusions, hard_constraints=hard_constraints):
        issues.append({"type": "condition_mismatch", "message": "Candidate appears to violate a hard constraint."})
    return {
        "valid": not issues,
        "issues": issues,
        "repair_hint": _repair_hint(issues),
    }


def _build_verifier_prompt(
    *,
    problem: str,
    answer: str,
    conclusions: list[Dict[str, Any]],
    evidence_map: Dict[str, str],
    hard_constraints: list[str],
) -> str:
    payload = {
        "problem": problem,
        "final_answer": answer,
        "conclusions": conclusions,
        "available_tool_ids": sorted(evidence_map),
        "hard_constraints": hard_constraints,
    }
    return (
        "你是独立数学验证器，不要把候选解答当作证明，也不要因为候选答案和候选结论自洽就判 A。"
        "请先独立求解原题或复核关键数学步骤，再逐小问比较 final_answer 是否与独立结果等价。"
        "如果 final_answer 只是符号、过程词、截断片段，或没有回答题目所有小问，必须判 B。"
        "如果候选结论自洽但数学结论与原题不符，必须判 B。"
        "如果 final_answer 明显违反 hard_constraints，也必须判 B。"
        "不要根据长推理的文风判断，也不要改写答案。"
        "严格输出 VERIFIER_PROMPT 指定的 JSON，至少包含 verdict、valid、issues、repair_hint 字段。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def _violates_hard_constraints(*, answer: str, conclusions: list[Dict[str, Any]], hard_constraints: list[str]) -> bool:
    text = " ".join(
        [
            str(answer or ""),
            " ".join(str(item.get("content") or "") for item in conclusions if isinstance(item, dict)),
        ]
    ).lower()
    for constraint in hard_constraints:
        c = str(constraint or "").strip().lower()
        if not c:
            continue
        tokens = [token for token in c.split() if token]
        if tokens and any(token not in text for token in tokens[:3]):
            return True
    return False


def _parse_verifier_response(raw: str) -> Dict[str, Any]:
    data = mathmcp_protocol.extract_json_object(raw)
    if not isinstance(data, dict):
        return {
            "valid": False,
            "verdict": "B",
            "issues": [{"type": "verifier_protocol_error", "message": "Verifier returned no valid JSON."}],
            "repair_hint": "Retry verification with a valid JSON response.",
        }
    verdict = str(data.get("verdict") or "B").strip().upper()
    valid = bool(data.get("valid")) and verdict == "A"
    issues = [item for item in list(data.get("issues", []) or []) if isinstance(item, dict)]
    return {
        "valid": valid,
        "verdict": "A" if valid else "B",
        "issues": issues,
        "repair_hint": str(data.get("repair_hint") or ""),
    }


def _repair_hint(issues: list[Dict[str, Any]]) -> str:
    types = {str(item.get("type") or "") for item in issues}
    if "missing_parts" in types or "conclusion_parts_incomplete" in types:
        return "Complete every requested subproblem before resubmitting."
    if "invalid_evidence_ref" in types:
        return "Remove the invalid tool_id or bind the conclusion to an existing successful tool result."
    if issues:
        return str(issues[0].get("message") or "Revise the candidate answer.")
    return ""


__all__ = ["verify_node"]
