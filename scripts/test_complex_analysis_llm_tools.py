"""Run real Intern tool-selection and execution checks for Complex Analysis."""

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
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher


Check = Callable[[Any], bool]


def equals(expected: Any) -> Check:
    return lambda result: result == expected


def cr_satisfied(result: Any) -> bool:
    return isinstance(result, dict) and result.get("satisfied") is True


CASES: tuple[dict[str, Any], ...] = (
    {
        "tool_name": "complex_modulus",
        "problem": "Compute the exact modulus of z = 3 + 4i.",
        "expected": "5",
        "check": equals("5"),
    },
    {
        "tool_name": "complex_argument",
        "problem": "Compute the principal argument Arg(1+i) in radians.",
        "expected": "pi/4",
        "check": equals("pi/4"),
    },
    {
        "tool_name": "complex_conjugate",
        "problem": "Compute the exact complex conjugate of z = 2 - 5i.",
        "expected": "2 + 5*I",
        "check": equals("2 + 5*I"),
    },
    {
        "tool_name": "cauchy_riemann_check",
        "problem": (
            "For f(x+iy)=u(x,y)+i*v(x,y), check the Cauchy-Riemann equations "
            "for u(x,y)=x**2-y**2 and v(x,y)=2*x*y using variables x and y."
        ),
        "expected": {"satisfied": True, "u_x_minus_v_y": "0", "u_y_plus_v_x": "0"},
        "check": cr_satisfied,
    },
    {
        "tool_name": "residue_at",
        "problem": "Compute the exact residue of f(z)=1/((z-2)*(z-3)**2) at the finite point z=2.",
        "expected": "1",
        "check": equals("1"),
    },
    {
        "tool_name": "mobius_transform",
        "problem": "Evaluate (a*z+b)/(c*z+d) at z=1 for a=2, b=1, c=1, d=3.",
        "expected": "3/4",
        "check": equals("3/4"),
    },
    {
        "tool_name": "rule_simple_residue",
        "problem": "Find the residue of f(z)=$\\frac{1}{(z-2)(z-3)^2}$ at z=2.",
        "expected": "1",
        "check": lambda result: isinstance(result, dict) and result.get("final_answer") == "1",
    },
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", action="append", default=[], help="Run only this tool; repeatable")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "outputs" / "complex_analysis_llm_tools.jsonl",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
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
            response = client.chat(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Use the one provided native function tool for this local complex-analysis task. "
                            "Extract every required argument exactly from the problem. Return exactly one tool "
                            "call and no prose. Do not solve the task in content."
                        ),
                    },
                    {"role": "user", "content": case["problem"]},
                ],
                tools=dispatcher.openai_tools_for_names([name]),
                tool_choice="required",
                temperature=0,
                max_tokens=1024,
            )
            choice = response.choices[0]
            message = choice.message
            calls = list(message.tool_calls or [])
            record.update(
                {
                    "response_id": response.id,
                    "finish_reason": choice.finish_reason,
                    "response_content": message.content,
                    "tool_call_count": len(calls),
                }
            )
            if len(calls) != 1:
                raise RuntimeError(f"expected one tool call, received {len(calls)}")

            call = calls[0]
            record["returned_tool"] = call.function.name
            record["raw_arguments"] = call.function.arguments
            arguments = json.loads(call.function.arguments)
            record["arguments"] = arguments
            execution = dispatcher.execute(
                {
                    "request_id": call.id,
                    "tool_name": call.function.name,
                    "arguments": arguments,
                },
                active_tools=[name],
            )
            record.update(
                {
                    "execution_status": execution.status,
                    "result": execution.result,
                    "execution_error": execution.message or execution.error,
                    "passed": (
                        call.function.name == name
                        and execution.status == "success"
                        and bool(case["check"](execution.result))
                    ),
                }
            )
        except Exception as exc:
            record.update({"passed": False, "error_type": type(exc).__name__, "error": str(exc)})

        records.append(record)
        print(json.dumps(record, ensure_ascii=False), flush=True)

    summary = {
        "model": model,
        "total": len(records),
        "passed": sum(bool(record.get("passed")) for record in records),
        "failed": sum(not bool(record.get("passed")) for record in records),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        handle.write(json.dumps({"summary": summary}, ensure_ascii=False) + "\n")
    print(json.dumps({"summary": summary, "output": str(args.output)}, ensure_ascii=False))
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
