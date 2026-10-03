"""Offline acceptance benchmark for the persistent solver loop.

This benchmark deliberately does not solve a math problem.  It injects
normal progress, rollback, stagnation, coverage, malformed-tool, and deadline
conditions and checks that the generic lifecycle remains usable.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from math_agent.agent_algorithms.agents.thinking.compute_agent import ComputeAgentTool
from math_agent.agent_algorithms.agents.thinking.finalizer_agent import format_answer_node
from math_agent.agent_algorithms.agents.thinking.process_state import (
    initial_process_state,
    update_process_state,
)
from math_agent.agent_algorithms.agents.thinking.reason_agent import ReasonerAgent
from math_agent.agent_algorithms.state import initial_solve_state


def _process_cases() -> list[dict[str, Any]]:
    return [
        {
            "name": "ordinary_dependency",
            "macro": {
                "representation": "state summary",
                "bottleneck": "remaining dependency",
                "answer_dependencies": ["remaining dependency"],
                "sufficiency": "not_ready",
            },
            "evidence": "verified boundary data is consistent",
            "expected": "resolve_highest_answer_dependency",
        },
        {
            "name": "rollback_after_counterexample",
            "macro": {
                "fact_ledger": [
                    {"id": "premise", "statement": "premise P", "status": "refuted"},
                    {"id": "conclusion", "statement": "conclusion C", "status": "refuted", "depends_on": ["premise"]},
                ],
                "bottleneck": "rebuild the affected dependency",
                "sufficiency": "not_ready",
            },
            "evidence": "counterexample refuted premise P and invalidated conclusion C",
            "expected": "rollback_invalidated_dependencies",
        },
        {
            "name": "stagnation_recovery",
            "macro": {"representation": "raw cases", "bottleneck": "same bottleneck", "sufficiency": "not_ready"},
            "evidence": "case branch repeated with no new fact",
            "expected": "reconsider_current_representation",
            "repeat": 3,
        },
        {
            "name": "coverage_gap",
            "macro": {"bottleneck": "missing exact count", "sufficiency": "not_ready"},
            "evidence": "coverage checker reports insufficient evidence",
            "coverage": {"coverage_status": "insufficient", "missing": "missing exact count"},
            "expected": "resolve_highest_answer_dependency",
        },
        {
            "name": "coverage_ready",
            "macro": {"sufficiency": "ready"},
            "evidence": "coverage_status=sufficient",
            "coverage": {"coverage_status": "sufficient", "missing": "NONE"},
            "expected": "submit_current_answer",
        },
    ]


def _run_process_case(case: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    state = initial_process_state("determine the requested answer")
    repeat = int(case.get("repeat", 1) or 1)
    for _ in range(repeat):
        state = update_process_state(
            state,
            problem="determine the requested answer",
            control_delta=case["macro"],
            evidence=case["evidence"],
            round_number=1,
            coverage_feedback=case.get("coverage"),
        )
    valid = bool(
        state.get("version") == repeat
        and state.get("next_action")
        and state.get("decision_reason")
        and state.get("last_observation")
    )
    rational = state.get("next_action") == case["expected"]
    return bool(valid and rational), {
        "name": case["name"],
        "next_action": state.get("next_action"),
        "expected": case["expected"],
        "valid_state": valid,
        "rational_action": rational,
    }


class _ToolClient:
    def __init__(self, response_text: str = "<answer>5</answer>") -> None:
        self.response_text = response_text
        self.requests: list[dict[str, Any]] = []

    def chat(self, **kwargs: Any) -> dict[str, Any]:
        self.requests.append(kwargs)
        if len(self.requests) == 1:
            return {
                "choices": [{
                    "message": {
                        "content": "",
                        "tool_calls": [{
                            "id": "call_1",
                            "type": "function",
                            "function": {
                                "name": "compute_agent",
                                "arguments": json.dumps({
                                    "problem": "Compute 2 + 3.",
                                    "task": "Calculate 2 + 3 exactly.",
                                    "context": "exact arithmetic",
                                    "constraints": "return the exact result",
                                }),
                            },
                        }],
                    },
                    "finish_reason": "tool_calls",
                }]
            }
        return {"choices": [{"message": {"content": self.response_text}, "finish_reason": "stop"}]}


def _tool_config() -> SimpleNamespace:
    return SimpleNamespace(
        reasoner_temperature=0.0,
        reasoner_first_round_max_tokens=256,
        reasoner_max_tokens=256,
        reasoner_thinking_mode=False,
        max_compute_agent_calls_per_turn=1,
        enable_compute_tool=True,
        intern_model="offline",
    )


def _run_code_cases() -> tuple[float, list[dict[str, Any]]]:
    original_execute = ComputeAgentTool.execute
    records: list[dict[str, Any]] = []

    def execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self
        if "failure" in str(request.get("context") or ""):
            raise RuntimeError("injected compute failure")
        return {"status": "success", "stdout": "5\n", "result": "5", "returncode": 0}

    ComputeAgentTool.execute = execute
    try:
        for index in range(10):
            client = _ToolClient()
            context = "injected failure" if index >= 8 else "exact arithmetic"
            # The request content is fixed by the client; make the two failure
            # cases explicit through the test client's problem contract.
            if index >= 8:
                client = _ToolClient()
                client.requests = []

                def failing_chat(**kwargs: Any) -> dict[str, Any]:
                    del kwargs
                    if not client.requests:
                        client.requests.append({"failure": True})
                        return {
                            "choices": [{
                                "message": {
                                    "content": "",
                                    "tool_calls": [{
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {
                                            "name": "compute_agent",
                                            "arguments": json.dumps({
                                                "problem": "Compute 2 + 3.",
                                                "task": "Calculate 2 + 3 exactly.",
                                                "context": context,
                                                "constraints": "return the exact result",
                                            }),
                                        },
                                    }],
                                },
                                "finish_reason": "tool_calls",
                            }]}
                    return {"choices": [{"message": {"content": "<answer>5</answer>"}, "finish_reason": "stop"}]}

                client.chat = failing_chat  # type: ignore[method-assign]
            try:
                _, _, metadata = ReasonerAgent(client, _tool_config()).reason(
                    "Compute 2 + 3.",
                    {
                        "used_reasoning_rounds": 1,
                        "reasoning_messages": [
                            {"role": "system", "content": "Solve."},
                            {"role": "user", "content": "Compute 2 + 3."},
                            {"role": "assistant", "content": "The target is explicit."},
                        ],
                    },
                )
                trace = list(metadata.get("tool_trace") or [])
                result = trace[0].get("result", {}) if trace else {}
                records.append({
                    "index": index,
                    "requested": bool(trace),
                    "status": result.get("status"),
                    "no_crash": True,
                })
            except Exception as exc:  # pragma: no cover - acceptance guard
                records.append({"index": index, "requested": False, "no_crash": False, "error": repr(exc)})
    finally:
        ComputeAgentTool.execute = original_execute

    requested = sum(bool(item.get("requested")) for item in records)
    successes = sum(item.get("status") == "success" for item in records)
    stability = successes / max(1, requested)
    return stability, records


def _run_finalization_case() -> dict[str, Any]:
    state = initial_solve_state({})
    state.update({
        "problem": "Compute 2 + 3.",
        "reasoning_messages": [
            {"role": "system", "content": "Solve."},
            {"role": "user", "content": "Compute 2 + 3."},
            {"role": "assistant", "content": "The calculation is complete. <answer>5</answer>"},
        ],
        "force_answer_output": True,
        "compute_last_status": "error",
        "compute_last_error": "temporary failure",
    })

    class BrokenFormatter:
        def chat(self, **kwargs: Any) -> dict[str, Any]:
            del kwargs
            raise TimeoutError("formatter unavailable")

    result = format_answer_node(
        SimpleNamespace(client=BrokenFormatter(), config=_tool_config()),
        {"problem": state["problem"], "solve_state": state},
    )
    answer = str(result["solve_state"].get("formatted_answer") or "")
    return {
        "non_empty": bool(answer),
        "answer": answer,
        "mode": result["solve_state"].get("answer_mode"),
        "explicit_candidate_recovered": answer == "5" or answer == r"\\boxed{5}",
    }


def run() -> dict[str, Any]:
    process_results = [_run_process_case(case) for case in _process_cases()]
    process_passed = sum(item[0] for item in process_results)
    code_stability, code_records = _run_code_cases()
    finalization = _run_finalization_case()
    process_stability = process_passed / max(1, len(process_results))
    gates = {
        "process_control_stability": {
            "value": round(process_stability, 4),
            "threshold": 0.80,
            "passed": process_stability >= 0.80,
        },
        "code_call_stability": {
            "value": round(code_stability, 4),
            "threshold": 0.80,
            "passed": code_stability >= 0.80,
        },
        "non_empty_finalization": {
            "value": 1.0 if finalization["non_empty"] else 0.0,
            "threshold": 1.0,
            "passed": bool(finalization["non_empty"]),
        },
    }
    return {
        "benchmark": "solver_loop_acceptance_v1",
        "process_cases": len(process_results),
        "process_results": [item[1] for item in process_results],
        "process_control_stability": round(process_stability, 4),
        "code_call_stability": round(code_stability, 4),
        "code_call_records": code_records,
        "finalization": finalization,
        "gates": gates,
        "gate_pass": all(item["passed"] for item in gates.values()),
        "scope": "offline fault-injection; no provider calls",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run()
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    print(payload)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
    if not result["gate_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
