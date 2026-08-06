from __future__ import annotations

from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.answering.compiler import (
    compile_from_verified_conclusions,
)


def test_single_part_final_answer_preserves_all_verified_step_results() -> None:
    proof = "The nonnegative integer potential decreases by one, so the process terminates."
    value = "The average value is n(n+1)/4."

    artifact, event = compile_from_verified_conclusions(
        conclusions=[
            {
                "part_id": 1,
                "content": proof,
                "status": "verified",
                "tool_ids": ["proof_evidence"],
            },
            {
                "part_id": 2,
                "content": value,
                "status": "verified",
                "tool_ids": ["calculation_evidence"],
            },
        ],
        route=SimpleNamespace(part_count=1, is_multi_part=False),
        parsed=SimpleNamespace(
            parts=[],
            part_count=1,
            answer_type="expression",
            root_goal_spec={"answer_type": "proof_and_expression"},
        ),
    )

    assert artifact["answer"] == f"{proof}\n\n{value}"
    assert artifact["answer_valid"] is True
    assert artifact["duplicate_parts"] == []
    assert artifact["parts"][0]["tool_ids"] == [
        "proof_evidence",
        "calculation_evidence",
    ]
    assert event["content"]["source"] == "verified_conclusions"
