"""Test main -> local helper -> code agent -> helper -> main round trips."""

from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.mathmcp.code_agent import CodeAgentLLM
from math_agent.mathmcp.helper_llm import LocalGoalLLM
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher
from math_agent.request_contract import build_chat_request


MAIN_PROMPT = r"""
You are the main controller for a local numeric-computation round trip.

You must not compute the problem yourself. Your only first action is to call
solve_local_goal exactly once. Convert the original question into one bounded,
self-contained local mathematical goal. Put every number, formula, range,
boundary condition, and definition needed for the local computation in
local_goal or context. expected_output must specify one exact numeric result.

The local helper has two internal tools. It must use solve_code_agent for all
numeric computation and then submit_local_result. Do not ask it to prove or
solve the complete problem. After the helper result is returned, call
submit_final_answer with the returned numeric conclusion. Do not recompute it.
""".strip()


SUBMIT_FINAL_ANSWER_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "submit_final_answer",
        "description": "Submit the numeric result returned by the local helper.",
        "parameters": {
            "type": "object",
            "properties": {
                "final_answer": {
                    "type": "string",
                    "description": "Copy the final local numeric result without recomputing it.",
                }
            },
            "required": ["final_answer"],
            "additionalProperties": False,
        },
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Test helper/code-agent native round trips")
    parser.add_argument(
        "--input",
        type=Path,
        default=ROOT / "data" / "helper_code_agent_roundtrip_eval.jsonl",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "outputs" / "helper_code_agent_roundtrip_eval",
    )
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument(
        "--indices",
        type=str,
        default="",
        help="Optional comma-separated item idx values to run before applying --limit.",
    )
    parser.add_argument("--main-max-tokens", type=int, default=2048)
    parser.add_argument("--helper-max-tokens", type=int, default=4096)
    parser.add_argument("--code-agent-max-tokens", type=int, default=16000)
    parser.add_argument("--main-timeout-seconds", type=float, default=120.0)
    parser.add_argument("--helper-timeout-seconds", type=float, default=120.0)
    parser.add_argument("--code-timeout-seconds", type=float, default=10.0)
    return parser.parse_args()


