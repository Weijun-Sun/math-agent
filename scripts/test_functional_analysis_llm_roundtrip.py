"""Test Functional Analysis tools through a real Intern tool-result round trip."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.agent_algorithms.openai_math.reasoning.control_tools import control_tool_schemas
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")


CASES = (
    {
        "tool_name": "functional_inner_product",
        "problem": "Compute the standard conjugate inner product <a,b> for a=(1+I,2) and b=(1,3-I).",
        "expected": "7 - 3*I",
    },
    {
        "tool_name": "lp_norm",
        "problem": "Compute the finite-dimensional L2 norm of the vector (3,4). Use p=2.",
        "expected": "5",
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
        default=ROOT / "outputs" / "functional_analysis_llm_roundtrip.jsonl",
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
                        "content": "Use exactly the one provided native function. Return one tool call and no prose.",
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
                and execution.result == case["expected"]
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
            second = client.chat(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "The tool result is authoritative. Use it for the next decision. "
                            "Call submit_answer now and copy the exact result into final_answer. "
                            "Do not recompute, change notation, or omit the result."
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
