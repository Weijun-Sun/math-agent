"""Standalone checks for the frozen dynamic-skill catalog.

The compact macro state no longer routes or injects skills, so these checks do
not couple the frozen catalog to the active solving workflow.
"""

from experiment.dynamic_skill_trigger_benchmark import TRIGGER_BENCHMARK
from math_agent.agent_algorithms.agents.thinking.dynamic_skills import (
    TRIGGER_TYPES,
    effective_trigger,
    normalize_trigger,
    nudge_for_trigger,
)
from math_agent.agent_algorithms.agents.thinking.macro_control import (
    MACRO_CONTROLLER_SYSTEM_PROMPT,
)


def test_trigger_benchmark_has_positive_and_none_cases() -> None:
    positives = [item for item in TRIGGER_BENCHMARK if item["expected"] != "NONE"]
    negatives = [item for item in TRIGGER_BENCHMARK if item["expected"] == "NONE"]
    assert len(positives) == 8
    assert len(negatives) >= 6
    assert {item["expected"] for item in positives} == set(TRIGGER_TYPES) - {"NONE"}


def test_unknown_or_empty_trigger_is_silent() -> None:
    assert normalize_trigger("") == "NONE"
    assert normalize_trigger("invented_solution") == "NONE"
    assert nudge_for_trigger("NONE") == ""


def test_trigger_is_silent_when_its_skill_fragment_is_unavailable() -> None:
    assert effective_trigger("unknown") == "NONE"
    assert all(effective_trigger(trigger) == trigger for trigger in TRIGGER_TYPES)


def test_skill_catalog_is_generic_and_does_not_leak_a_solution() -> None:
    forbidden = ("20460", "Hamilton", "DP", "recurrence", "generating function")
    for trigger in TRIGGER_TYPES:
        nudge = nudge_for_trigger(trigger)
        assert len(nudge) <= 100 if nudge else True
        assert not any(word in nudge for word in forbidden)


def test_macro_extractor_prompt_has_no_skill_routing_or_benchmark_answer() -> None:
    forbidden = ("20460", "Hamilton", "trigger_type", "skill_nudge")
    assert not any(marker in MACRO_CONTROLLER_SYSTEM_PROMPT for marker in forbidden)
