from types import SimpleNamespace
import time

from experiment.dynamic_skill_trigger_benchmark import TRIGGER_BENCHMARK
from math_agent.agent_algorithms.agents.thinking.dynamic_skills import (
    SKILL_NUDGES,
    TRIGGER_TYPES,
    effective_trigger,
    normalize_trigger,
    nudge_for_trigger,
)
from math_agent.agent_algorithms.agents.thinking.macro_control import (
    MACRO_CONTROLLER_SYSTEM_PROMPT,
    merge_macro_state,
    parse_macro_state,
)
from math_agent.agent_algorithms.agents.thinking.reason_agent import _controller_state_prompt
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import macro_control_node
from math_agent.agent_algorithms.state import initial_solve_state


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
    forbidden = ("20460", "Hamilton", "DP", "递推", "生成函数", "定理")
    for trigger in TRIGGER_TYPES:
        nudge = nudge_for_trigger(trigger)
        assert len(nudge) <= 100 if nudge else True
        assert not any(word in nudge for word in forbidden)


def test_controller_examples_do_not_contain_benchmark_specific_math() -> None:
    forbidden = ("Hamilton", "20460", "n=20", "x+1 mod n", "有限状态 DP", "列连续性")
    assert not any(marker in MACRO_CONTROLLER_SYSTEM_PROMPT for marker in forbidden)


def test_macro_parser_defaults_to_none_for_legacy_controller_output() -> None:
    raw = """
    <macro_state>
    <representation>NONE</representation><bottleneck>NONE</bottleneck>
    <proof_gate>not_applicable</proof_gate><falsification_test>NONE</falsification_test>
    <compression>NONE</compression><chosen_next_step>NONE</chosen_next_step>
    <done_when>NONE</done_when><progress>limited</progress><complexity>stable</complexity>
    <premise_audit>NONE</premise_audit><candidate_answer>NONE</candidate_answer>
    <sufficiency>not_ready</sufficiency>
    <locked_facts><item>NONE</item></locked_facts><open_claims><item>NONE</item></open_claims>
    <abandoned_routes><item>NONE</item></abandoned_routes><candidate_routes><item>NONE</item></candidate_routes>
    </macro_state>
    """
    parsed = parse_macro_state(raw)
    assert parsed is not None
    assert parsed["trigger_type"] == "NONE"


def test_trigger_maps_to_one_next_round_nudge() -> None:
    state = initial_solve_state({})
    now = time.monotonic()
    state.update({
        "problem": "P",
        "problem_modeling": "有限结构问题",
        "reasoning_messages": [{"role": "assistant", "content": "分支不断增加"}],
        "used_reasoning_rounds": 1,
        "reasoning_started_at": now,
        "reasoning_deadline_at": now + 300,
    })

    response = """
    <macro_state>
    <representation>有限表示</representation><locked_facts><item>NONE</item></locked_facts>
    <open_claims><item>NONE</item></open_claims><bottleneck>压缩分支</bottleneck>
    <abandoned_routes><item>NONE</item></abandoned_routes><candidate_routes><item>NONE</item></candidate_routes>
    <proof_gate>not_applicable</proof_gate><falsification_test>NONE</falsification_test>
    <compression>NONE</compression><chosen_next_step>检查表示</chosen_next_step>
    <done_when>分支被压缩</done_when><progress>limited</progress><complexity>growing</complexity>
    <premise_audit>NONE</premise_audit><candidate_answer>NONE</candidate_answer>
    <sufficiency>not_ready</sufficiency>
    <trigger_type>CASE_EXPLOSION</trigger_type><trigger_evidence>分支增长且没有压缩</trigger_evidence>
    </macro_state>
    """

    class Client:
        def chat(self, **kwargs):
            return {"choices": [{"message": {"content": response}, "finish_reason": "stop"}]}

    result = macro_control_node(
        SimpleNamespace(client=Client(), config=SimpleNamespace(
            macro_controller_timeout_seconds=60,
            macro_controller_temperature=0.0,
            macro_controller_max_tokens=1280,
            macro_controller_thinking_mode=False,
            macro_history_limit=8,
        )),
        {"problem": "P", "solve_state": state},
    )
    updated = result["solve_state"]
    assert updated["macro_state"]["trigger_type"] == "CASE_EXPLOSION"
    assert updated["macro_state"]["skill_nudge"] == SKILL_NUDGES["CASE_EXPLOSION"]
    assert updated["macro_state"]["skill_injection_round"] == 2
    assert updated["dynamic_skill_injections"] == 1

    prompt = _controller_state_prompt(
        macro_state=updated["macro_state"],
        coverage_feedback={},
        used_rounds=1,
        reasoning_started_at=now,
        deadline_at=now + 300,
    )
    assert SKILL_NUDGES["CASE_EXPLOSION"] in prompt


def test_none_does_not_inject_skill() -> None:
    merged = merge_macro_state({}, {"trigger_type": "NONE"})
    assert merged["trigger_type"] == "NONE"
    assert merged["skill_nudge"] == ""
