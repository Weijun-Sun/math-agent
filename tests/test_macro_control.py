from __future__ import annotations

from types import SimpleNamespace
import time

from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.state import initial_solve_state
from math_agent.agent_algorithms.agents.thinking.macro_control import (
    MacroControllerAgent,
    merge_macro_state,
    parse_macro_state,
    render_macro_state,
)
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import (
    after_length_postprocess,
    after_material_coverage,
    after_reason,
    macro_control_node,
)


MACRO_RESPONSE = """
<macro_state>
  <working_conclusions>
    <item>The graph has 60 vertices.</item>
    <item>The prior uniqueness claim was retracted by a counterexample.</item>
  </working_conclusions>
  <candidate_answer>27</candidate_answer>
  <failed_routes>
    <item>Assuming one fixed column order failed because n=4 has a legal revisit.</item>
  </failed_routes>
  <unfinished>
    <item>Count every remaining interface state.</item>
  </unfinished>
  <core_bottleneck>Whether the state representation covers every legal path.</core_bottleneck>
  <candidate_strategies>
    <item>Continue the finite-state recurrence already proposed.</item>
  </candidate_strategies>
</macro_state>
""".strip()


class _Client:
    def __init__(self, content: str = MACRO_RESPONSE) -> None:
        self.content = content
        self.requests: list[dict] = []

    def chat(self, **kwargs):
        self.requests.append(kwargs)
        return {
            "choices": [
                {"message": {"content": self.content}, "finish_reason": "stop"}
            ]
        }


def _truncated_state(*, previous: dict | None = None) -> dict:
    state = initial_solve_state({})
    now = time.monotonic()
    state.update(
        {
            "problem": "P",
            "reasoning_messages": [
                {"role": "system", "content": "S"},
                {"role": "user", "content": "P"},
                {"role": "assistant", "content": "truncated prefix"},
            ],
            "last_clean_prefix": "A counterexample retracts the uniqueness claim.",
            "finish_reason": "length",
            "used_reasoning_rounds": 2,
            "reasoning_started_at": now,
            "reasoning_deadline_at": now + 300,
            "macro_state": dict(previous or {}),
        }
    )
    return state


def test_macro_parser_accepts_only_complete_six_field_xml() -> None:
    parsed = parse_macro_state(MACRO_RESPONSE)

    assert parsed is not None
    assert set(parsed) == {
        "working_conclusions",
        "candidate_answer",
        "failed_routes",
        "unfinished",
        "core_bottleneck",
        "candidate_strategies",
    }
    assert parsed["candidate_answer"] == "27"
    assert len(parsed["working_conclusions"]) == 2
    assert parse_macro_state("<macro_state><unfinished>NONE</unfinished></macro_state>") is None
    assert parse_macro_state(f"```xml\n{MACRO_RESPONSE}\n```") is None


def test_macro_parser_does_not_promote_unresolved_claims() -> None:
    raw = """
<macro_state>
  <working_conclusions>
    <item>The candidate value p=1/27 may be correct, but it still needs verification.</item>
    <item>The graph has 12 vertices.</item>
  </working_conclusions>
  <candidate_answer>1/27</candidate_answer>
  <failed_routes><item>NONE</item></failed_routes>
  <unfinished><item>Determine the final count.</item></unfinished>
  <core_bottleneck>Verify p.</core_bottleneck>
  <candidate_strategies><item>Recompute p.</item></candidate_strategies>
</macro_state>
"""

    parsed = parse_macro_state(raw)

    assert parsed is not None
    assert parsed["working_conclusions"] == ["The graph has 12 vertices."]
    assert any("p=1/27" in item for item in parsed["unfinished"])


def test_macro_parser_recovers_repeated_list_open_tags_from_thinking_output() -> None:
    raw = """
<macro_state>
<working_conclusions><item>The graph has 60 vertices.</item>
<working_conclusions><item>The total count is 27.</item>
</working_conclusions>
<candidate_answer>27</candidate_answer>
<failed_routes><item>NONE</item></failed_routes>
<unfinished><item>Compute the remaining probability.</item></unfinished>
<core_bottleneck>Compute the remaining probability.</core_bottleneck>
<candidate_strategies><item>Enumerate the finite cases.</item></candidate_strategies>
</macro_state>
"""

    parsed = parse_macro_state(raw)

    assert parsed is not None
    assert parsed["working_conclusions"] == [
        "The graph has 60 vertices.",
        "The total count is 27.",
    ]


