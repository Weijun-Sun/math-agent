from __future__ import annotations

from dataclasses import asdict
import json

from math_agent.agent_algorithms.drt_math.solver import DRTMathSolver
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher
from math_agent.math_tools.tool_catalog import build_formula_catalog
from user_agent import AgentConfig


class SequenceClient:
    def __init__(self, responses: list[dict]) -> None:
        self.responses = [json.dumps(item, ensure_ascii=False) for item in responses]
        self.calls: list[str] = []

    def chat(self, messages, **kwargs):  # noqa: ANN001
        self.calls.append(messages[-1]["content"])
        if not self.responses:
            return json.dumps(
                {
                    "status": "complete",
                    "method": "fallback",
                    "confidence": 0.1,
                    "derived_conclusions": [],
                    "open_questions": [],
                    "notes": "",
                }
            )
        return self.responses.pop(0)


def test_dispatcher_executes_whitelisted_tool() -> None:
    dispatcher = MathToolDispatcher()
    result = dispatcher.execute(
        {
            "id": "t1",
            "tool_name": "limit_expr",
            "arguments": {"expression": "sin(x)/x", "variable": "x", "point": 0},
        }
    )
    assert result.status == "success"
    assert result.result == "1"
    payload = result.to_dict()
    assert payload["result_type"] == "symbolic_expression"
    assert payload["evidence"] == "executed:limit_expr"
    assert payload["cached"] is False
    assert payload["cache_key"]


def test_dispatcher_rejects_unknown_tool() -> None:
    dispatcher = MathToolDispatcher()
    result = dispatcher.execute({"id": "t1", "tool_name": "open_file", "arguments": {}})
    assert result.status == "failed"
    assert result.error_type == "tool_not_allowed"
    assert result.retryable is False


def test_formula_catalog_classifies_all_public_formula_functions() -> None:
    catalog = build_formula_catalog()
    assert len(catalog) >= 250
    assert any(spec.exposure == "reasoning" for spec in catalog.values())
    assert any(spec.exposure == "internal" for spec in catalog.values())
    assert catalog["parse_expression"].exposure == "internal"
    assert catalog["limit_expr"].exposure == "reasoning"
    assert "fourier_tan_substitution_power_form" in catalog
    assert "trig_tan_substitution_power_form" in catalog


def test_manual_only_exposes_reasoning_tools() -> None:
    dispatcher = MathToolDispatcher()
    manual = dispatcher.manual_for(["parse expression internal"], limit=20)
    names = {item["tool_name"] for item in manual}
    assert "parse_expression" not in names
    assert all(dispatcher.registry[name].exposure == "reasoning" for name in names)


def test_dispatcher_enforces_active_tool_whitelist() -> None:
    dispatcher = MathToolDispatcher()
    result = dispatcher.execute(
        {
            "id": "t1",
            "tool_name": "determinant",
            "arguments": {"matrix": [[1, 2], [3, 4]]},
        },
        active_tools={"limit_expr"},
    )
    assert result.status == "failed"
    assert result.error_type == "tool_not_active"
    assert result.retryable is False


def test_dispatcher_reuses_cached_result_for_same_arguments() -> None:
    dispatcher = MathToolDispatcher()
    request = {
        "id": "t1",
        "tool_name": "determinant",
        "arguments": {"a": [[1, 2], [3, 4]]},
    }
    first = dispatcher.execute(request, active_tools={"determinant"})
    second = dispatcher.execute({**request, "id": "t2"}, active_tools={"determinant"})
    assert first.status == "success"
    assert second.status == "success"
    assert second.cached is True
    assert second.result == first.result
    assert second.cache_key == first.cache_key


def test_rule_solver_is_exposed_as_tool() -> None:
    dispatcher = MathToolDispatcher()
    result = dispatcher.execute(
        {
            "id": "r1",
            "tool_name": "rule_elementary_calculus",
            "arguments": {"problem": r"计算极限 $\lim_{x\to 0}\frac{\sin x}{x}$。"},
        }
    )
    assert result.status == "success"
    assert result.result["final_answer"] == "1"


def test_policy_loop_executes_tool_and_reprompts() -> None:
    client = SequenceClient(
        [
            {
                "action": "call_tools",
                "decision_summary": "Need exact limit.",
                "plan": ["compute limit", "submit answer"],
                "current_step": 1,
                "status": "partial",
                "method": "tool_first",
                "confidence": 0.2,
                "derived_conclusions": [],
                "open_questions": [],
                "notes": "Need exact limit.",
                "tool_requests": [
                    {
                        "id": "t1",
                        "tool_name": "limit_expr",
                        "arguments": {"expression": "sin(x)/x", "variable": "x", "point": 0},
                    }
                ],
            },
            {
                "action": "submit_answer",
                "decision_summary": "Exact limit obtained.",
                "plan": ["compute limit", "submit answer"],
                "current_step": 2,
                "status": "complete",
                "method": "tool_feedback",
                "confidence": 0.95,
                "candidate_answer": "1",
                "derived_conclusions": [
                    {"part_id": 1, "status": "complete", "conclusion": "1", "evidence": "tool t1"}
                ],
                "open_questions": [],
                "notes": "Used local tool feedback.",
            },
        ]
    )
    agent = DRTMathSolver(client, AgentConfig(policy_sample_times=1, enable_verifier=False))
    artifact, events = agent._obtain_tool_augmented_policy_artifact("Compute lim sin(x)/x as x -> 0.", 0, 0)
    assert artifact["derived_conclusions"][0]["conclusion"] == "1"
    assert artifact["tool_feedback"][0]["result"] == "1"
    assert any(event["step"].startswith("math_tool_dispatch_") for event in events)
    assert len(client.calls) == 2


