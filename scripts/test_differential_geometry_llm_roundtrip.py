"""Test Intern tool calls and tool-result round trips for Differential Geometry."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher
from math_agent.schemas.model_response_adapter import normalize_model_response


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")


Check = Callable[[Any], bool]


def equals(expected: Any) -> Check:
    return lambda result: result == expected


def object_fields(*fields: str) -> Check:
    return lambda result: isinstance(result, dict) and all(field in result for field in fields)


CASES: tuple[dict[str, Any], ...] = (
    {
        "tool_name": "curvature_parametric",
        "problem": "Compute the curvature of the plane curve x(t)=cos(t), y(t)=sin(t).",
        "expected": "1",
        "check": equals("1"),
    },
    {
        "tool_name": "line_integral_scalar",
        "problem": (
            "Compute the scalar line integral of field F(x,y)=x**2+y**2 along "
            "the curve r(t)=(t,t) for 0<=t<=1."
        ),
        "expected": "2*sqrt(2)/3",
        "check": equals("2*sqrt(2)/3"),
    },
    {
        "tool_name": "space_curve_arc_length",
        "problem": "Compute the arc length of r(t)=(t,0,0) for 0<=t<=2.",
        "expected": "2",
        "check": equals("2"),
    },
    {
        "tool_name": "space_curve_curvature_torsion",
        "problem": (
            "For r(t)=(cos(t), sin(t), t), compute curvature and torsion at t=0."
        ),
        "expected": {"kappa": "1/2", "torsion": "1/2"},
        "check": object_fields("kappa", "torsion"),
    },
    {
        "tool_name": "space_curve_frenet_frame",
        "problem": "For r(t)=(t,t**2,0), compute the Frenet frame T, N, B at t=0.",
        "expected": {
            "T": "Matrix([[1], [0], [0]])",
            "N": "Matrix([[0], [1], [0]])",
            "B": "Matrix([[0], [0], [1]])",
        },
        "check": object_fields("T", "N", "B"),
    },
    {
        "tool_name": "surface_christoffel_symbols",
        "problem": "For the plane r(u,v)=(u,v,0), compute the nonzero Christoffel symbols.",
        "expected": {},
        "check": equals({}),
    },
    {
        "tool_name": "surface_first_fundamental_form",
        "problem": "For the plane r(u,v)=(u,v,0), compute E, F, and G.",
        "expected": {"E": "1", "F": "0", "G": "1"},
        "check": equals({"E": "1", "F": "0", "G": "1"}),
    },
    {
        "tool_name": "surface_gauss_mean_curvature",
        "problem": "For the plane r(u,v)=(u,v,0), compute Gaussian curvature K and mean curvature H.",
        "expected": {"K": "0", "H": "0"},
        "check": equals({"K": "0", "H": "0"}),
    },
    {
        "tool_name": "surface_second_fundamental_form",
        "problem": "For the plane r(u,v)=(u,v,0), compute L, M, and N using normal r_u cross r_v.",
        "expected": {"L": "0", "M": "0", "N": "0"},
        "check": equals({"L": "0", "M": "0", "N": "0"}),
    },
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", action="append", default=[], help="Run only this tool; repeatable")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "outputs" / "differential_geometry_llm_roundtrip.jsonl",
    )
    return parser.parse_args()


def _extract_json(content: str | None) -> dict[str, Any] | None:
    text = (content or "").strip()
    if not text:
        return None
    candidates = [text]
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL | re.IGNORECASE)
    if fenced:
        candidates.insert(0, fenced.group(1))
    object_match = re.search(r"\{.*\}", text, re.DOTALL)
    if object_match:
        candidates.append(object_match.group(0))
    for candidate in candidates:
        try:
            value = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    return None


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


def _semantically_equal(actual: Any, expected: Any) -> bool:
    """Compare JSON results while allowing numeric strings to become numbers."""

    if actual == expected:
        return True
    if isinstance(actual, (int, float)) and isinstance(expected, str):
        try:
            return str(actual) == expected
        except Exception:
            return False
    if isinstance(actual, str) and isinstance(expected, (int, float)):
        return actual == str(expected)
    if isinstance(actual, dict) and isinstance(expected, dict):
        return set(actual) == set(expected) and all(
            _semantically_equal(actual[key], expected[key]) for key in actual
        )
    return False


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
            tool_schema = dispatcher.openai_tools_for_names([name])
            first_response = client.chat(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Use the one provided native function tool for this local differential-geometry task. "
                            "Extract every required argument exactly. Return exactly one tool call and no prose."
                        ),
                    },
                    {"role": "user", "content": case["problem"]},
                ],
                tools=tool_schema,
                tool_choice="required",
                temperature=0,
                max_tokens=1024,
            )
            first_choice = first_response.choices[0]
            first_message = first_choice.message
            calls = list(first_message.tool_calls or [])
            record.update(
                {
                    "first_response_id": first_response.id,
                    "first_finish_reason": first_choice.finish_reason,
                    "first_content": first_message.content,
                    "first_tool_call_count": len(calls),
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
                    "execution_result": execution.result,
                    "execution_error": execution.message or execution.error,
                    "tool_call_and_execution_passed": (
                        call.function.name == name
                        and execution.status == "success"
                        and bool(case["check"](execution.result))
                    ),
                }
            )
            if execution.status != "success":
                record["error_type"] = "tool_execution"
                record["error"] = execution.message or execution.error
                records.append(record)
                print(json.dumps(record, ensure_ascii=False), flush=True)
                continue

            tool_content = json.dumps(
                {
                    "tool_name": name,
                    "status": execution.status,
                    "result": execution.result,
                },
                ensure_ascii=False,
            )
            second_response = client.chat(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are receiving one deterministic mathematical tool result. Do not call any tool. "
                            "Return only a JSON object with exactly these fields: conclusion, result, status. "
                            "Preserve the result exactly, do not recompute or change mathematical notation."
                        ),
                    },
                    {"role": "user", "content": case["problem"]},
                    _assistant_tool_message(first_message, call),
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": tool_content,
                    },
                    {
                        "role": "user",
                        "content": "Read the tool result and organize it into the requested JSON object now.",
                    },
                ],
                temperature=0,
                max_tokens=1024,
            )
            second_message = second_response.choices[0].message
            normalized_second = normalize_model_response(second_response)
            organized = _extract_json(normalized_second.content)
            record.update(
                {
                    "second_response_id": second_response.id,
                    "second_finish_reason": second_response.choices[0].finish_reason,
                    "second_content": normalized_second.content,
                    "second_reasoning_content": getattr(second_message, "reasoning_content", None),
                    "second_tool_call_count": len(normalized_second.tool_calls),
                    "organized_result": organized,
                    "roundtrip_exact_passed": (
                        not normalized_second.tool_calls
                        and isinstance(organized, dict)
                        and organized.get("status") == "success"
                        and organized.get("result") == execution.result
                    ),
                    "roundtrip_semantic_passed": (
                        not normalized_second.tool_calls
                        and isinstance(organized, dict)
                        and organized.get("status") == "success"
                        and _semantically_equal(organized.get("result"), execution.result)
                    ),
                }
            )
            record["passed"] = bool(
                record["tool_call_and_execution_passed"]
                and record["roundtrip_exact_passed"]
            )
        except Exception as exc:
            record.update({"passed": False, "error_type": type(exc).__name__, "error": str(exc)})

        records.append(record)
        print(json.dumps(record, ensure_ascii=False), flush=True)

    summary = {
        "model": model,
        "total": len(records),
        "tool_execution_passed": sum(bool(r.get("tool_call_and_execution_passed")) for r in records),
        "roundtrip_exact_passed": sum(bool(r.get("roundtrip_exact_passed")) for r in records),
        "roundtrip_semantic_passed": sum(bool(r.get("roundtrip_semantic_passed")) for r in records),
        "passed": sum(bool(r.get("passed")) for r in records),
        "failed": sum(not bool(r.get("passed")) for r in records),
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
