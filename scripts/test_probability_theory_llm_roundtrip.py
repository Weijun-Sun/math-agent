"""Run real Intern tool-call and tool-result round-trip checks for probability tools."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time
from typing import Any

import sympy


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.agent_algorithms.openai_math.reasoning.control_tools import control_tool_schemas
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")


CASES: tuple[dict[str, Any], ...] = (
    {
        "tool_name": "conditional_probability",
        "problem": "Given P(A and B)=1/4 and P(B)=1/2, compute P(A|B).",
        "arguments": {"p_a_and_b": "1/4", "p_b": "1/2"},
    },
    {
        "tool_name": "total_probability",
        "problem": "A partition has P(B1)=1/4 and P(B2)=3/4, with P(A|B1)=1/2 and P(A|B2)=2/3. Compute P(A).",
        "arguments": {
            "part_probabilities": ["1/4", "3/4"],
            "conditional_probabilities": ["1/2", "2/3"],
        },
    },
    {
        "tool_name": "bayes_probability",
        "problem": "Use Bayes' rule with prior P(H)=1/5, likelihood P(E|H)=3/4, and evidence P(E)=1/2 to compute P(H|E).",
        "arguments": {"prior": "1/5", "likelihood": "3/4", "evidence": "1/2"},
    },
    {
        "tool_name": "are_independent",
        "problem": "Test whether events A and B are independent when P(A)=1/2, P(B)=1/3, and P(A and B)=1/6.",
        "arguments": {"p_a": "1/2", "p_b": "1/3", "p_a_and_b": "1/6"},
    },
    {
        "tool_name": "expectation_discrete",
        "problem": "For X taking values 0, 1, 2 with probabilities 1/4, 1/2, 1/4, compute E[X].",
        "arguments": {"values": [0, 1, 2], "probabilities": ["1/4", "1/2", "1/4"]},
    },
    {
        "tool_name": "variance_discrete",
        "problem": "For X taking values 0, 1, 2 with probabilities 1/4, 1/2, 1/4, compute Var(X).",
        "arguments": {"values": [0, 1, 2], "probabilities": ["1/4", "1/2", "1/4"]},
    },
    {
        "tool_name": "covariance_discrete",
        "problem": "For paired outcomes (X,Y)=(0,1) and (1,3), each with probability 1/2, compute Cov(X,Y).",
        "arguments": {"x_values": [0, 1], "y_values": [1, 3], "probabilities": ["1/2", "1/2"]},
    },
    {
        "tool_name": "bernoulli_stats",
        "problem": "For X distributed as Bernoulli(p=1/4), compute its mean and variance.",
        "arguments": {"p": "1/4"},
    },
    {
        "tool_name": "binomial_stats",
        "problem": "For X distributed as Binomial(n=4,p=1/2), compute its mean and variance.",
        "arguments": {"n": 4, "p": "1/2"},
    },
    {
        "tool_name": "poisson_stats",
        "problem": "For X distributed as Poisson with rate lambda=3, compute its mean and variance.",
        "arguments": {"lam": 3},
    },
    {
        "tool_name": "uniform_continuous_stats",
        "problem": "For X distributed uniformly on the continuous interval [0,2], compute its mean and variance.",
        "arguments": {"a": 0, "b": 2},
    },
    {
        "tool_name": "exponential_stats",
        "problem": "For an exponential random variable with rate lambda=2, compute its mean and variance.",
        "arguments": {"rate": 2},
    },
    {
        "tool_name": "normal_standard_cdf",
        "problem": "Compute the standard normal CDF Phi(0)=P(Z<=0) for Z~N(0,1).",
        "arguments": {"x": 0},
    },
    {
        "tool_name": "binomial_pmf",
        "problem": "For X~Binomial(n=4,p=1/2), compute P(X=2).",
        "arguments": {"n": 4, "k": 2, "p": "1/2"},
    },
    {
        "tool_name": "binomial_cdf",
        "problem": "For X~Binomial(n=4,p=1/2), compute P(X<=2).",
        "arguments": {"n": 4, "k": 2, "p": "1/2"},
    },
    {
        "tool_name": "poisson_pmf",
        "problem": "For X~Poisson(lambda=1), compute P(X=2).",
        "arguments": {"k": 2, "lam": 1},
    },
    {
        "tool_name": "poisson_cdf",
        "problem": "For X~Poisson(lambda=1), compute P(X<=2).",
        "arguments": {"k": 2, "lam": 1},
    },
    {
        "tool_name": "normal_pdf",
        "problem": "Evaluate the density of N(mean=0,sigma=1) at x=0.",
        "arguments": {"x": 0, "mean": 0, "sigma": 1},
    },
    {
        "tool_name": "normal_cdf",
        "problem": "Evaluate P(X<=0) for X~N(mean=0,sigma=1).",
        "arguments": {"x": 0, "mean": 0, "sigma": 1},
    },
    {
        "tool_name": "exponential_pdf",
        "problem": "Evaluate the exponential density with rate lambda=2 at x=1.",
        "arguments": {"x": 1, "rate": 2},
    },
    {
        "tool_name": "exponential_cdf",
        "problem": "Evaluate the exponential CDF with rate lambda=2 at x=1.",
        "arguments": {"x": 1, "rate": 2},
    },
    {
        "tool_name": "continuous_expectation",
        "problem": "For the density f(x)=2*x on 0<=x<=1, compute E[X] by integration.",
        "arguments": {"pdf": "2*x", "variable": "x", "lower": 0, "upper": 1},
    },
    {
        "tool_name": "continuous_variance",
        "problem": "For the density f(x)=2*x on 0<=x<=1, compute Var(X) by integration.",
        "arguments": {"pdf": "2*x", "variable": "x", "lower": 0, "upper": 1},
    },
    {
        "tool_name": "probability_from_pdf",
        "problem": "For the density f(x)=2*x on 0<=x<=1, compute P(0<=X<=1).",
        "arguments": {"pdf": "2*x", "variable": "x", "lower": 0, "upper": 1},
    },
    {
        "tool_name": "moment_generating_function_discrete",
        "problem": "For X taking values 0 and 1 with probabilities 1/2 and 1/2, construct M_X(t)=E[exp(tX)] using t as the MGF variable.",
        "arguments": {"values": [0, 1], "probabilities": ["1/2", "1/2"], "variable": "t"},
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
    parser.add_argument("--tool", action="append", default=[])
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "outputs" / "probability_theory_llm_roundtrip.jsonl",
    )
    return parser.parse_args()


def _scalar_equal(actual: Any, expected: Any) -> bool:
    if actual == expected:
        return True
    try:
        return sympy.simplify(sympy.sympify(actual) - sympy.sympify(expected)) == 0
    except (TypeError, ValueError, sympy.SympifyError):
        return False


def _value_equal(actual: Any, expected: Any) -> bool:
    if isinstance(actual, dict) and isinstance(expected, dict):
        return set(actual) == set(expected) and all(
            _value_equal(actual[key], expected[key]) for key in actual
        )
    if isinstance(actual, (list, tuple)) and isinstance(expected, (list, tuple)):
        return len(actual) == len(expected) and all(
            _value_equal(left, right) for left, right in zip(actual, expected)
        )
    return _scalar_equal(actual, expected)


def _arguments_match(actual: dict[str, Any], expected: dict[str, Any]) -> bool:
    defaults = {
        "mean": 0,
        "sigma": 1,
        "variable": "x",
        "lower": "-oo",
        "upper": "oo",
    }
    return all(
        _value_equal(actual.get(name, defaults.get(name)), value)
        for name, value in expected.items()
    )


def _result_recalled(answer: str, expected: Any) -> bool:
    text = str(answer or "")
    if isinstance(expected, dict):
        lowered = text.lower()
        return all(
            key.lower() in lowered and _result_recalled(text, value)
            for key, value in expected.items()
        )
    if isinstance(expected, bool):
        lowered = text.lower()
        if expected:
            return "true" in lowered or ("independent" in lowered and "not independent" not in lowered)
        return "false" in lowered or "not independent" in lowered
    if str(expected) in text:
        return True
    try:
        return sympy.simplify(sympy.sympify(text) - sympy.sympify(expected)) == 0
    except (TypeError, ValueError, sympy.SympifyError):
        return False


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

    def chat_with_spacing(**kwargs: Any) -> Any:
        time.sleep(4)
        for attempt in range(3):
            try:
                return client.chat(**kwargs)
            except Exception as exc:
                if "-20048" not in str(exc) or attempt == 2:
                    raise
                time.sleep(20 * (attempt + 1))
        raise RuntimeError("unreachable")

    for index, case in enumerate(cases, start=1):
        name = case["tool_name"]
        record: dict[str, Any] = {
            "case": index,
            "tool_name": name,
            "problem": case["problem"],
            "expected_arguments": case["arguments"],
        }
        try:
            expected_result = dispatcher.registry[name].func(**case["arguments"])
            record["expected_result"] = expected_result
            first = chat_with_spacing(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Use exactly the one provided native probability function for this task. "
                            "Extract all arguments precisely, return exactly one native tool call, "
                            "and do not solve the problem in response content. Use the native parameter "
                            "types from the schema; for sequence parameters, send an actual array, never "
                            "a quoted string containing an array."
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
                and _arguments_match(arguments, case["arguments"])
                and execution.status == "success"
                and _value_equal(execution.result, expected_result)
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
                    "tool_name": name,
                    "request_id": call.id,
                    "status": execution.status,
                    "result": execution.result,
                },
                ensure_ascii=False,
            )
            second = chat_with_spacing(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "The deterministic tool result is authoritative. Read it and use it for the next "
                            "decision. Call submit_answer now and copy the result faithfully into final_answer. "
                            "Do not recompute or change its mathematical meaning."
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
            recalled = _result_recalled(final_answer, expected_result)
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
