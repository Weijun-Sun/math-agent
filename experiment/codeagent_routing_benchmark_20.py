"""Live one-decision benchmark for autonomous ComputeAgent routing."""

from __future__ import annotations

from dataclasses import replace
import argparse
import json
from pathlib import Path
import sys
import time
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import InternChatClient, classify_error  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.compute_agent import (  # noqa: E402
    ComputeAgentTool,
)
from math_agent.agent_algorithms.agents.thinking.reason_agent import (  # noqa: E402
    ReasonerAgent,
)


def cases() -> list[dict[str, Any]]:
    positive = [
        ("prime_sieve", "Use a sieve to compute the exact number of primes p with 2 <= p <= 1,000,000. Return the integer count."),
        ("digit_dp", "Use digit DP to count integers 0 <= n <= 10^15 whose digit sum is 61 and n is divisible by 29. Return the exact count."),
        ("finite_graph", "For the directed weighted graph with edges [(0,1,8),(0,2,3),(2,1,1),(1,3,4),(2,3,9),(2,4,2),(4,3,2),(3,5,5),(4,5,11)], run Dijkstra and return the exact distance from 0 to 5."),
        ("recurrence", "Using matrix exponentiation, compute F_1000000 modulo 1000000007 for F_0=2, F_1=7, F_n=5F_(n-1)-2F_(n-2). Return the residue."),
        ("permutation_enum", "Enumerate all permutations of 0..9 and count those where adjacent entries never differ by 1 and the first entry is smaller than the last. Return the exact count."),
        ("bounded_counterexample", "For the concrete claim n^2+n+41 is prime, search exactly 0 <= n <= 5000 and return the least counterexample n and its value, or NONE if no counterexample exists in that range."),
        ("candidate_check", "Check the specified identity sum(k^3 for k=1..n)=(n(n+1)/2)^2 for every integer 1 <= n <= 100000 using exact arithmetic. Return PASS or the least failing n."),
        ("numerical_root", "Use bisection on [1,2] to compute the unique root of x^5-x-1=0 with absolute interval width below 1e-12. Return the midpoint and final interval width."),
        ("symbolic_coefficient", "Using exact symbolic or polynomial arithmetic, return the coefficient of x^120 in (1+x+x^2+x^3)^80."),
        ("finite_optimization", "Enumerate integer pairs 0 <= x,y <= 2000 satisfying 7x+11y <= 12000 and return the maximum of 19x+23y together with one maximizing pair."),
    ]
    negative = [
        ("one_step_arithmetic", "Compute 7 times 8."),
        ("direct_substitution", "Given f(x)=3x+2, evaluate f(5)."),
        ("definition", "State whether every differentiable real function is continuous."),
        ("linear_equation", "Solve 2x+3=11."),
        ("parity", "Decide whether the sum of two odd integers is even or odd."),
        ("probability_formula", "A fair coin is tossed once. What is the probability of heads?"),
        ("set_inclusion", "If A is a subset of B and x is in A, decide whether x is in B."),
        ("angle_sum", "Two angles of a triangle are 50 and 60 degrees. Find the third angle."),
        ("short_proof", "Give the standard parity proof that the square of an odd integer is odd."),
        ("concept", "State whether independence of two random variables implies zero covariance when both expectations exist."),
    ]
    return [
        {"id": case_id, "should_call": True, "problem": problem}
        for case_id, problem in positive
    ] + [
        {"id": case_id, "should_call": False, "problem": problem}
        for case_id, problem in negative
    ]


class FirstDecisionClient:
    """Use the live provider once, then end the synthetic follow-up locally."""

    def __init__(self, live: InternChatClient) -> None:
        self.live = live
        self.requests: list[dict[str, Any]] = []

    def chat(self, **kwargs: Any) -> Any:
        self.requests.append(kwargs)
        if len(self.requests) == 1:
            return self.live.chat(**kwargs)
        return {
            "choices": [{
                "message": {"content": "Routing probe complete."},
                "finish_reason": "stop",
            }],
            "usage": {},
        }


