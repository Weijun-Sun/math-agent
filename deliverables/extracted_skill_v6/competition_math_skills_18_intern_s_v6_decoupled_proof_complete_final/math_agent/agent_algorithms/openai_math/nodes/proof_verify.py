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
            "completeness_level": "incorrect",
            "lemma_verdicts": {},
            "verification_report": {
                "summary": "proof verifier request failed",
                "critical_errors": [
                    {"location": "verifier", "issue": f"{type(exc).__name__}: {exc}"}
                ],
                "gaps": [],
            },
            "repair_hints": "Retry proof verification without changing verified tool results.",
        }

    globally_accepted = bool(verdict["valid"])
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="proof_verification",
        verification_status="running",
    )
    conclusion_records: list[Dict[str, Any]] = []
    committed_status: dict[str, bool] = {}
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
        requested_id = str(submission.get("conclusion_id") or "").strip()
        part_verdict = verdict["lemma_verdicts"].get(requested_id, {})
        part_accepted = bool(part_verdict.get("valid")) if part_verdict else globally_accepted
        if requested_id == "final" or requested_id.startswith("final_part_"):
            part_accepted = part_accepted and globally_accepted
        dependencies = [
            str(item).strip()
            for item in submission.get("depends_on", []) or []
            if str(item).strip()
        ]
        if any(not committed_status.get(dependency, False) for dependency in dependencies):
            part_accepted = False

        solve_state, record = commit_conclusion(
            solve_state,
            part_id=part_id,
            content=content,
            role="logical",
            conclusion_type="logical",
            tool_ids=tool_ids,
            depends_on=dependencies,
            status="verified" if part_accepted else "failed",
            verification_kind="independent_lemma_verification",
            conclusion_id=requested_id,
        )
        record["statement"] = statement
        record["proof"] = proof
        record["part_verification"] = part_verdict
        conclusion_records.append(record)
        committed_status[str(record["conclusion_id"])] = record.get("status") == "verified"

    has_required_final = len(conclusion_records) <= 1 or any(
        (str(item.get("conclusion_id") or "") == "final" or str(item.get("conclusion_id") or "").startswith("final_part_"))
        and item.get("status") == "verified"
        for item in conclusion_records
    )
    all_records_verified = globally_accepted and bool(conclusion_records) and has_required_final and all(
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
        "completeness_level": verdict["completeness_level"],
        "lemma_verdicts": verdict["lemma_verdicts"],
        "verification_report": verdict["verification_report"],
        "repair_hints": verdict["repair_hints"],
        "part_count": len(submissions),
        "verified_part_count": len(verified),
        "failed_part_count": len(failed),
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
        "对每个conclusion_id分别给出lemma_verdicts；后续步骤错误时保留此前独立正确引理的correct状态。"
        "全局使用complete/almost/partial/incorrect分层；任何实质错误、循环依赖、前向引用或未证明缺口都必须判 wrong。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def _parse_verdict(raw: str) -> Dict[str, Any]:
    data = mathmcp_protocol.extract_json_object(raw)
    if not isinstance(data, dict):
        return {
            "valid": False,
            "verdict": "wrong",
            "completeness_level": "incorrect",
            "lemma_verdicts": {},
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
    lemma_verdicts: dict[str, Dict[str, Any]] = {}
    for item in data.get("lemma_verdicts", []) or []:
        if not isinstance(item, dict):
            continue
        conclusion_id = str(item.get("conclusion_id") or "").strip()
        if not conclusion_id:
            continue
        lemma_errors = [entry for entry in item.get("critical_errors", []) or [] if isinstance(entry, dict)]
        lemma_gaps = [entry for entry in item.get("gaps", []) or [] if isinstance(entry, dict)]
        lemma_verdict = str(item.get("verdict") or "wrong").strip().lower()
        lemma_verdicts[conclusion_id] = {
            "valid": lemma_verdict == "correct" and not lemma_errors and not lemma_gaps,
            "verdict": "correct" if lemma_verdict == "correct" and not lemma_errors and not lemma_gaps else "wrong",
            "critical_errors": lemma_errors,
            "gaps": lemma_gaps,
        }
    verdict = str(data.get("verdict") or "wrong").strip().lower()
    completeness_level = str(data.get("completeness_level") or "").strip().lower()
    if completeness_level not in {"complete", "almost", "partial", "incorrect"}:
        completeness_level = "complete" if verdict == "correct" else "incorrect"
    valid = (
        verdict == "correct"
        and completeness_level == "complete"
        and not critical_errors
        and not gaps
        and all(item["valid"] for item in lemma_verdicts.values())
    )
    repair_hints = str(data.get("repair_hints") or "").strip()
    if not valid and not repair_hints:
        repair_hints = "Repair every reported critical error and proof gap."
    return {
        "valid": valid,
        "verdict": "correct" if valid else "wrong",
        "completeness_level": "complete" if valid else completeness_level,
        "lemma_verdicts": lemma_verdicts,
        "verification_report": {
            "summary": str(report.get("summary") or ""),
            "critical_errors": critical_errors,
            "gaps": gaps,
        },
        "repair_hints": "" if valid else repair_hints,
    }


__all__ = ["after_proof_verify", "proof_verify_node"]