def test_rule_solve_node_no_longer_finalizes_directly() -> None:
    agent = DRTMathSolver(SequenceClient([]), AgentConfig(enable_rules=True))
    parsed = agent._heuristic_extract_problem(r"计算极限 $\lim_{x\to 0}\frac{\sin x}{x}$。")
    route = agent._route_problem(r"计算极限 $\lim_{x\to 0}\frac{\sin x}{x}$。", parsed)
    output = agent._graph_rule_solve({"raw_problem": r"计算极限 $\lim_{x\to 0}\frac{\sin x}{x}$。", "route": agent._route_to_dict(route)})
    assert output.get("done") is not True
    assert output["trace"][0]["content"]["reason"] == "direct_rule_bypass_disabled"


def test_route_plan_contains_capability_package() -> None:
    agent = DRTMathSolver(SequenceClient([]), AgentConfig())
    parsed = agent._heuristic_extract_problem(r"计算极限 $\lim_{x\to 0}\frac{\sin x}{x}$。")
    route = agent._route_problem(r"计算极限 $\lim_{x\to 0}\frac{\sin x}{x}$。", parsed)
    assert route.subject_candidates
    assert route.method_candidates
    assert route.skills
    assert route.verifiers
    assert route.budgets["reroutes"] == 1
    assert any(tool.startswith("rule_") for tool in route.need_tools)


def test_action_router_handles_reroute_action() -> None:
    agent = DRTMathSolver(SequenceClient([]), AgentConfig())
    state = {
        "policy_action": "request_reroute",
        "policy_decision_summary": "missing complex-analysis capability",
        "policy_reroute_request": {"capability": "complex residue", "reason": "need residue tools"},
        "policy_plan": ["identify capability gap"],
        "policy_current_step": 2,
        "round_id": 0,
        "repair_hint": "",
        "solve_state": {"remaining_budget": {"reroutes": 1, "reasoning_rounds": 1}},
    }
    routed = agent._graph_action_router(state)
    assert routed["repair_hint"] == "need residue tools"
    assert agent._graph_after_action(routed) == "route_adjust"


def test_action_router_loops_call_tools_when_budget_remains() -> None:
    agent = DRTMathSolver(SequenceClient([]), AgentConfig(max_rounds=3))
    state = {
        "policy_action": "call_tools",
        "policy_decision_summary": "need exact symbolic limit",
        "policy_plan": ["request tool", "re-check answer"],
        "policy_current_step": 1,
        "round_id": 0,
        "repair_hint": "",
    }
    routed = agent._graph_action_router(state)
    assert routed["round_id"] == 1
    assert agent._graph_after_action(routed) == "policy_generate"


def test_action_router_finalizes_submit_answer() -> None:
    agent = DRTMathSolver(SequenceClient([]), AgentConfig())
    state = {
        "policy_action": "submit_answer",
        "policy_decision_summary": "answer ready",
        "policy_plan": ["submit"],
        "policy_current_step": 3,
        "round_id": 0,
        "verification_report": {"passed": True},
    }
    routed = agent._graph_action_router(state)
    assert agent._graph_after_action(routed) == "finalize"


def test_route_and_state_summary_carry_shared_state_fields() -> None:
    agent = DRTMathSolver(SequenceClient([]), AgentConfig())
    parsed = agent._heuristic_extract_problem(r"璁＄畻鏋侀檺 $\lim_{x\to 0}\frac{\sin x}{x}$銆?")
    route = agent._route_problem(r"璁＄畻鏋侀檺 $\lim_{x\to 0}\frac{\sin x}{x}$銆?", parsed)
    route_state = agent._graph_route({"raw_problem": r"璁＄畻鏋侀檺 $\lim_{x\to 0}\frac{\sin x}{x}$銆?", "parsed": asdict(parsed)})
    assert "active_tools" in route_state
    assert "budgets" in route_state
    math_state = agent._math_state_from_graph_state(
        {
            "raw_problem": r"璁＄畻鏋侀檺 $\lim_{x\to 0}\frac{\sin x}{x}$銆?",
            "parsed": asdict(parsed),
            "route": agent._route_to_dict(route),
            "active_tools": route_state["active_tools"],
            "verified_facts": ["target=limit"],
            "latest_observations": [{"step": "test", "content": {}}],
            "budgets": route_state["budgets"],
            "verification_report": {"passed": True},
            "policy_action": "call_tools",
            "policy_plan": ["compute"],
            "policy_current_step": 1,
            "policy_decision_summary": "test",
            "tool_feedback": [],
            "attempts": [],
            "rules": [],
            "candidate_pool": [],
            "errors": [],
            "trace": [],
        }
    )
    summary = agent._state_summary(math_state)
    assert summary["active_tools_count"] >= 0
    assert summary["verified_facts_count"] >= 1
    assert summary["policy_action"] == "call_tools"

