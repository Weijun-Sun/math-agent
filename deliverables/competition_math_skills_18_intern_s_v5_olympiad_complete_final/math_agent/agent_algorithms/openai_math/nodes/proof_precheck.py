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
    if not submissions:
        issues.append({"location": "answer", "issue": "missing proof submission"})
    else:
        conclusion_ids = [
            str(submission.get("conclusion_id") or "").strip()
            for submission in submissions
        ]
        nonempty_ids = [item for item in conclusion_ids if item]
        if len(nonempty_ids) != len(set(nonempty_ids)):
            issues.append({"location": "dependencies", "issue": "duplicate conclusion_id"})
        requires_dependency_ids = len(submissions) > 1 or any(
            submission.get("depends_on") for submission in submissions
        )
        if requires_dependency_ids and len(nonempty_ids) != len(submissions):
            issues.append(
                {
                    "location": "dependencies",
                    "issue": "multi-step proof requires a non-empty conclusion_id for every step",
                }
            )

        known_ids = set(nonempty_ids)
        seen_ids: set[str] = set()
        for index, submission in enumerate(submissions, start=1):
            location = f"conclusions[{index}]"
            proof = _substantive_text(submission.get("proof") or submission.get("content") or "")
            if not proof:
                issues.append({"location": location, "issue": "proof is empty"})
            else:
                normalized = re.sub(r"[^\w\u4e00-\u9fff]+", " ", proof.lower()).strip()
                if normalized in VACUOUS_PROOFS or len(proof) < 20:
                    issues.append({"location": location, "issue": "proof is vacuous or too short"})
            if parsed.answer_type in {"proof", "construction", "counterexample"} and not str(
                submission.get("statement") or parsed.target or ""
            ).strip():
                issues.append({"location": location, "issue": "proof statement is missing"})

            conclusion_id = conclusion_ids[index - 1]
            dependencies = [
                str(item).strip()
                for item in submission.get("depends_on", []) or []
                if str(item).strip()
            ]
            for dependency in dependencies:
                if dependency not in known_ids:
                    issues.append(
                        {
                            "location": location,
                            "issue": f"unknown proof dependency: {dependency}",
                        }
                    )
                elif dependency == conclusion_id or dependency not in seen_ids:
                    issues.append(
                        {
                            "location": location,
                            "issue": f"dependency must reference an earlier conclusion: {dependency}",
                        }
                    )
            if conclusion_id:
                seen_ids.add(conclusion_id)

        if len(submissions) > 1 and not any(
            conclusion_id == "final" or conclusion_id.startswith("final_part_")
            for conclusion_id in conclusion_ids
        ):
            issues.append(
                {
                    "location": "dependencies",
                    "issue": "multi-step proof requires a final or final_part_* conclusion",
                }
            )

    report = {
        "passed": not issues,
        "issues": issues,
        "checked_answers": len(submissions),
        "expected_answers": len(submissions) if submissions else 1,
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
