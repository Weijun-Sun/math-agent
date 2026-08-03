"""Exercise the native planning-tool handoff with real Intern requests.

This diagnostic intentionally runs only two main-agent turns per case:
the first turn is forced to call ``plan_solution_steps``; the second turn
receives the native tool result and must choose a normal solving action.
It is a focused integration test, not a full answer benchmark.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.agent_algorithms.openai_math.bootstrap import OpenAIMathEnvironment
from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.prompts import REASON_SYSTEM_PROMPT
from math_agent.agent_algorithms.openai_math.reasoning import conversation
from math_agent.schemas.model_response_adapter import ModelResponse, normalize_model_response


DEFAULT_FILES = [
    ROOT / "data" / "dodecagon_three_color_orbits_test.jsonl",
    ROOT / "data" / "helper_code_agent_roundtrip_eval.jsonl",
    ROOT / "data" / "conditional_random_walk_test.jsonl",
    ROOT / "data" / "card_averaging_problem.jsonl",
]


def _json(value: Any) -> Any:
    if hasattr(value, "to_dict"):
        return value.to_dict()
    return value


def _write_event(path: Path, event: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")


def _load_cases(paths: list[Path]) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for path in paths:
        with path.open("r", encoding="utf-8") as handle:
            for index, line in enumerate(handle):
                if line.strip():
                    item = json.loads(line)
                    cases.append({"source": str(path), "case": index, **item})
    return cases


def _first_turn_prompt(problem: str) -> str:
    return (
        "This is the first reasoning turn for the original problem below. "
        "Use the native plan_solution_steps tool now. Do not call a math tool, "
        "solve_local_goal, or submit an answer in this turn.\n\n"
        f"Original problem:\n{problem}\n\n"
        "The planning tool must receive the complete problem and may receive no "
        "solution. Its output is only a candidate sequence of unresolved steps."
    )


def _second_turn_prompt(problem: str, plan_result: dict[str, Any]) -> str:
    steps = plan_result.get("steps", [])
    current = steps[0] if isinstance(steps, list) and steps else {}
    return (
        "The planning tool has returned a candidate path. Continue solving from "
        "the returned plan. Use only the current first step and do not call the "
        "planning tool again in this turn. Choose one normal solving action.\n\n"
        f"Original problem:\n{problem}\n\n"
        f"Plan result:\n{json.dumps(plan_result, ensure_ascii=False)}\n\n"
        f"Current step:\n{json.dumps(current, ensure_ascii=False)}"
    )


def run_case(env: OpenAIMathEnvironment, case: dict[str, Any], events_path: Path) -> dict[str, Any]:
    problem = str(case.get("problem") or "")
    session_id = f"planner-tool-{case.get('source', '')}-{case.get('case', 0)}"
    dispatcher = env.tool_dispatcher
    record: dict[str, Any] = {
        "source": case.get("source", ""),
        "case": case.get("case", 0),
        "problem": problem,
        "rounds": [],
        "status": "failed",
    }
    first_prompt = _first_turn_prompt(problem)
    first_tools = dispatcher.openai_tools_for_names(["plan_solution_steps"])
    first_request = {
        "round": 1,
        "tool_names": [item["function"]["name"] for item in first_tools],
        "tool_choice": {"type": "function", "function": {"name": "plan_solution_steps"}},
    }
    _write_event(events_path, {"event": "main_request", "case": record["case"], "request": first_request})
    try:
        first_response = env.openai_reason_llm(
            first_prompt,
            conversation_messages=[],
            tools=first_tools,
            tool_choice=first_request["tool_choice"],
            temperature=0.0,
            max_tokens=4096,
        )
        first_response = normalize_model_response(first_response)
        record["rounds"].append({"request": first_request, "response": _json(first_response)})
        _write_event(events_path, {"event": "main_response", "case": record["case"], "response": _json(first_response)})
        if len(first_response.tool_calls) != 1 or first_response.tool_calls[0].name != "plan_solution_steps":
            record["error"] = "first_turn_did_not_call_plan_solution_steps"
            return record
        call = first_response.tool_calls[0]
        plan_exec = dispatcher.execute(
            {
                "request_id": call.call_id or "planner_1",
                "tool_name": call.name,
                "arguments": call.parsed_arguments,
            },
            active_tools=["plan_solution_steps"],
        ).to_dict()
        _write_event(events_path, {"event": "tool_result", "case": record["case"], "result": plan_exec})
        record["planner_result"] = plan_exec
        if not isinstance(plan_exec.get("result"), dict) or plan_exec["result"].get("status") != "success":
            record["error"] = "planner_tool_returned_failure"
            return record

        history = conversation.append_turn([], user_content=first_prompt, response=first_response, max_messages=6)
        history = conversation.append_tool_results(history, [plan_exec], max_messages=6)
        second_tools = dispatcher.openai_tools_for_names(
            ["compute_arithmetic", "combination_count", "determinant", "expectation_discrete", "solve_code_agent", "solve_local_goal"]
        )
        second_request = {
            "round": 2,
            "tool_names": [item["function"]["name"] for item in second_tools],
            "tool_choice": "required",
        }
        _write_event(events_path, {"event": "main_request", "case": record["case"], "request": second_request, "history": history})
        second_response = env.openai_reason_llm(
            _second_turn_prompt(problem, plan_exec["result"]),
            conversation_messages=history,
            tools=second_tools,
            tool_choice="required",
            temperature=0.0,
            max_tokens=4096,
        )
        second_response = normalize_model_response(second_response)
        record["rounds"].append({"request": second_request, "response": _json(second_response)})
        _write_event(events_path, {"event": "main_response", "case": record["case"], "response": _json(second_response)})
        record["status"] = "success"
        record["second_turn_action"] = [call.name for call in second_response.tool_calls]
        return record
    except Exception as exc:
        record["error"] = f"{type(exc).__name__}: {exc}"
        _write_event(events_path, {"event": "case_failed", "case": record["case"], "error": record["error"]})
        return record


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "planner_tool_experiment")
    parser.add_argument("--file", action="append", type=Path, dest="files")
    parser.add_argument("--max-per-source", type=int, default=1)
    args = parser.parse_args()
    paths = args.files or DEFAULT_FILES
    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    events_path = output_dir / "planner_tool.events.jsonl"
    results_path = output_dir / "planner_tool.json"
    if events_path.exists():
        events_path.unlink()
    client = InternChatClient(timeout=60.0, max_retries=0)
    env = OpenAIMathEnvironment(client, AgentConfig(reason_max_tokens=4096, planner_max_tokens=4096))
    results = []
    source_counts: dict[str, int] = {}
    for case in _load_cases(paths):
        source = str(case.get("source") or "")
        if args.max_per_source > 0 and source_counts.get(source, 0) >= args.max_per_source:
            continue
        source_counts[source] = source_counts.get(source, 0) + 1
        print(f"case={case.get('case')} source={case.get('source')}", flush=True)
        result = run_case(env, case, events_path)
        results.append(result)
        results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
        print(f"  status={result.get('status')} actions={result.get('second_turn_action', [])}", flush=True)
    return 0 if all(item.get("status") == "success" for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
