"""Offline full-flow audit for main -> helper -> code agent -> main."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from math_agent.mathmcp.code_agent import CodeAgentLLM
from math_agent.mathmcp.helper_llm import LocalGoalLLM
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher


INPUT = ROOT / "data" / "helper_code_agent_roundtrip_eval.jsonl"
OUTPUT = ROOT / "outputs" / "helper_code_agent_flow_local"


def native_tool_response(name: str, arguments: dict[str, Any], call_id: str) -> dict[str, Any]:
    return {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": call_id,
                            "type": "function",
                            "function": {
                                "name": name,
                                "arguments": json.dumps(arguments),
                            },
                        }
                    ],
                }
            }
        ]
    }


def last_tool_payload(messages: list[dict[str, Any]], name: str) -> dict[str, Any]:
    for message in reversed(messages):
        if message.get("role") == "tool" and message.get("name") == name:
            payload = json.loads(str(message.get("content") or "{}"))
            if not isinstance(payload, dict):
                raise AssertionError(f"{name} tool payload is not an object")
            return payload
    raise AssertionError(f"missing role=tool message for {name}")


class ScriptedCodeClient:
    def __init__(self, expected: str) -> None:
        self.expected = expected
        self.requests: list[dict[str, Any]] = []

    def chat(self, **kwargs: Any) -> dict[str, Any]:
        self.requests.append(kwargs)
        if len(self.requests) == 1:
            return native_tool_response(
                "run_python_code",
                {
                    "code": f"print({self.expected!r})",
                    "purpose": "Compute the requested local numeric value.",
                },
                "code_run_1",
            )
        execution = last_tool_payload(kwargs["messages"], "run_python_code")
        observed = str(execution.get("stdout") or "").strip().splitlines()[-1]
        return native_tool_response(
            "submit_code_result",
            {
                "result": observed,
                "status": "success",
                "method": "numeric_check",
                "code_summary": "The generated Python program executed successfully.",
            },
            "code_submit_1",
        )


class ScriptedHelperClient:
    def __init__(self, problem: str) -> None:
        self.problem = problem
        self.requests: list[dict[str, Any]] = []

    def chat(self, **kwargs: Any) -> dict[str, Any]:
        self.requests.append(kwargs)
        if len(self.requests) == 1:
            return native_tool_response(
                "solve_code_agent",
                {
                    "local_goal": self.problem,
                    "context": "The goal is self-contained.",
                    "expected_output": "Return the exact numeric value.",
                },
                "helper_code_1",
            )
        code_result = last_tool_payload(kwargs["messages"], "solve_code_agent")
        return native_tool_response(
            "submit_local_result",
            {
                "result": str(code_result.get("result") or ""),
                "status": "success" if code_result.get("status") == "success" else "uncertain",
            },
            "helper_submit_1",
        )


class ScriptedMainClient:
    def __init__(self, problem: str) -> None:
        self.problem = problem
        self.requests: list[dict[str, Any]] = []

    def chat(self, **kwargs: Any) -> dict[str, Any]:
        self.requests.append(kwargs)
        if len(self.requests) == 1:
            return native_tool_response(
                "solve_local_goal",
                {
                    "local_goal": self.problem,
                    "context": "The original numeric question is self-contained.",
                    "expected_output": "Return the exact numeric answer.",
                },
                "main_helper_1",
            )
        helper_result = last_tool_payload(kwargs["messages"], "solve_local_goal")
        nested = helper_result.get("result")
        if not isinstance(nested, dict):
            raise AssertionError("main did not receive structured helper result")
        return native_tool_response(
            "submit_final_answer",
            {"final_answer": str(nested.get("result") or "")},
            "main_submit_1",
        )


def emit(events_path: Path, events: list[dict[str, Any]], event_type: str, **payload: Any) -> None:
    event = {
        "event_id": len(events) + 1,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "type": event_type,
        **payload,
    }
    events.append(event)
    with events_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")


def run_item(item: dict[str, Any]) -> dict[str, Any]:
    idx = item.get("idx", 0)
    stem = f"item_{idx}"
    events_path = OUTPUT / f"{stem}.events.jsonl"
    output_path = OUTPUT / f"{stem}.json"
    events_path.write_text("", encoding="utf-8")
    events: list[dict[str, Any]] = []
    problem = str(item.get("problem") or "")
    expected = str(item.get("expected_answer") or "")

    main_client = ScriptedMainClient(problem)
    helper_client = ScriptedHelperClient(problem)
    code_client = ScriptedCodeClient(expected)
    code_agent = CodeAgentLLM(code_client, max_iterations=3, code_timeout=5.0)
    helper = LocalGoalLLM(helper_client, code_agent_llm=code_agent, max_iterations=4)
    dispatcher = MathToolDispatcher(helper_llm=helper, timeout=30.0)
    solve_local_schema = dispatcher.openai_tools_for_names(["solve_local_goal"])

    main_first = main_client.chat(
        messages=[{"role": "user", "content": problem}],
        tools=solve_local_schema,
        tool_choice={"type": "function", "function": {"name": "solve_local_goal"}},
        max_tokens=2048,
    )
    main_call = main_first["choices"][0]["message"]["tool_calls"][0]
    main_args = json.loads(main_call["function"]["arguments"])
    emit(events_path, events, "main_to_helper", arguments=main_args)
    assert set(main_args) == {"local_goal", "context", "expected_output"}

    helper_result = dispatcher.execute(
        {
            "id": main_call["id"],
            "tool_name": "solve_local_goal",
            "arguments": main_args,
        },
        active_tools=["solve_local_goal"],
    ).to_dict()
    emit(events_path, events, "helper_to_main", result=helper_result)
    assert helper_result["status"] == "llm_returned"
    assert helper_result["result"]["status"] == "success"

    helper_first_tools = [x["function"]["name"] for x in helper_client.requests[0]["tools"]]
    helper_second_tools = [x["function"]["name"] for x in helper_client.requests[1]["tools"]]
    assert helper_first_tools == ["solve_code_agent", "submit_local_result"]
    assert helper_second_tools == ["submit_local_result"]
    helper_code_message = last_tool_payload(helper_client.requests[1]["messages"], "solve_code_agent")
    assert helper_code_message["result"] == expected
    emit(events_path, events, "helper_code_result_consumed", result=helper_code_message)

    code_first_tools = [x["function"]["name"] for x in code_client.requests[0]["tools"]]
    code_second_tools = [x["function"]["name"] for x in code_client.requests[1]["tools"]]
    assert code_first_tools == ["run_python_code"]
    assert code_second_tools == ["submit_code_result"]
    code_execution = last_tool_payload(code_client.requests[1]["messages"], "run_python_code")
    assert code_execution["status"] == "success"
    emit(events_path, events, "code_execution_consumed", result=code_execution)

    main_messages = [
        {"role": "user", "content": problem},
        {"role": "tool", "tool_call_id": main_call["id"], "name": "solve_local_goal", "content": json.dumps(helper_result)},
    ]
    main_final = main_client.chat(
        messages=main_messages,
        tools=[{"type": "function", "function": {"name": "submit_final_answer", "description": "submit", "parameters": {"type": "object", "properties": {"final_answer": {"type": "string"}}, "required": ["final_answer"]}}}],
        tool_choice={"type": "function", "function": {"name": "submit_final_answer"}},
        max_tokens=2048,
    )
    final_args = json.loads(main_final["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"])
    assert final_args["final_answer"] == expected
    emit(events_path, events, "main_final_answer", answer=final_args["final_answer"])

    result = {
        "idx": idx,
        "status": "pass",
        "expected_answer": expected,
        "final_answer": final_args["final_answer"],
        "events": len(events),
        "event_stream": str(events_path),
        "helper_tools": [helper_first_tools, helper_second_tools],
        "code_tools": [code_first_tools, code_second_tools],
        "code_agent_private_context": code_agent.context_snapshot(),
    }
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    return result


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    items = [json.loads(line) for line in INPUT.read_text(encoding="utf-8").splitlines() if line.strip()]
    results = [run_item(item) for item in items]
    summary = {
        "total": len(results),
        "pass": sum(result["status"] == "pass" for result in results),
        "items": results,
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["pass"] == summary["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
