from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.nodes.execute import (
    _filter_failed_retries,
    _progress_steps_from_results,
    _request_key,
)
from math_agent.agent_algorithms.openai_math.nodes.verify_complete import (
    _has_usable_root_closure,
    _needs_final_llm_review,
)
from math_agent.agent_algorithms.openai_math.nodes.verify_step import _root_goal_closure
from math_agent.agent_algorithms.openai_math.reasoning.progress_context import build_message_context
from math_agent.agent_algorithms.openai_math.state import commit_tool_evidence, initial_solve_state


def _message_context_for_helper_result(result_status: str):
    solve_state = initial_solve_state({})
    usable = False
    solve_state, _ = commit_tool_evidence(
        solve_state,
        request_id="request_1",
        source={"type": "tool", "name": "solve_local_goal"},
        status="llm_returned",
        result={"result": "local conclusion", "status": result_status},
        subproblem="solve the local claim",
        result_type="structured_result",
        verified=False,
        usable=usable,
        result_status=result_status,
    )
    return build_message_context(
        {"problem": "test problem", "solve_state": solve_state},
        parsed=SimpleNamespace(
            problem_type="test",
            subfield_candidates=[],
            variables=[],
            conditions=[],
            target="test target",
            domain="",
            answer_type="",
        ),
        route=SimpleNamespace(subject="test", subfield="", methods=[], fallback_methods=[], rules=[]),
        rule_context=SimpleNamespace(applicable_rules=[], forbidden_steps=[]),
        active_tools=["solve_local_goal"],
    )


def test_successful_helper_result_is_candidate_without_verification():
    context = _message_context_for_helper_result("success")

    assert context["P_solving_steps"] == []
    assert "R_recent" in context


def test_tool_evidence_records_step_and_request_fingerprint() -> None:
    solve_state = initial_solve_state({})
    solve_state, record = commit_tool_evidence(
        solve_state,
        request_id="request_1",
        step_id="step_7",
        request_key="solve_local_goal:request_1",
        source={"type": "tool", "name": "solve_local_goal"},
        status="llm_returned",
        result={"result": "candidate", "status": "success"},
        verified=False,
        usable=False,
    )

    assert record["step_id"] == "step_7"
    assert record["request_key"] == "solve_local_goal:request_1"
    assert solve_state["tool_evidence"][record["tool_id"]]["step_id"] == "step_7"


def test_failed_request_filter_is_scoped_to_current_step() -> None:
    request = {
        "id": "request_2",
        "tool_name": "solve_local_goal",
        "arguments": {"local_goal": "prove the claim"},
    }
    key = _request_key(request)
    state = {
        "solve_state": {
            "tool_evidence": {
                "tool_1": {
                    "step_id": "step_1",
                    "request_key": key,
                    "status": "failed",
                    "retryable": False,
                }
            }
        }
    }

    executable, blocked = _filter_failed_retries(
        [request], state, step_id="step_2"
    )
    assert executable == [request]
    assert blocked == []

    executable, blocked = _filter_failed_retries(
        [request], state, step_id="step_1"
    )
    assert executable == []
    assert blocked[0]["error_type"] == "duplicate_failed_request"
    assert blocked[0]["executed"] is False


def test_uncertain_helper_result_remains_unusable():
    context = _message_context_for_helper_result("uncertain")

    assert context["P_solving_steps"] == []
    assert context["R_recent"]["rounds"][0]["steps"][0]["status"] == "llm_returned"
    assert context["R_recent"]["rounds"][0]["steps"][0]["result"] == "local conclusion"


def test_recent_context_keeps_only_two_rounds():
    solve_state = initial_solve_state({})
    solve_state["solve_progress"] = [
        {
            "step": 1,
            "round_id": 1,
            "goal": "first",
            "input": "a",
            "result": "r1",
            "status": "success",
            "usable": True,
        },
        {
            "step": 2,
            "round_id": 2,
            "goal": "second",
            "input": "b",
            "result": "r2",
            "status": "failed",
            "error": "timeout",
        },
        {
            "step": 3,
            "round_id": 3,
            "goal": "third",
            "input": "c",
            "result": "r3",
            "status": "success",
            "usable": True,
        },
    ]
    context = build_message_context(
        {"problem": "test problem", "solve_state": solve_state},
        parsed=SimpleNamespace(problem_type="test", subfield_candidates=[], variables=[], conditions=[], target="", domain="", answer_type=""),
        route=SimpleNamespace(subject="test", subfield="", methods=[], fallback_methods=[], rules=[]),
        rule_context=SimpleNamespace(applicable_rules=[], forbidden_steps=[]),
        active_tools=[],
    )

    assert [item["round_id"] for item in context["R_recent"]["rounds"]] == [2, 3]
    assert context["P_solving_steps"] == [
        {"step_id": 1, "goal": "first", "input": "a", "result": "r1"},
        {"step_id": 3, "goal": "third", "input": "c", "result": "r3"},
    ]


def test_recent_progress_exposes_helper_result_semantics():
    progress = _progress_steps_from_results(
        [
            {
                "id": "request_1",
                "tool_name": "solve_local_goal",
                "arguments": {"local_goal": "prove the local claim"},
            }
        ],
        [
            {
                "request_id": "request_1",
                "tool_name": "solve_local_goal",
                "status": "llm_returned",
                "result": {"result": "claim holds", "status": "success"},
            }
        ],
    )

    assert progress[0]["status"] == "llm_returned"
    assert progress[0]["result_status"] == "success"
    # A model-assisted helper result is evidence/candidate only. It must not
    # become a premise before deterministic or verifier admission.
    assert progress[0]["usable"] is False
    assert progress[0]["result"] == "claim holds"