def test_macro_merge_replaces_corrected_state_and_none_clears_lists() -> None:
    previous = {
        "working_conclusions": ["The uniqueness claim is true."],
        "candidate_answer": "11",
        "failed_routes": [],
        "unfinished": ["Prove uniqueness."],
        "core_bottleneck": "Prove uniqueness.",
        "candidate_strategies": ["Extend the uniqueness proof."],
    }
    corrected = parse_macro_state(MACRO_RESPONSE)
    assert corrected is not None

    merged = merge_macro_state(previous, corrected)

    assert "The uniqueness claim is true." not in merged["working_conclusions"]
    assert merged["candidate_answer"] == "27"
    assert merged["failed_routes"] == corrected["failed_routes"]
    assert merge_macro_state(previous, {"unfinished": "NONE"})["unfinished"] == []
    assert (
        merge_macro_state(previous, {"candidate_answer": "NONE"})[
            "candidate_answer"
        ]
        == "NONE"
    )


def test_rendered_macro_state_contains_only_the_six_fields() -> None:
    rendered = render_macro_state(parse_macro_state(MACRO_RESPONSE))

    assert parse_macro_state(rendered) is not None
    assert "<candidate_answer>27</candidate_answer>" in rendered
    assert "<chosen_next_step>" not in rendered
    assert "<trigger_type>" not in rendered


def test_macro_agent_uses_fast_mode_2048_and_only_state_plus_prefix() -> None:
    client = _Client()
    config = AgentConfig()
    result = MacroControllerAgent(client, config).update(
        problem="must not be copied",
        initial_modeling="must not be copied",
        previous_state={},
        recent_evidence="the truncated prefix",
        coverage_feedback={"missing": "must not be copied"},
        budget={"remaining": 10},
    )

    assert result["core_bottleneck"].startswith("Whether")
    request = client.requests[0]
    assert request["thinking_mode"] is False
    assert request["max_tokens"] == 2048
    assert config.macro_controller_backend == "llm"
    assert config.macro_controller_timeout_seconds == 200
    user_input = request["messages"][1]["content"]
    assert "<previous_macro_state>" in user_input
    assert "<truncated_history>the truncated prefix</truncated_history>" in user_input
    assert "must not be copied" not in user_input


def test_macro_node_updates_state_without_mutating_reasoner_messages() -> None:
    client = _Client()
    config = AgentConfig()
    state = _truncated_state()
    messages = list(state["reasoning_messages"])

    result = macro_control_node(
        SimpleNamespace(client=client, config=config),
        {"problem": "P", "solve_state": state},
    )
    updated = result["solve_state"]

    assert updated["reasoning_messages"] == messages
    assert updated["macro_checkpoint_count"] == 1
    assert updated["macro_state"]["failed_routes"]
    assert client.requests[0]["messages"][1]["content"].count("truncated prefix") == 0
    assert "A counterexample retracts" in client.requests[0]["messages"][1]["content"]


def test_same_truncated_prefix_does_not_trigger_macro_twice() -> None:
    client = _Client()
    config = AgentConfig()
    state = _truncated_state()
    first = macro_control_node(
        SimpleNamespace(client=client, config=config),
        {"problem": "P", "solve_state": state},
    )

    assert after_length_postprocess(
        SimpleNamespace(config=config),
        {"solve_state": first["solve_state"]},
    ) == "reason"


def test_invalid_macro_xml_preserves_previous_state_and_main_flow() -> None:
    previous = parse_macro_state(MACRO_RESPONSE)
    assert previous is not None
    state = _truncated_state(previous=previous)

    result = macro_control_node(
        SimpleNamespace(client=_Client("not xml"), config=AgentConfig()),
        {"problem": "P", "solve_state": state},
    )

    assert result["solve_state"]["macro_state"] == previous
    assert result["solve_state"]["macro_controller_failures"] == 1
    assert result["solve_state"]["next_decision"] == "reason"


def test_macro_routing_is_limited_to_length_continuation() -> None:
    agent = SimpleNamespace(config=AgentConfig())
    state = _truncated_state()

    first_stop = {**state, "finish_reason": "stop", "used_reasoning_rounds": 1}
    assert after_reason(agent, {"solve_state": first_stop}) == "reason"
    assert after_reason(agent, {"solve_state": state}) == "length_postprocess"
    assert after_length_postprocess(agent, {"solve_state": state}) == "macro_control"

    insufficient = {**state, "coverage_status": "insufficient"}
    unavailable = {**state, "coverage_status": "unavailable"}
    assert after_material_coverage(agent, {"solve_state": insufficient}) == "reason"
    assert after_material_coverage(agent, {"solve_state": unavailable}) == "reason"
