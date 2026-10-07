import time

from math_agent.agent_algorithms.workflow import _node


def test_late_completed_request_is_merged_before_deadline_formatting():
    deadline = time.monotonic() + 0.02
    previous = {
        "problem": "P",
        "reasoning_deadline_at": deadline,
        "reasoning_deadline_seconds": 60.0,
        "current_phase": "reasoning",
        "reasoning_messages": [{"role": "user", "content": "P"}],
    }

    def callback(_agent, _state):
        time.sleep(0.04)
        return {
            "solve_state": {
                "reasoning_messages": [
                    {"role": "user", "content": "P"},
                    {"role": "assistant", "content": "late result"},
                ],
                "request_completed": True,
                "request_completed_after_deadline": True,
                "answer": "late result",
            },
            "event_log": [],
        }

    result = _node(None, "reason", callback)({"solve_state": previous})
    state = result["solve_state"]

    assert state["reasoning_messages"][-1]["content"] == "late result"
    assert state["answer"] == "late result"
    assert state["deadline_reached"] is True
    assert state["next_decision"] == "deadline_format_answer"
    assert state["completed_request_after_deadline"] is True
    assert state["stale_after_deadline"] is False
