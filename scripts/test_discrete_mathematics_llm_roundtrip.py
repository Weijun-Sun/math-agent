"""Run an end-to-end Intern Tool Call and tool-result round-trip test.

Each case exposes exactly one discrete-mathematics tool in the first request.
The local dispatcher executes the returned arguments. A second request exposes
only the native submit_answer control tool and checks whether the model carries
the tool result into its next decision.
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


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")


Check = Callable[[Any], bool]


def _equals(expected: Any) -> Check:
    return lambda value: value == expected


def _set_equals(expected: set[Any]) -> Check:
    return lambda value: isinstance(value, list) and set(value) == expected


def _mapping(expected: dict[str, Any]) -> Check:
    def check(value: Any) -> bool:
        if not isinstance(value, dict):
            return False
        for key, expected_value in expected.items():
            actual_value = value.get(key)
            if isinstance(expected_value, set):
                if not isinstance(actual_value, list) or set(actual_value) != expected_value:
                    return False
            elif actual_value != expected_value:
                return False
        return set(value) == set(expected)

    return check


CASES: tuple[dict[str, Any], ...] = (
    {"tool_name": "cayley_tree_count", "problem": "How many labeled trees are there on 4 labeled vertices?", "arguments": {"n": 4}, "check": _equals(16)},
    {"tool_name": "combination_count", "problem": "How many unordered ways are there to choose 2 distinct objects from 5 objects?", "arguments": {"n": 5, "k": 2}, "check": _equals(10)},
    {"tool_name": "euler_planar_edge_bound", "problem": "For a simple connected planar graph with 5 vertices, what is the Euler upper bound on the number of edges?", "arguments": {"vertices": 5}, "check": _equals(9)},
    {"tool_name": "fibonacci_number", "problem": "Using F_0=0 and F_1=1, compute F_10.", "arguments": {"n": 10}, "check": _equals(55)},
    {"tool_name": "function_properties", "problem": "Check whether the explicit function f maps 1 to a and 2 to b, with domain {1,2} and codomain {a,b}.", "arguments": {"domain": [1, 2], "codomain": ["a", "b"], "mapping_keys": ["1", "2"], "mapping_values": ["a", "b"]}, "check": _mapping({"well_defined": True, "injective": True, "surjective": True, "bijective": True})},
    {"tool_name": "graph_adjacency", "problem": "Build the adjacency mapping of the undirected graph with edges (a,b) and (b,c).", "arguments": {"edges": [["a", "b"], ["b", "c"]]}, "check": _mapping({"a": {"b"}, "b": {"a", "c"}, "c": {"b"}})},
    {"tool_name": "inclusion_exclusion_counts", "problem": "Given S1=20, S2=7, and S3=1, compute the inclusion-exclusion union total.", "arguments": {"counts": [20, 7, 1]}, "check": _equals(14)},
    {"tool_name": "is_connected", "problem": "Determine whether the undirected graph with edges (a,b),(b,c) is connected on vertices a,b,c.", "arguments": {"edges": [["a", "b"], ["b", "c"]], "nodes": ["a", "b", "c"]}, "check": _equals(True)},
    {"tool_name": "multiset_combination_count", "problem": "How many multisets of size 2 can be selected from 3 object types?", "arguments": {"n": 3, "k": 2}, "check": _equals(6)},
    {"tool_name": "permutation_count", "problem": "How many ordered selections of 2 distinct objects can be made from 5 objects?", "arguments": {"n": 5, "k": 2}, "check": _equals(20)},
    {"tool_name": "recurrence_linear_first_order", "problem": "Find the closed form for a_n=2a_(n-1)+3 for n>=1 with a_0=1.", "arguments": {"c": 2, "d": 3, "a0": 1}, "check": _equals("a_n = 2^n * 1 + 3 * (2^n - 1) / (2 - 1)")},
    {"tool_name": "relation_properties", "problem": "Check reflexivity, symmetry, transitivity, and equivalence for R={(1,1),(2,2),(1,2),(2,1)} on {1,2}.", "arguments": {"elements": [1, 2], "relation": [[1, 1], [2, 2], [1, 2], [2, 1]]}, "check": _mapping({"reflexive": True, "symmetric": True, "transitive": True, "equivalence": True})},
    {"tool_name": "rule_combinatorics_counting", "problem": "从5个不同元素中选出2个，有多少种选法？", "arguments": {"problem": "从5个不同元素中选出2个，有多少种选法？"}, "check": lambda value: isinstance(value, dict) and value.get("final_answer") == "10"},
    {"tool_name": "set_difference", "problem": "Compute A minus B for A={1,2,3} and B={2,4}.", "arguments": {"a": [1, 2, 3], "b": [2, 4]}, "check": _set_equals({1, 3})},
    {"tool_name": "set_intersection", "problem": "Compute the intersection of {1,2,3} and {2,3,4}.", "arguments": {"sets": [[1, 2, 3], [2, 3, 4]]}, "check": _set_equals({2, 3})},
    {"tool_name": "set_union", "problem": "Compute the union of {1,2} and {2,3}.", "arguments": {"sets": [[1, 2], [2, 3]]}, "check": _set_equals({1, 2, 3})},
    {"tool_name": "shortest_path_unweighted", "problem": "Find one shortest path from a to c in the undirected graph with edges (a,b) and (b,c).", "arguments": {"edges": [["a", "b"], ["b", "c"]], "start": "a", "target": "c"}, "check": _equals(["a", "b", "c"])},
    {"tool_name": "truth_table", "problem": "Generate the complete truth table for p & q using variables p and q.", "arguments": {"expression": "p & q", "variables": ["p", "q"]}, "check": lambda value: isinstance(value, list) and len(value) == 4 and value[-1].get("value") is True},
)


def _assistant_tool_message(message: Any, call: Any) -> dict[str, Any]:
    return {
        "role": "assistant",
        "content": message.content,
        "tool_calls": [{
            "id": call.id,
            "type": call.type,
            "function": {"name": call.function.name, "arguments": call.function.arguments},
        }],
    }


def _leaf_values(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [str(key) for key in value] + [item for child in value.values() for item in _leaf_values(child)]
    if isinstance(value, (list, tuple, set)):
        return [item for child in value for item in _leaf_values(child)]
    if isinstance(value, bool):
        return [str(value).lower(), str(value)]
    if value is None:
        return ["null", "None"]
    return [str(value)]


def _result_recalled(final_answer: str, result: Any) -> bool:
    answer = str(final_answer or "")
    if not answer.strip():
        return False
    return all(token in answer for token in _leaf_values(result))


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", action="append", default=[])
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "discrete_mathematics_llm_roundtrip.jsonl")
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
        record: dict[str, Any] = {"case": index, "tool_name": name, "problem": case["problem"]}
        try:
            first = client.chat(
                model=model,
                messages=[
                    {"role": "system", "content": "Use exactly the one provided native function. Return one tool call and no prose."},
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
            record.update({"first_response_id": first.id, "first_finish_reason": first_choice.finish_reason, "first_content": first_message.content, "first_tool_call_count": len(calls)})
            if len(calls) != 1:
                raise RuntimeError(f"expected one tool call, received {len(calls)}")
            call = calls[0]
            arguments = json.loads(call.function.arguments)
            record.update({"returned_tool": call.function.name, "raw_arguments": call.function.arguments, "arguments": arguments})
            execution = dispatcher.execute({"request_id": call.id, "tool_name": call.function.name, "arguments": arguments}, active_tools=[name])
            first_passed = call.function.name == name and execution.status in {"success", "llm_returned"} and bool(case["check"](execution.result))
            record.update({"execution_status": execution.status, "execution_result": execution.result, "execution_error": execution.message or execution.error, "tool_call_and_execution_passed": first_passed})
            if not first_passed:
                raise RuntimeError("tool call or local execution did not match the expected result")

            tool_content = json.dumps({"tool_name": name, "request_id": call.id, "status": execution.status, "result": execution.result}, ensure_ascii=False)
            second = client.chat(
                model=model,
                messages=[
                    {"role": "system", "content": "The tool result below is authoritative. Read it and use it for the next decision. Call submit_answer now, copying the complete tool result into final_answer. Do not recompute or omit fields."},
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
            record.update({"second_response_id": second.id, "second_finish_reason": second_choice.finish_reason, "second_content": second_message.content, "second_tool_call_count": len(second_calls)})
            if len(second_calls) != 1 or second_calls[0].function.name != "submit_answer":
                raise RuntimeError("second response did not call submit_answer")
            submit_call = second_calls[0]
            submit_args = json.loads(submit_call.function.arguments)
            recalled = _result_recalled(submit_args.get("final_answer", ""), execution.result)
            record.update({"submit_arguments": submit_args, "result_recalled_for_next_decision": recalled, "passed": bool(first_passed and recalled)})
        except Exception as exc:
            record.setdefault("passed", False)
            record.update({"error_type": type(exc).__name__, "error": str(exc)})
        records.append(record)
        print(json.dumps(record, ensure_ascii=False), flush=True)

    summary = {
        "model": model,
        "total": len(records),
        "tool_call_and_execution_passed": sum(bool(item.get("tool_call_and_execution_passed")) for item in records),
        "result_recalled_for_next_decision": sum(bool(item.get("result_recalled_for_next_decision")) for item in records),
        "passed": sum(bool(item.get("passed")) for item in records),
        "failed": sum(not bool(item.get("passed")) for item in records),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as stream:
        for item in records:
            stream.write(json.dumps(item, ensure_ascii=False) + "\n")
        stream.write(json.dumps({"summary": summary}, ensure_ascii=False) + "\n")
    print(json.dumps({"summary": summary, "output": str(args.output)}, ensure_ascii=False), flush=True)
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
