from types import SimpleNamespace

from math_agent.schemas import ParsedProblem, RouteDecision
from math_agent.skills import apply_skill_route, route_skill


def test_skill_router_uses_deterministic_metadata_before_llm() -> None:
    response = SimpleNamespace(
        content=(
            '{"skill_name":"discrete-mathematics","confidence":0.96,'
            '"reason":"the problem asks about graph structures"}'
        ),
        was_truncated=False,
    )
    calls: list[dict] = []

    def router(prompt, **kwargs):
        calls.append({"prompt": prompt, **kwargs})
        return response

    decision = route_skill(
        "Determine the number of spanning trees of a graph.",
        router_llm=router,
        use_llm=True,
    )

    assert decision.skill_name == "discrete-mathematics"
    assert decision.method == "llm_semantic"
    assert len(calls) == 3
    assert "discrete-mathematics" in calls[0]["prompt"]
    assert "description" in calls[0]["prompt"]
    assert "when_to_use" in calls[0]["prompt"]
    assert "when_not_to_use" in calls[0]["prompt"]
    assert '"routing_level": "category"' in calls[0]["prompt"]
    assert '"routing_level": "topic under discrete-mathematics"' in calls[1]["prompt"]
    assert '"routing_level": "method Skill under discrete-mathematics"' in calls[2]["prompt"]
    assert len(decision.retrieval_candidates or []) == 10
    assert decision.topic_name
    assert "trees_spanning_structures.md" in decision.reference_files


def test_skill_router_uses_deterministic_fallback_without_router_llm() -> None:
    decision = route_skill(
        "Determine the number of spanning trees of a graph.",
        use_llm=True,
        router_llm=None,
    )

    assert decision.skill_name == "discrete-mathematics"
    assert decision.method == "deterministic"


def test_skill_router_retrieves_finite_process_references() -> None:
    decision = route_skill(
        "Let n coins show heads or tails. If there are k heads, flip the k-th coin; "
        "show that the process terminates and determine the average number of steps.",
        use_llm=False,
    )

    assert decision.skill_name == "discrete-mathematics"
    assert decision.method == "deterministic"
    assert "proof-methods.md" in decision.reference_files
    assert "recurrence_generating_asymptotics.md" in decision.reference_files


def test_skill_router_uses_llm_only_for_ambiguous_candidates() -> None:
    response = SimpleNamespace(
        content=(
            '{"skill_name":"abstract-algebra","confidence":0.8,'
            '"reason":"the candidate is an algebra problem"}'
        ),
        was_truncated=False,
    )
    calls: list[dict] = []

    def router(prompt, **kwargs):
        calls.append({"prompt": prompt, **kwargs})
        return response

    decision = route_skill(
        "Solve this problem.",
        router_llm=router,
        use_llm=True,
        subject_hint="general",
        category_hint="general",
    )

    assert decision.skill_name == "abstract-algebra"
    assert decision.method == "llm_semantic"
    assert len(calls) == 3
    assert "candidates" in calls[0]["prompt"]
    assert "solve_code_agent" not in calls[0]["prompt"]
    assert "when_not_to_use" in calls[1]["prompt"]
    assert "derived_skill_name" in calls[2]["prompt"]


def test_invalid_llm_skill_selection_falls_back_to_deterministic_result() -> None:
    response = SimpleNamespace(
        content='{"skill_name":"not-a-real-skill","confidence":1.0}',
        was_truncated=False,
    )

    decision = route_skill(
        "Solve this problem.",
        router_llm=lambda *args, **kwargs: response,
        use_llm=True,
        subject_hint="general",
        category_hint="general",
    )

    assert decision.method == "deterministic_fallback"
    assert decision.skill_name in decision.candidates


def test_applying_skill_route_does_not_change_tools_or_workflow_fields() -> None:
    route = RouteDecision(
        subject="general",
        subfield="general",
        tools=["solve_local_goal"],
        task_type="compute",
    )
    decision = route_skill(
        "Determine the number of spanning trees of a graph.",
        parsed=ParsedProblem(problem_type="general"),
        use_llm=False,
    )

    updated = apply_skill_route(route, decision)

    assert updated.skill_name == "discrete-mathematics"
    assert updated.tools == ["solve_local_goal"]
    assert updated.task_type == "compute"
    assert updated.methods == []
    assert updated.skill_topic
    assert updated.skill_topic_candidates


def test_skill_router_uses_top_ten_metadata_then_reranks_topic() -> None:
    responses = iter(
        [
            SimpleNamespace(
                content='{"skill_name":"discrete-mathematics","confidence":0.9}',
                was_truncated=False,
            ),
            SimpleNamespace(
                content='{"topic_name":"discrete_trees_spanning_structures","confidence":0.9}',
                was_truncated=False,
            ),
            SimpleNamespace(
                content='{"derived_skill_name":"finite-state-counting","confidence":0.9}',
                was_truncated=False,
            ),
        ]
    )
    calls: list[str] = []

    def router(prompt, **kwargs):
        calls.append(prompt)
        return next(responses)

    decision = route_skill(
        "For a connected graph, determine the number of spanning trees.",
        router_llm=router,
    )

    assert decision.skill_name == "discrete-mathematics"
    assert decision.topic_name == "discrete_trees_spanning_structures"
    assert len(decision.retrieval_candidates or []) == 10
    assert len(decision.topic_candidates or []) == 10
    assert decision.derived_skill == "finite-state-counting"
    assert len(decision.derived_skill_candidates or []) <= 10
    assert all("when_to_use" in prompt and "when_not_to_use" in prompt for prompt in calls)


def test_skill_router_selects_a_lazy_derived_method_skill() -> None:
    decision = route_skill(
        "Count finite configurations with local restrictions using a compact state and a recurrence.",
        use_llm=False,
    )

    assert decision.skill_name == "discrete-mathematics"
    assert decision.derived_skill
    assert decision.derived_skill in (decision.derived_skill_candidates or [])
    assert any(item["level"] == "derived_method" for item in decision.routing_trace or [])
