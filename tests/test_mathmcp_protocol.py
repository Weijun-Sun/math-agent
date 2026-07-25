from __future__ import annotations

from math_agent.answering import compiler as answer_compiler
from math_agent.mathmcp import protocol as mcp
from math_agent.mathmcp import ClaimVerifier, ERROR_CODES, MathMCPState, ProblemResource


def test_extract_json_object_prefers_outer_policy_json() -> None:
    text = """
    tool log: {"tool_name":"limit_expr","status":"success","result":"1"}
    policy: {"action":"call_tools","decision_summary":"outer","tool_requests":[{"id":"t1","tool_name":"hessian_matrix","arguments":{}}]}
    """
    data = mcp.extract_json_object(text)
    assert isinstance(data, dict)
    assert data["action"] == "call_tools"
    assert data["decision_summary"] == "outer"
    assert data["tool_requests"][0]["tool_name"] == "hessian_matrix"


def test_normalize_policy_action_aliases_submit_candidate_to_submit_answer() -> None:
    assert mcp.normalize_policy_action({"action": "submit_candidate"}, []) == "submit_answer"
    assert mcp.normalize_policy_action({"candidate_answer": "42"}, []) == "submit_answer"
    assert mcp.normalize_policy_action({"action": "call_tools"}, [{"tool_name": "limit_expr"}]) == "call_tools"


def test_evidence_gate_blocks_until_required_tools_are_seen() -> None:
    required = ["critical_points", "hessian_matrix"]
    claims = [
        {
            "part_id": 1,
            "claim_type": "calculus_computation",
            "conclusion": "(0,0)",
            "evidence": "",
        }
    ]

    blocked = mcp.evidence_gate(route_required_evidence=required, tool_feedback=[], claims=claims)
    assert blocked["blocked"] is True
    assert blocked["missing"] == required

    unblocked = mcp.evidence_gate(
        route_required_evidence=required,
        tool_feedback=[
            {"tool_name": "critical_points", "status": "success"},
            {"tool_name": "hessian_matrix", "status": "success"},
        ],
        claims=claims,
    )
    assert unblocked["blocked"] is False
    assert unblocked["missing"] == []


def test_infer_claim_type_uses_route_hint() -> None:
    assert mcp.infer_claim_type("find the answer", route_subfield="derivatives_extrema") == "calculus_computation"


def test_compile_from_verified_claims_prefers_verified_claims_only() -> None:
    artifact, event = answer_compiler.compile(
        problem={"idx": 1},
        claims=[
            {"part_id": 1, "status": "complete", "claim_type": "numeric", "conclusion": "2", "evidence": "tool"},
            {"part_id": 2, "status": "complete", "claim_type": "numeric", "conclusion": "-3", "evidence": "tool"},
        ],
        route={"answer_format": "multi_part", "part_count": 2, "is_multi_part": True},
    )
    assert artifact["source"] == "verified_claims"
    assert artifact["answer"] == "1. 2\n2. -3"
    assert event["step"] == "answer_compiler_verified_claims"


def test_build_observation_and_claim_require_matching_evidence() -> None:
    observation = mcp.build_observation(
        request_id="tool_1",
        source={"type": "tool", "name": "critical_points"},
        status="success",
        result="(0,0)",
        result_type="set",
    ).to_dict()
    claim = mcp.build_claim(
        part_id=1,
        content="(0,0)",
        claim_type="calculus_computation",
        role="computed",
        evidence_refs=[observation["observation_id"]],
        status="verified",
    ).to_dict()
    state = {"observations": {observation["observation_id"]: observation}, "claims": {}}
    assert mcp.validate_claim(claim, state) is True


def test_consume_budget_updates_remaining_budget() -> None:
    state = {
        "max_tool_calls": 4,
        "used_tool_calls": 1,
        "max_reasoning_rounds": 3,
        "used_reasoning_rounds": 2,
        "max_reroutes": 1,
        "used_reroutes": 0,
    }
    updated = mcp.consume_budget(state, "tool_calls", 2)
    assert updated["used_tool_calls"] == 3
    assert updated["remaining_budget"]["tool_calls"] == 1


def test_mathmcp_package_exports_core_objects() -> None:
    state = MathMCPState(problem_spec={"idx": 7, "raw_problem": "x"})
    assert state.problem_spec["idx"] == 7
    assert "MISSING_REQUIRED_EVIDENCE" in ERROR_CODES
    verifier = ClaimVerifier()
    report = verifier.verify(required_evidence=[], tool_feedback=[], claims=[])
    assert report["blocked"] is False

