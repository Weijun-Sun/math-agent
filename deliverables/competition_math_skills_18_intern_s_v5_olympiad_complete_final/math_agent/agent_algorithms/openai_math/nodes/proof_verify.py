# OpenAI-Math 证明验证节点：独立核验完整证明并只提交通过的数学结论。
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


def proof_verify_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    submissions = [
        item for item in list(state_value(state, "proof_submissions", []) or [])
        if isinstance(item, dict)
    ]
    evidence = _successful_tool_evidence(state.get("solve_state", {}))
    response = None
    try:
        response = agent.openai_proof_verifier_agent(
            _build_prompt(state, submissions, evidence),
            temperature=0.0,
            max_tokens=min(4096, max(2048, int(agent.config.max_tokens))),
        )
        verdict = _parse_verdict(response.content or "")
    except Exception as exc:
        verdict = {
            "valid": False,
            "verdict": "wrong",
            "verification_report": {
                "summary": "proof verifier request failed",
                "critical_errors": [
                    {"location": "verifier", "issue": f"{type(exc).__name__}: {exc}"}
                ],
                "gaps": [],
            },
            "repair_hints": "Retry proof verification without changing verified tool results.",
        }

    accepted = bool(verdict["valid"])
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="proof_verification",
        verification_status="running",
    )
    conclusion_records: list[Dict[str, Any]] = []
    for index, submission in enumerate(submissions, start=1):
        part_id = safe_int(submission.get("part_id"), index)
        statement = str(submission.get("statement") or "").strip()
        proof = str(submission.get("proof") or submission.get("content") or "").strip()
        content = f"命题：{statement}\n证明：{proof}" if statement else proof
        tool_ids = [
            evidence[str(ref)]
            for ref in submission.get("tool_ids", [])
            if str(ref) in evidence
        ]
        solve_state, record = commit_conclusion(
            solve_state,
            part_id=part_id,
            content=content,
            role="logical",
            conclusion_type="logical",
            tool_ids=tool_ids,
            depends_on=list(submission.get("depends_on", []) or []),
            status="verified" if accepted else "failed",
            verification_kind="proof",
            conclusion_id=str(submission.get("conclusion_id") or "").strip(),
        )
        record["statement"] = statement
        record["proof"] = proof
        conclusion_records.append(record)

    all_records_verified = accepted and bool(conclusion_records) and all(
        item.get("status") == "verified" for item in conclusion_records
    )
    accepted = bool(all_records_verified)
    verified = {
        str(item["conclusion_id"]): item
        for item in conclusion_records
        if item.get("status") == "verified"
    }
    failed = {
        str(item["conclusion_id"]): item
        for item in conclusion_records
        if item.get("status") != "verified"
    }
    report = {
        "passed": accepted,
        "verification_policy": "proof_precheck_then_cold_verifier",
        "verdict": verdict["verdict"],
        "verification_report": verdict["verification_report"],
        "repair_hints": verdict["repair_hints"],
        "part_count": len(submissions),
    }
    solve_state = merge_solve_state(
        solve_state,
        verification_status="passed" if accepted else "failed",
        proof_verification_report=report,
        verification_report=report,
        conclusions={str(item["conclusion_id"]): item for item in conclusion_records},
        verified_conclusions=verified,
        failed_conclusions=failed,
        proof_repair_hint="" if accepted else verdict["repair_hints"],
        errors=[] if accepted else [
            {
                "type": "proof_verification_failed",
                "message": verdict["verification_report"].get("summary", "Proof verification failed."),
                "repair_hint": verdict["repair_hints"],
            }
        ],
    )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "proof_verify",
                "event_type": "proof_accepted" if accepted else "proof_rejected",
                "content": {**report, "model": model_response_trace(response)},
            }
        ],
    }


def after_proof_verify(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    report = state_value(state, "proof_verification_report", {}) or {}
    return "proof_finalize" if isinstance(report, dict) and report.get("passed") else "proof_recover"


def _successful_tool_evidence(solve_state: Dict[str, Any]) -> Dict[str, str]:
    mapping: Dict[str, str] = {}
    for tool_id, record in dict(solve_state.get("tool_evidence", {}) or {}).items():
        if not isinstance(record, dict) or record.get("status") != "success" or not record.get("verified"):
            continue
        mapping[str(tool_id)] = str(tool_id)
        request_id = str(record.get("request_id") or "")
        if request_id:
            mapping[request_id] = str(tool_id)
    return mapping


def _build_prompt(state: Dict[str, Any], submissions: list[Dict[str, Any]], evidence: Dict[str, str]) -> str:
    payload = {
        "problem": state.get("problem", ""),
        "proof_submissions": submissions,
        "available_tool_ids": sorted(evidence),
    }
    return (
        "请在干净上下文中逐段核验以下完整证明。沿depends_on给出的引理依赖顺序检查："
        "每个依赖是否已证明、最终结论是否真正覆盖原题、定理前提是否逐项满足、"
        "必要性与充分性是否齐全、退化边界和构造约束是否处理。"
        "任何实质错误、循环依赖、前向引用或未证明缺口都必须判 wrong。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def _parse_verdict(raw: str) -> Dict[str, Any]:
    data = mathmcp_protocol.extract_json_object(raw)
    if not isinstance(data, dict):
        return {
            "valid": False,
            "verdict": "wrong",
            "verification_report": {
                "summary": "verifier returned no valid JSON",
                "critical_errors": [{"location": "verifier", "issue": "invalid verifier response"}],
                "gaps": [],
            },
            "repair_hints": "Retry proof verification with valid JSON.",
        }
    report = data.get("verification_report")
    if not isinstance(report, dict):
        report = {}
    critical_errors = [item for item in report.get("critical_errors", []) if isinstance(item, dict)]
    gaps = [item for item in report.get("gaps", []) if isinstance(item, dict)]
    verdict = str(data.get("verdict") or "wrong").strip().lower()
    valid = verdict == "correct" and not critical_errors and not gaps
    repair_hints = str(data.get("repair_hints") or "").strip()
    if not valid and not repair_hints:
        repair_hints = "Repair every reported critical error and proof gap."
    return {
        "valid": valid,
        "verdict": "correct" if valid else "wrong",
        "verification_report": {
            "summary": str(report.get("summary") or ""),
            "critical_errors": critical_errors,
            "gaps": gaps,
        },
        "repair_hints": "" if valid else repair_hints,
    }


__all__ = ["after_proof_verify", "proof_verify_node"]