def load_items(path: Path) -> list[dict[str, Any]]:
    resolved = path if path.is_absolute() else ROOT / path
    return [
        json.loads(line)
        for line in resolved.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def response_record(response: Any) -> dict[str, Any]:
    choice = response.choices[0]
    message = choice.message
    usage = getattr(response, "usage", None)
    return {
        "id": str(getattr(response, "id", "") or ""),
        "model": str(getattr(response, "model", "") or ""),
        "finish_reason": str(choice.finish_reason or ""),
        "content": message.content,
        "tool_calls": [
            {
                "id": str(call.id or ""),
                "name": str(call.function.name or ""),
                "arguments": str(call.function.arguments or ""),
            }
            for call in (message.tool_calls or [])
        ],
        "usage": usage.model_dump() if usage is not None and hasattr(usage, "model_dump") else {},
    }


def native_assistant_message(raw: dict[str, Any]) -> dict[str, Any]:
    message: dict[str, Any] = {"role": "assistant", "content": str(raw.get("content") or "")}
    if raw.get("tool_calls"):
        message["tool_calls"] = [
            {
                "id": call["id"],
                "type": "function",
                "function": {"name": call["name"], "arguments": call["arguments"]},
            }
            for call in raw["tool_calls"]
        ]
    return message


def tool_message(call_id: str, name: str, result: Any) -> dict[str, Any]:
    return {
        "role": "tool",
        "tool_call_id": call_id,
        "name": name,
        "content": json.dumps(result, ensure_ascii=False, default=str),
    }


def parse_single_tool(raw: dict[str, Any]) -> tuple[str, str, dict[str, Any]]:
    calls = list(raw.get("tool_calls") or [])
    if len(calls) != 1:
        raise RuntimeError("expected exactly one native tool call")
    call = calls[0]
    try:
        arguments = json.loads(str(call.get("arguments") or "{}"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"invalid tool arguments: {exc}") from exc
    if not isinstance(arguments, dict):
        raise RuntimeError("tool arguments must be an object")
    return str(call.get("id") or ""), str(call.get("name") or ""), arguments


def answer_matches(answer: str, expected: str) -> bool:
    compact_answer = re.sub(r"\s+", "", str(answer or ""))
    compact_expected = re.sub(r"\s+", "", str(expected or ""))
    return bool(compact_expected and compact_expected in compact_answer)


class RecordingClient:
    """Record exact request fields and normalized native responses for one channel."""

    def __init__(self, client: InternChatClient, channel: str, emit: Any) -> None:
        self.client = client
        self.channel = channel
        self.emit = emit
        self.records: list[dict[str, Any]] = []

    def chat(self, **kwargs: Any) -> Any:
        request = deepcopy(kwargs)
        started = time.perf_counter()
        try:
            response = self.client.chat(**kwargs)
        except Exception as exc:
            record = {
                "channel": self.channel,
                "request": request,
                "error": f"{type(exc).__name__}: {exc}",
                "elapsed_seconds": round(time.perf_counter() - started, 3),
            }
            self.records.append(record)
            self.emit("api_error", **record)
            raise
        raw = response_record(response)
        record = {
            "channel": self.channel,
            "request": request,
            "response": raw,
            "elapsed_seconds": round(time.perf_counter() - started, 3),
        }
        self.records.append(record)
        self.emit("api_roundtrip", **record)
        return response


def run_one(item: dict[str, Any], args: argparse.Namespace, output_dir: Path) -> dict[str, Any]:
    stem = f"item_{item.get('idx', 0)}"
    output_path = output_dir / f"{stem}.json"
    events_path = output_dir / f"{stem}.events.jsonl"
    events_path.write_text("", encoding="utf-8")
    events: list[dict[str, Any]] = []

    def emit(event_type: str, **payload: Any) -> None:
        event = {
            "event_id": len(events) + 1,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "type": event_type,
            **payload,
        }
        events.append(event)
        with events_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
        try:
            print(f"[{stem} event {event['event_id']:03d}] {event_type}", flush=True)
        except OSError:
            # Event JSONL is authoritative; a closed console pipe must not
            # abort an in-flight API experiment.
            pass

    main_client = RecordingClient(
        InternChatClient(timeout=args.main_timeout_seconds, max_retries=0), "main", emit
    )
    helper_client = RecordingClient(
        InternChatClient(timeout=args.helper_timeout_seconds, max_retries=0), "helper", emit
    )
    code_client = RecordingClient(
        InternChatClient(timeout=min(60.0, args.code_timeout_seconds * 6), max_retries=0),
        "code_agent",
        emit,
    )
    code_agent = CodeAgentLLM(
        code_client,
        max_tokens=args.code_agent_max_tokens,
        temperature=0.0,
        code_timeout=args.code_timeout_seconds,
        max_iterations=3,
    )
    helper = LocalGoalLLM(
        helper_client,
        max_tokens=args.helper_max_tokens,
        temperature=0.0,
        code_agent_llm=code_agent,
        max_iterations=4,
    )
    dispatcher = MathToolDispatcher(helper_llm=helper, timeout=args.helper_timeout_seconds)
    solve_local_tool = dispatcher.openai_tools_for_names(["solve_local_goal"])[0]
    item_record: dict[str, Any] = {
        "idx": item.get("idx"),
        "problem": item.get("problem", ""),
        "expected_answer": item.get("expected_answer", ""),
        "configuration": {
            "main_max_tokens": args.main_max_tokens,
            "helper_max_tokens": args.helper_max_tokens,
            "code_agent_max_tokens": args.code_agent_max_tokens,
        },
        "event_stream": str(events_path),
        "main_request": None,
        "main_retry_requests": [],
        "main_response": None,
        "helper_request_arguments": None,
        "helper_tool_result": None,
        "final_answer": "",
        "status": "",
    }
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": MAIN_PROMPT},
        {"role": "user", "content": f"Original numeric problem:\n{item.get('problem', '')}"},
    ]

    try:
        first_request = build_chat_request(
            deepcopy(messages),
            model=main_client.client.model,
            tools=[solve_local_tool],
            tool_choice={"type": "function", "function": {"name": "solve_local_goal"}},
            temperature=0.0,
            max_tokens=args.main_max_tokens,
            stream=False,
            thinking_mode=False,
        )
        item_record["main_request"] = first_request
        current_request = first_request
        first_raw: dict[str, Any] | None = None
        call_id = tool_name = ""
        arguments: dict[str, Any] = {}
        for attempt in range(2):
            emit("main_request" if attempt == 0 else "main_retry_request", request=current_request)
            first_response = main_client.chat(**current_request)
            candidate_raw = response_record(first_response)
            try:
                candidate_call_id, candidate_tool_name, candidate_arguments = parse_single_tool(
                    candidate_raw
                )
            except RuntimeError as exc:
                emit("main_tool_parse_error", attempt=attempt + 1, error=str(exc))
                if attempt == 1:
                    raise
                messages.extend(
                    [
                        {
                            "role": "user",
                            "content": (
                                "The previous native tool arguments were invalid. "
                                "Call solve_local_goal again with one valid JSON object. "
                                "Use exactly the required string fields local_goal, context, "
                                "and expected_output. Escape all control characters."
                            ),
                        },
                    ]
                )
                current_request = build_chat_request(
                    deepcopy(messages),
                    model=main_client.client.model,
                    tools=[solve_local_tool],
                    tool_choice={"type": "function", "function": {"name": "solve_local_goal"}},
                    temperature=0.0,
                    max_tokens=args.main_max_tokens,
                    stream=False,
                    thinking_mode=False,
                )
                item_record["main_retry_requests"].append(current_request)
                continue
            first_raw = candidate_raw
            call_id, tool_name, arguments = (
                candidate_call_id,
                candidate_tool_name,
                candidate_arguments,
            )
            break
        if first_raw is None:
            raise RuntimeError("main did not return a valid tool call")
        item_record["main_response"] = first_raw
        if tool_name != "solve_local_goal":
            raise RuntimeError(f"main returned unexpected tool: {tool_name}")
        item_record["helper_request_arguments"] = arguments
        emit("helper_request", call_id=call_id, arguments=arguments)
        helper_execution = dispatcher.execute(
            {"id": call_id, "tool_name": tool_name, "arguments": arguments},
            active_tools=["solve_local_goal"],
        ).to_dict()
        item_record["helper_tool_result"] = helper_execution
        emit("helper_result_to_main", result=helper_execution)
        messages.extend([native_assistant_message(first_raw), tool_message(call_id, tool_name, helper_execution)])

        final_request = build_chat_request(
            deepcopy(messages),
            model=main_client.client.model,
            tools=[SUBMIT_FINAL_ANSWER_TOOL],
            tool_choice={"type": "function", "function": {"name": "submit_final_answer"}},
            temperature=0.0,
            max_tokens=args.main_max_tokens,
            stream=False,
            thinking_mode=False,
        )
        emit("main_final_request", request=final_request)
        final_response = main_client.chat(**final_request)
        final_raw = response_record(final_response)
        item_record["main_final_response"] = final_raw
        _, final_tool, final_args = parse_single_tool(final_raw)
        if final_tool != "submit_final_answer":
            raise RuntimeError(f"main returned unexpected final tool: {final_tool}")
        final_answer = str(final_args.get("final_answer") or "").strip()
        item_record["final_answer"] = final_answer
        item_record["status"] = "pass" if answer_matches(final_answer, str(item.get("expected_answer") or "")) else "wrong_answer"
        emit("final_answer", answer=final_answer, status=item_record["status"])
    except Exception as exc:
        item_record["status"] = "error"
        item_record["error"] = f"{type(exc).__name__}: {exc}"
        emit("item_error", error=item_record["error"])

    item_record["transport"] = {
        "main": main_client.records,
        "helper": helper_client.records,
        "code_agent": code_client.records,
    }
    item_record["code_agent_private_context"] = code_agent.context_snapshot()
    output_path.write_text(json.dumps(item_record, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    emit("saved", path=str(output_path), status=item_record["status"])
    return item_record


def main() -> int:
    args = parse_args()
    input_path = args.input if args.input.is_absolute() else ROOT / args.input
    output_dir = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    items = load_items(input_path)
    selected_indices = {
        int(value.strip())
        for value in str(args.indices or "").split(",")
        if value.strip()
    }
    if selected_indices:
        items = [item for item in items if int(item.get("idx", -1)) in selected_indices]
    items = items[: max(0, args.limit)]
    results = [run_one(item, args, output_dir) for item in items]
    summary = {
        "input": str(input_path),
        "output_dir": str(output_dir),
        "total": len(results),
        "pass": sum(item.get("status") == "pass" for item in results),
        "wrong_answer": sum(item.get("status") == "wrong_answer" for item in results),
        "error": sum(item.get("status") == "error" for item in results),
        "items": [
            {
                "idx": item.get("idx"),
                "status": item.get("status"),
                "expected_answer": item.get("expected_answer"),
                "final_answer": item.get("final_answer"),
                "helper_status": (item.get("helper_tool_result") or {}).get("status"),
                "code_api_calls": len((item.get("transport") or {}).get("code_agent", [])),
            }
            for item in results
        ],
    }
    (output_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["error"] == 0 and summary["wrong_answer"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
