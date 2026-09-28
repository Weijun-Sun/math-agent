from __future__ import annotations

from math_agent.agent_algorithms.agents.thinking.solving_state_maintainer.problem_modeling_agent import (
    extract_problem_modeling_raw,
)


def test_modeling_extractor_keeps_original_text_and_stops_before_derivation() -> None:
    raw = (
        "We count ordered paths in the finite graph.\n\n"
        "Let each grid point be a vertex and preserve the directed horizontal edges.\n\n"
        "Now compute the cases and derive the final answer.\n\n"
        "The answer is 42."
    )
    extracted = extract_problem_modeling_raw(raw)

    assert extracted == raw.split("\n\nNow compute")[0]
    assert extracted in raw
    assert "42" not in extracted


def test_modeling_extractor_drops_meta_paragraphs_without_llm_rewriting() -> None:
    raw = (
        "Let me think about this problem.\n\n"
        "We need to count ordered pairs with 0 <= x < 10.\n\n"
        "Consider residues modulo 10."
    )
    extracted = extract_problem_modeling_raw(raw)

    assert extracted == "We need to count ordered pairs with 0 <= x < 10.\n\nConsider residues modulo 10."