def test_root_goal_closure_does_not_treat_a_minor_as_the_answer():
    state = {
        "root_goal_spec": {
            "target_object": "G",
            "target_predicate": "spanning_tree_count",
            "relation": "equals",
            "value": "?",
            "answer_type": "number",
        },
        "fact_ledger": {
            "f_minor": {
                "status": "verified",
                "active": True,
                "statement": "det(L_minor)=75",
            }
        },
    }
    assert _root_goal_closure(state, None, [])["status"] == "CANDIDATE_NOT_CLOSED"


def test_root_goal_closure_requires_a_verified_target_claim():
    state = {
        "root_goal_spec": {
            "target_object": "G",
            "target_predicate": "spanning_tree_count",
            "relation": "equals",
            "value": "?",
            "answer_type": "number",
        },
        "fact_ledger": {
            "f_root": {
                "status": "verified",
                "active": True,
                "statement": "tau(G) = 75; exact principal-minor determinant",
                "provenance": {"method": "deterministic_tool"},
            }
        },
    }
    assert _root_goal_closure(state, None, [])["status"] == "ROOT_GOAL_CLOSED"


def test_generic_value_predicate_does_not_close_on_one_fixed_example() -> None:
    state = {
        "root_goal_spec": {
            "target_predicate": "value",
            "relation": "equals",
            "value": "?",
            "answer_type": "expression",
        },
        "parsed": {"target": "determine N(n) for all n >= 2"},
        "fact_ledger": {
            "f_example": {
                "status": "verified",
                "active": True,
                "statement": "N(3)=3 and the coordinate values are distinct",
            }
        },
    }

    closure = _root_goal_closure(state, None, [])

    assert closure["status"] == "CANDIDATE_NOT_CLOSED"
    assert closure["missing"] == ["specific_root_target_claim"]


def test_root_goal_closure_can_combine_connection_and_value_facts():
    state = {
        "root_goal_spec": {
            "target_object": "G",
            "target_predicate": "spanning_tree_count",
            "relation": "equals",
            "value": "?",
            "answer_type": "number",
        },
        "fact_ledger": {
            "f_connection": {
                "status": "verified",
                "active": True,
                "statement": "Matrix-Tree theorem gives tau(G)=det(L_minor)",
            },
            "f_value": {
                "status": "verified",
                "active": True,
                "statement": "det(L_minor)=75",
            },
        },
    }
    closure = _root_goal_closure(state, None, [])
    assert closure["status"] == "ROOT_GOAL_CLOSED"
    assert set(closure["fact_ids"]) == {"f_connection", "f_value"}


def test_final_review_does_not_skip_for_a_numeric_intermediate_fact() -> None:
    state = {
        "root_goal_status": "ROOT_GOAL_CLOSED",
        "root_goal_spec": {
            "target_object": "G",
            "target_predicate": "spanning_tree_count",
            "answer_type": "number",
        },
        "root_goal_closure": {
            "status": "CANDIDATE_NOT_CLOSED",
            "fact_ids": ["f_minor"],
            "missing": ["verified_matrix_tree_connection"],
        },
        "fact_ledger": {
            "f_minor": {
                "status": "verified",
                "active": True,
                "statement": "det(L_minor)=75",
            }
        },
    }

    assert _has_usable_root_closure(state) is False
    assert _needs_final_llm_review(None, state) is True


def test_final_review_can_skip_for_a_verified_root_closure_chain() -> None:
    state = {
        "root_goal_status": "ROOT_GOAL_CLOSED",
        "root_goal_spec": {
            "target_object": "G",
            "target_predicate": "spanning_tree_count",
            "answer_type": "number",
        },
        "root_goal_closure": {
            "status": "ROOT_GOAL_CLOSED",
            "fact_ids": ["f_connection", "f_value"],
            "missing": [],
            "derived_claim": "tau(G) = 75",
        },
        "fact_ledger": {
            "f_connection": {
                "status": "verified",
                "active": True,
                "statement": "Matrix-Tree theorem gives tau(G)=det(L_minor)",
            },
            "f_value": {
                "status": "verified",
                "active": True,
                "statement": "det(L_minor)=75",
            },
        },
        "unresolved_obligations": [],
    }

    assert _has_usable_root_closure(state) is True
    assert _needs_final_llm_review(None, state) is False


def test_proof_root_closure_does_not_require_a_numeric_answer() -> None:
    state = {
        "root_goal_spec": {"target_predicate": "termination", "answer_type": "proof"},
        "root_goal_closure": {
            "status": "ROOT_GOAL_CLOSED",
            "fact_ids": ["f_proof"],
            "missing": [],
        },
        "fact_ledger": {
            "f_proof": {
                "status": "verified",
                "active": True,
                "statement": "The process terminates for every initial configuration.",
            }
        },
        "unresolved_obligations": [],
    }

    assert _has_usable_root_closure(state) is True


def test_proof_and_expression_closure_requires_the_expression() -> None:
    state = {
        "root_goal_spec": {
            "target_predicate": "termination_and_average",
            "answer_type": "proof_and_expression",
        },
        "root_goal_closure": {
            "status": "ROOT_GOAL_CLOSED",
            "fact_ids": ["f_proof"],
            "missing": [],
        },
        "fact_ledger": {
            "f_proof": {
                "status": "verified",
                "active": True,
                "statement": "The process terminates for every initial configuration.",
            }
        },
        "unresolved_obligations": [],
    }

    assert _has_usable_root_closure(state) is False
