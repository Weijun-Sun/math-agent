from types import SimpleNamespace
from unittest.mock import patch

from math_agent.agent_algorithms.agents.thinking.finalizer_agent import (
    _final_answer_text, _usable_answer, format_answer_node,
)
from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.state import initial_solve_state


def test_display_math_is_not_replaced_by_its_closing_delimiter():
    assert _final_answer_text("$$T(m)=-2(m-1)\n$$") == "T(m)=-2(m-1)"
    assert _final_answer_text("\\[\n1/2\n\\]") == "1/2"


def test_multiline_matrix_or_family_keeps_all_parts():
    matrix = r"\begin{pmatrix}1&2\\3&4\end{pmatrix}"
    assert _final_answer_text(matrix) == matrix
    family = "a=1\nb=2"
    assert _final_answer_text("$$\n" + family + "\n$$") == family
    assert _final_answer_text(r"\boxed{\frac{1}{2}}") == r"\boxed{\frac{1}{2}}"
    assert _usable_answer(r"\emptyset") == r"\emptyset"
    assert not _usable_answer("$$")
    assert not _usable_answer(r"\boxed{}")


def test_formatter_retains_the_real_correct_symbolic_candidate():
    state = initial_solve_state({})
    state.update(coverage_status="sufficient", reasoning_messages=[
        {"role": "assistant", "content": "Candidate answer: T(m)=-2(m-1)"},
    ])
    agent = SimpleNamespace(client=SimpleNamespace(), config=AgentConfig())
    with patch("math_agent.agent_algorithms.agents.thinking.finalizer_agent._run_formatter_request",
               return_value="<answer>\n$$T(m)=-2(m-1)\n$$\n</answer>"):
        result = format_answer_node(agent, {"problem": "Find T(m)", "solve_state": state})
    assert result["solve_state"]["formatted_answer"] == "T(m)=-2(m-1)"
