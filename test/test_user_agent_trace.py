"""The compact trace references mathematical text stored in solver messages."""
from math_agent.agent_algorithms.state import render_trace


def test_trace_uses_references_without_duplicating_raw_reasoning():
    text = "A complete mathematical derivation."
    events = [
        {"stage": "reason", "event_type": "reason_finished", "content": {"round": 2, "output": text}},
        {"stage": "initial_reason", "event_type": "initial_modeling_extracted", "content": {"content": text}},
    ]
    trace = render_trace(events)
    assert trace[0]["content"]["assistant_message_ref"] == "reasoning_round_0002"
    assert trace[0]["content"]["output_chars"] == len(text)
    assert trace[1]["content"]["problem_modeling_ref"] == "problem_modeling"
    assert "output" not in trace[0]["content"]
    assert "content" not in trace[1]["content"]
    assert events[0]["content"]["output"] == text
