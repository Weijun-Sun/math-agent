# OpenAI-Math 证明预检节点：用确定性规则拒绝空证明、缺失小问和无效占位文本。
from __future__ import annotations

import re
from typing import Any, Dict

from ..state import NodeResult, merge_solve_state, parsed_problem_from_graph_state, state_value


VACUOUS_PROOFS = {
    "qed",
    "obvious",
    "obviously true",
    "trivial",
    "clearly",
    "显然",
    "易得",
    "同理可得",
    "略",
}


def proof_precheck_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    del agent
    parsed = parsed_problem_from_graph_state(state)
    submissions = [
        item for item in list(state_value(state, "proof_submissions", []) or [])
        if isinstance(item, dict)
    ]
    issues: list[Dict[str, Any]] = []
    by_part = {int(item.get("part_id") or index): item for index, item in enumerate(submissions, start=1)}
    for part in parsed.parts:
        submission = by_part.get(int(part.id))
        if submission is None:
            issues.append({"location": f"part_{part.id}", "issue": "missing proof submission"})
            continue
        proof = _substantive_text(submission.get("proof") or submission.get("content") or "")
        if not proof:
            issues.append({"location": f"part_{part.id}", "issue": "proof is empty"})
            continue
        normalized = re.sub(r"[^\w\u4e00-\u9fff]+", " ", proof.lower()).strip()
        if normalized in VACUOUS_PROOFS or len(proof) < 20:
            issues.append({"location": f"part_{part.id}", "issue": "proof is vacuous or too short"})
        if part.answer_type in {"proof", "construction", "counterexample"} and not str(
            submission.get("statement") or part.target or ""
        ).strip():
            issues.append({"location": f"part_{part.id}", "issue": "proof statement is missing"})

    report = {
        "passed": not issues,
        "issues": issues,
        "checked_parts": len(by_part),
        "expected_parts": len(parsed.parts),
    }
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="proof_precheck",
        proof_precheck=report,
        proof_repair_hint="; ".join(f"{item['location']}: {item['issue']}" for item in issues),
    )
    return {
        "solve_state": solve_state,
        "trace": [{"step": "proof_precheck", "event_type": "proof_prechecked", "content": report}],
    }


def after_proof_precheck(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    report = state_value(state, "proof_precheck", {}) or {}
    return "proof_verify" if isinstance(report, dict) and report.get("passed") else "proof_recover"


def _substantive_text(value: Any) -> str:
    text = str(value or "").strip()
    text = re.sub(r"```[\s\S]*?```", "", text)
    return re.sub(r"\s+", " ", text).strip()


__all__ = ["after_proof_precheck", "proof_precheck_node"]
