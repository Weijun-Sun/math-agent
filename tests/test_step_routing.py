from __future__ import annotations

from math_agent.agent_algorithms.openai_math.nodes.proof_reason import (
    _proof_cycle_context,
)
from math_agent.agent_algorithms.openai_math.planning.step_routing import (
    active_step_route,
    classify_step,
)
from math_agent.agent_algorithms.openai_math.workflows.proof import (
    _after_select_step,
)


def _state(task_type: str, obligation_type: str = "") -> dict:
    return {
        "solve_state": {
            "planning_decision": "execute_step",
            "current_step_id": "step_1",
            "plan_state": {
                "current_step_id": "step_1",
                "steps": {
                    "step_1": {
                        "step_id": "step_1",
                        "task_type": task_type,
                        "obligation_type": obligation_type,
                    }
                },
            },
        }
    }


def test_explicit_proof_step_uses_proof_reasoner() -> None:
    route = classify_step({"task_type": "prove", "obligation_type": "lemma"})

    assert route.kind == "proof"
    assert route.reasoner == "proof_reason"


def test_proof_obligation_upgrades_ambiguous_step() -> None:
    route = classify_step({"task_type": "unknown", "obligation_type": "termination"})

    assert route.kind == "proof"
    assert route.reasoner == "proof_reason"
    assert route.source == "obligation_type"


def test_calculation_type_wins_over_proof_metadata() -> None:
    route = classify_step({"task_type": "compute", "obligation_type": "bound"})

    assert route.kind == "calculation"
    assert route.reasoner == "reason"


def test_enumeration_and_plain_derivation_use_short_reasoner() -> None:
    assert classify_step({"task_type": "enumerate"}).reasoner == "reason"
    assert classify_step({"task_type": "derive"}).reasoner == "reason"


def test_unknown_step_preserves_calling_workflow() -> None:
    assert classify_step({}, unknown_reasoner="reason").reasoner == "reason"
    assert classify_step({}, unknown_reasoner="proof_reason").reasoner == "proof_reason"


def test_active_step_route_reads_only_current_step() -> None:
    state = _state("compute")["solve_state"]
    state["plan_state"]["steps"]["step_2"] = {
        "step_id": "step_2",
        "task_type": "prove",
    }

    assert active_step_route(state, unknown_reasoner="proof_reason").kind == "calculation"


def test_proof_workflow_dispatches_mixed_steps() -> None:
    assert _after_select_step(_state("prove", "lemma")) == "proof_reason"
    assert _after_select_step(_state("compute")) == "reason"
    assert _after_select_step(_state("enumerate")) == "reason"


def test_proof_cycle_is_completion_first_and_adaptive() -> None:
    direct = _proof_cycle_context(
        {"step_reasoning_rounds": {"step_1": 1}},
        current_step_id="step_1",
        has_new_tool_results=False,
    )
    counterexample = _proof_cycle_context(
        {"step_reasoning_rounds": {"step_1": 2}},
        current_step_id="step_1",
        has_new_tool_results=False,
    )
    decomposition = _proof_cycle_context(
        {"step_reasoning_rounds": {"step_1": 3}},
        current_step_id="step_1",
        has_new_tool_results=False,
    )
    repair = _proof_cycle_context(
        {"step_reasoning_rounds": {"step_1": 2}, "repair_hint": "Missing case."},
        current_step_id="step_1",
        has_new_tool_results=False,
    )
    evidence = _proof_cycle_context(
        {"step_reasoning_rounds": {"step_1": 3}},
        current_step_id="step_1",
        has_new_tool_results=True,
    )

    assert direct["phase"] == "direct_prove"
    assert counterexample["phase"] == "counterexample_check"
    assert decomposition["phase"] == "local_decomposition"
    assert repair["phase"] == "failure_diagnosis_and_reprove"
    assert evidence["phase"] == "direct_prove_from_evidence"
    assert "submit it immediately" in direct["completion_rule"]
