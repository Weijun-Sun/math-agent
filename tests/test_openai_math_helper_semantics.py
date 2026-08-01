from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.nodes.execute import _progress_steps_from_results
from math_agent.agent_algorithms.openai_math.reasoning.progress_context import build_message_context
from math_agent.agent_algorithms.openai_math.state import commit_tool_evidence, initial_solve_state


def _message_context_for_helper_result(result_status: str):
    solve_state = initial_solve_state({})
    usable = result_status == "success"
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


def test_successful_helper_result_is_usable_without_verification():
    context = _message_context_for_helper_result("success")

    assert context["M_compact"]["usable_results"] == [
        {
            "tool_id": "tool_001",
            "source": "solve_local_goal",
            "status": "llm_returned",
            "result_status": "success",
            "usable": True,
            "subproblem": "solve the local claim",
            "content": "local conclusion",
        }
    ]
    assert context["M_compact"]["unverified_results"] == []


def test_uncertain_helper_result_remains_unusable():
    context = _message_context_for_helper_result("uncertain")

    assert context["M_compact"]["usable_results"] == []
    assert context["M_compact"]["unverified_results"][0]["result_status"] == "uncertain"
    assert context["M_compact"]["unverified_results"][0]["usable"] is False
    assert context["M_compact"]["unverified_results"][0]["subproblem"] == "solve the local claim"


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
    assert progress[0]["usable"] is True
    assert progress[0]["result"] == "claim holds"
