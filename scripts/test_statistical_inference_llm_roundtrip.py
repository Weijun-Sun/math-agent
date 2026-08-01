"""Run real Intern tool-selection and tool-result round-trip checks.

Each case checks four boundaries:

1. Intern selects the only exposed native tool and emits valid arguments.
2. MathToolDispatcher executes those arguments successfully.
3. The result is returned as a native ``tool`` message.
4. Intern uses that returned result in the next native decision.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.agent_algorithms.openai_math.reasoning.control_tools import control_tool_schemas
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher


Check = Callable[[Any], bool]


def equals(expected: Any) -> Check:
    return lambda result: result == expected


CASES: tuple[dict[str, Any], ...] = (
    {
        "tool_name": "sample_mean",
        "problem": "For the observations 2, 4, 6, and 8, compute the arithmetic sample mean.",
        "expected": "5",
        "check": equals("5"),
    },
    {
        "tool_name": "sample_variance",
        "problem": "For the observations 2, 4, 6, and 8, compute the unbiased sample variance using denominator n-1.",
        "expected": "20/3",
        "check": equals("20/3"),
    },
    {
        "tool_name": "sample_covariance",
        "problem": "For aligned samples X=(1,2,3) and Y=(2,4,8), compute the unbiased sample covariance using denominator n-1.",
        "expected": "3",
        "check": equals("3"),
    },
    {
        "tool_name": "sample_correlation",
        "problem": "For aligned samples X=(1,2,3) and Y=(2,4,8), compute the exact Pearson correlation coefficient.",
        "expected": "3*sqrt(21)/14",
        "check": equals("3*sqrt(21)/14"),
    },
    {
        "tool_name": "z_confidence_interval",
        "problem": "Compute the two-sided z confidence interval for mean=10, known sigma=2, n=16, and z critical value=1.96.",
        "expected": "(451/50, 549/50)",
        "check": equals("(451/50, 549/50)"),
    },
    {
        "tool_name": "t_confidence_interval",
        "problem": "Compute the two-sided Student-t interval for mean=5, sample standard deviation=2, n=25, and t critical value=2.064.",
        "expected": "(2609/625, 3641/625)",
        "check": equals("(2609/625, 3641/625)"),
    },
    {
        "tool_name": "confidence_interval_proportion",
        "problem": "For 40 successes in 100 trials, compute the Wald proportion interval using z critical value=1.96.",
        "expected": "(2/5 - 0.0392*sqrt(6), 0.0392*sqrt(6) + 2/5)",
        "check": equals("(2/5 - 0.0392*sqrt(6), 0.0392*sqrt(6) + 2/5)"),
    },
    {
        "tool_name": "z_test_statistic",
        "problem": "Compute the one-sample z statistic when sample mean=105, null mean=100, known sigma=10, and n=25.",
        "expected": "5/2",
        "check": equals("5/2"),
    },
    {
        "tool_name": "t_test_statistic",
        "problem": "Compute the one-sample t statistic when sample mean=12, null mean=10, sample standard deviation=4, and n=16.",
        "expected": "2",
        "check": equals("2"),
    },
    {
        "tool_name": "fisher_information",
        "problem": "For log-likelihood L(theta) = -n*log(theta) - x/theta, compute the observed Fisher information with respect to theta.",
        "expected": "-(n - 2*x/theta)/theta**2",
        "check": equals("-(n - 2*x/theta)/theta**2"),
    },
    {
        "tool_name": "mle_bernoulli",
        "problem": "For Bernoulli observations (1,0,1,1,0,1), compute the maximum-likelihood estimate of the success probability.",
        "expected": "2/3",
        "check": equals("2/3"),
    },
    {
        "tool_name": "mle_poisson",
        "problem": "For Poisson count observations (1,2,0,3,4), compute the maximum-likelihood estimate of the rate lambda.",
        "expected": "2",
        "check": equals("2"),
    },
    {
        "tool_name": "method_of_moments_mean",
        "problem": "Using observations (3,5,7,9), compute the first sample moment used by the method of moments for the mean.",
        "expected": "6",
        "check": equals("6"),
    },
)


def _assistant_tool_message(message: Any, call: Any) -> dict[str, Any]:
    return {
        "role": "assistant",
        "content": message.content,
        "tool_calls": [
            {
                "id": call.id,
                "type": call.type,
                "function": {
                    "name": call.function.name,
                    "arguments": call.function.arguments,
                },
            }
        ],
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", action="append", default=[], help="Run only this tool; repeatable")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "outputs" / "statistical_inference_llm_roundtrip.jsonl",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    selected = set(args.tool)
    cases = [case for case in CASES if not selected or case["tool_name"] in selected]
    unknown = selected.difference(case["tool_name"] for case in CASES)
    if unknown:
        raise ValueError(f"Unknown tool names: {sorted(unknown)}")

    dispatcher = MathToolDispatcher(timeout=20)
    client = InternChatClient(timeout=90, max_retries=1)
    model = os.environ.get("INTERN_MODEL") or os.environ.get("INTERN_OPENAI_MODEL") or client.model
    records: list[dict[str, Any]] = []

    for index, case in enumerate(cases, start=1):
        name = case["tool_name"]
        record: dict[str, Any] = {
            "case": index,
            "tool_name": name,
            "problem": case["problem"],
            "expected": case["expected"],
        }
        try:
            first = client.chat(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Use exactly the one provided native statistical function. "
                            "Extract every required argument exactly from the problem. "
                            "Return exactly one native tool call and no prose. Do not solve "
                            "the task in response content."
                        ),
                    },
                    {"role": "user", "content": case["problem"]},
                ],
                tools=dispatcher.openai_tools_for_names([name]),
                tool_choice="required",
                temperature=0,
                max_tokens=1024,
            )
            first_choice = first.choices[0]
            first_message = first_choice.message
            calls = list(first_message.tool_calls or [])
            record.update(
                {
                    "first_response_id": first.id,
                    "first_finish_reason": first_choice.finish_reason,
                    "first_content": first_message.content,
                    "first_tool_call_count": len(calls),
                }
            )
            if len(calls) != 1:
                raise RuntimeError(f"expected one tool call, received {len(calls)}")

            call = calls[0]
            arguments = json.loads(call.function.arguments)
            execution = dispatcher.execute(
                {
                    "request_id": call.id,
                    "tool_name": call.function.name,
                    "arguments": arguments,
                },
                active_tools=[name],
            )
            execution_passed = (
                call.function.name == name
                and execution.status == "success"
                and bool(case["check"](execution.result))
            )
            record.update(
                {
                    "returned_tool": call.function.name,
                    "raw_arguments": call.function.arguments,
                    "arguments": arguments,
                    "execution_status": execution.status,
                    "execution_result": execution.result,
                    "execution_error": execution.message or execution.error,
                    "tool_call_and_execution_passed": execution_passed,
                }
            )
            if not execution_passed:
                raise RuntimeError("tool call or local execution did not match expected result")

            tool_content = json.dumps(
                {
                    "request_id": call.id,
                    "tool_name": name,
                    "status": execution.status,
                    "result": execution.result,
                    "result_type": execution.result_type,
                },
                ensure_ascii=False,
            )
            second = client.chat(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "The native tool result is authoritative. Make the next decision "
                            "using that result. Call submit_answer now and copy the exact result "
                            "into final_answer. Do not recompute, alter notation, or omit it."
                        ),
                    },
                    {"role": "user", "content": case["problem"]},
                    _assistant_tool_message(first_message, call),
                    {"role": "tool", "tool_call_id": call.id, "content": tool_content},
                ],
                tools=control_tool_schemas(["submit_answer"]),
                tool_choice={"type": "function", "function": {"name": "submit_answer"}},
                temperature=0,
                max_tokens=1024,
            )
            second_choice = second.choices[0]
            second_message = second_choice.message
            second_calls = list(second_message.tool_calls or [])
            record.update(
                {
                    "second_response_id": second.id,
                    "second_finish_reason": second_choice.finish_reason,
                    "second_content": second_message.content,
                    "second_tool_call_count": len(second_calls),
                }
            )
            if len(second_calls) != 1 or second_calls[0].function.name != "submit_answer":
                raise RuntimeError("second response did not call submit_answer")
            submit_arguments = json.loads(second_calls[0].function.arguments)
            final_answer = str(submit_arguments.get("final_answer") or "")
            recalled = case["expected"] in final_answer
            record.update(
                {
                    "submit_arguments": submit_arguments,
                    "result_recalled_for_next_decision": recalled,
                    "passed": bool(execution_passed and recalled),
                }
            )
        except Exception as exc:
            record.setdefault("passed", False)
            record.update({"error_type": type(exc).__name__, "error": str(exc)})

        records.append(record)
        print(json.dumps(record, ensure_ascii=False), flush=True)

    summary = {
        "model": model,
        "total": len(records),
        "tool_call_and_execution_passed": sum(
            bool(item.get("tool_call_and_execution_passed")) for item in records
        ),
        "result_recalled_for_next_decision": sum(
            bool(item.get("result_recalled_for_next_decision")) for item in records
        ),
        "passed": sum(bool(item.get("passed")) for item in records),
        "failed": sum(not bool(item.get("passed")) for item in records),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        stream.write(json.dumps({"summary": summary}, ensure_ascii=False) + "\n")
    print(json.dumps({"summary": summary, "output": str(args.output)}, ensure_ascii=False))
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