def fake_compute_execute(
    self: ComputeAgentTool,
    request: dict[str, Any],
) -> dict[str, Any]:
    del self, request
    return {
        "status": "success",
        "result": "ROUTING_EVAL_ACK",
        "stdout": "ROUTING_EVAL_ACK",
        "stderr": "",
        "returncode": 0,
        "remaining_obligations": [],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output_dir = args.output.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    result_path = output_dir / "results.jsonl"
    event_path = output_dir / "api.events.jsonl"

    active = {"case_id": ""}

    def on_event(event_type: str, content: dict[str, Any]) -> None:
        event = {
            "case_id": active["case_id"],
            "event_type": event_type,
            "observed_at": time.time(),
            "content": content,
        }
        with event_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")

    config = replace(
        load_agent_config(),
        max_compute_agent_calls_per_turn=1,
        reasoner_thinking_mode=True,
        reasoner_max_tokens=4096,
    )
    live = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=config.intern_timeout_seconds,
        max_retries=config.intern_max_retries,
        timeout_retries=config.intern_timeout_retries,
        event_callback=on_event,
    )
    records: list[dict[str, Any]] = []
    original_execute = ComputeAgentTool.execute
    ComputeAgentTool.execute = fake_compute_execute
    try:
        for index, case in enumerate(cases(), start=1):
            active["case_id"] = str(case["id"])
            print(f"[{index}/20] START {case['id']}", flush=True)
            started = time.monotonic()
            client = FirstDecisionClient(live)
            metadata: dict[str, Any] = {}
            error = ""
            error_category = ""
            try:
                _response, _output, metadata = ReasonerAgent(client, config).reason(
                    str(case["problem"]),
                    {
                        "used_reasoning_rounds": 1,
                        "reasoning_messages": [
                            {"role": "system", "content": "Solve the problem."},
                            {"role": "user", "content": str(case["problem"])},
                            {
                                "role": "assistant",
                                "content": (
                                    "The statement, variables, boundaries, and requested "
                                    "answer format are understood. I will now take the "
                                    "highest-value next action."
                                ),
                            },
                        ],
                    },
                )
            except Exception as exc:  # noqa: BLE001
                error = f"{type(exc).__name__}: {exc}"
                error_category = classify_error(exc)
            traces = [
                item
                for item in list(metadata.get("tool_trace") or [])
                if isinstance(item, dict)
            ]
            called = int(metadata.get("tool_call_count") or 0) > 0
            missing_rejections = [
                item
                for item in traces
                if str((item.get("result") or {}).get("rejection_reason") or "")
                == "missing_tool_parameters"
            ]
            record = {
                "index": index,
                "case_id": case["id"],
                "should_call": bool(case["should_call"]),
                "called": called,
                "correct_decision": called == bool(case["should_call"]),
                "tool_request_seen": bool(traces),
                "complete_request": bool(called and not missing_rejections),
                "tool_arguments": [item.get("arguments", {}) for item in traces],
                "provider_request_count": 1 if client.requests else 0,
                "thinking_mode": (
                    client.requests[0].get("thinking_mode")
                    if client.requests else None
                ),
                "tool_choice": (
                    client.requests[0].get("tool_choice")
                    if client.requests else None
                ),
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "error": error,
                "error_category": error_category,
            }
            records.append(record)
            with result_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            print(
                f"[{index}/20] END {case['id']} expected={case['should_call']} "
                f"called={called} elapsed={record['elapsed_seconds']}s",
                flush=True,
            )
    finally:
        ComputeAgentTool.execute = original_execute

    valid = [item for item in records if not item["error"]]
    positives = [item for item in valid if item["should_call"]]
    negatives = [item for item in valid if not item["should_call"]]
    true_positives = [item for item in positives if item["called"]]
    true_negatives = [item for item in negatives if not item["called"]]
    actual_calls = [item for item in valid if item["called"]]
    recall = len(true_positives) / len(positives) if positives else 0.0
    avoidance = len(true_negatives) / len(negatives) if negatives else 0.0
    precision = len(true_positives) / len(actual_calls) if actual_calls else 0.0
    accuracy = (
        sum(item["correct_decision"] for item in valid) / len(valid)
        if valid else 0.0
    )
    summary = {
        "case_count": len(records),
        "valid_case_count": len(valid),
        "positive_count": len(positives),
        "negative_count": len(negatives),
        "true_positive_count": len(true_positives),
        "true_negative_count": len(true_negatives),
        "tool_recall": recall,
        "tool_precision": precision,
        "avoidance_accuracy": avoidance,
        "decision_accuracy": accuracy,
        "complete_request_rate_on_calls": (
            sum(item["complete_request"] for item in actual_calls) / len(actual_calls)
            if actual_calls else 0.0
        ),
        "thinking_request_rate": (
            sum(item["thinking_mode"] is True for item in valid) / len(valid)
            if valid else 0.0
        ),
        "auto_tool_choice_rate": (
            sum(item["tool_choice"] == "auto" for item in valid) / len(valid)
            if valid else 0.0
        ),
        "error_count": sum(bool(item["error"]) for item in records),
        "recall_gate_85": recall >= 0.85,
        "decision_gate_80": accuracy >= 0.80,
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return 0 if (
        summary["error_count"] == 0
        and summary["recall_gate_85"]
        and summary["decision_gate_80"]
        and summary["complete_request_rate_on_calls"] >= 0.90
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
