"""Real API experiment for solve_code_agent-only mathematical solving."""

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
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")


MAIN_CODE_ONLY_PROMPT = r"""
You are the main mathematical controller for a code-agent-only experiment.

The only computational tool available is solve_code_agent. Use it whenever a
numeric computation, exact count, finite enumeration, graph count, recurrence
value, rational expectation, determinant, or other low-level numeric result is
needed.

Do not do long manual computation in response.content. If the problem needs a
number and no specialized math tool is available, call solve_code_agent with a
self-contained local numeric computation.

After the code-agent result is sufficient, call submit_final_answer. Do not use
solve_code_agent for proofs or broad non-numeric reasoning.
""".strip()


SUBMIT_FINAL_ANSWER_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "submit_final_answer",
        "description": "Submit the complete final answer for the original problem.",
        "parameters": {
            "type": "object",
            "properties": {
                "final_answer": {
                    "type": "string",
                    "description": "The final answer requested by the problem, with minimal necessary explanation.",
                }
            },
            "required": ["final_answer"],
            "additionalProperties": False,
        },
    },
}


REFERENCE_ANSWERS = {
    "complete_graph_k6_spanning_tree_test.jsonl": ["75"],
    "conditional_random_walk_test.jsonl": ["7507/595"],
    "dodecagon_three_color_orbits_test.jsonl": ["41"],
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Test solve_code_agent with real Intern API")
    parser.add_argument(
        "--inputs",
        nargs="+",
        type=Path,
        default=[
            ROOT / "data" / "complete_graph_k6_spanning_tree_test.jsonl",
            ROOT / "data" / "conditional_random_walk_test.jsonl",
            ROOT / "data" / "dodecagon_three_color_orbits_test.jsonl",
        ],
    )
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "code_test")
    parser.add_argument("--reason-max-tokens", type=int, default=4096)
    parser.add_argument("--code-agent-max-tokens", type=int, default=16000)
    parser.add_argument("--max-main-turns", type=int, default=8)
    parser.add_argument("--code-timeout-seconds", type=float, default=10.0)
    parser.add_argument("--transport-timeout-seconds", type=float, default=180.0)
    return parser.parse_args()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    resolved = path if path.is_absolute() else ROOT / path
    items: list[dict[str, Any]] = []
    for line in resolved.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        items.append(
            {
                "source": str(resolved),
                "source_name": resolved.name,
                "idx": item.get("idx", len(items)),
                "difficulty": str(item.get("difficulty") or "").strip(),
                "problem": str(item.get("problem") or item.get("question") or "").strip(),
                "expected_answer": str(item.get("expected_answer") or "").strip(),
            }
        )
    return items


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
    calls = list(raw.get("tool_calls") or [])
    if calls:
        message["tool_calls"] = [
            {
                "id": str(call.get("id") or ""),
                "type": "function",
                "function": {
                    "name": str(call.get("name") or ""),
                    "arguments": str(call.get("arguments") or "{}"),
                },
            }
            for call in calls
        ]
    return message


def tool_message(call_id: str, name: str, result: dict[str, Any]) -> dict[str, Any]:
    return {
        "role": "tool",
        "tool_call_id": call_id,
        "name": name,
        "content": json.dumps(result, ensure_ascii=False, default=str),
    }


def parse_single_tool(raw: dict[str, Any]) -> tuple[str, str, dict[str, Any]] | None:
    calls = list(raw.get("tool_calls") or [])
    if len(calls) != 1:
        return None
    call = calls[0]
    try:
        arguments = json.loads(str(call.get("arguments") or "{}"))
    except json.JSONDecodeError:
        return None
    if not isinstance(arguments, dict):
        return None
    return str(call.get("id") or ""), str(call.get("name") or ""), arguments


def answer_contains_reference(answer: str, expected: list[str]) -> bool:
    if not expected:
        return False
    text = str(answer or "").replace(" ", "")
    numbers = {int(value) for value in re.findall(r"(?<!\d)\d+(?!\d)", text)}
    for value in expected:
        expected_text = str(value).replace(" ", "")
        if "/" in expected_text and expected_text in text:
            return True
        if expected_text.isdigit() and int(expected_text) in numbers:
            return True
        if expected_text and expected_text in text:
            return True
    return False


def run_one(
    *,
    item: dict[str, Any],
    client: InternChatClient,
    model: str,
    output_dir: Path,
    reason_max_tokens: int,
    code_agent_max_tokens: int,
    max_main_turns: int,
    code_timeout_seconds: float,
) -> dict[str, Any]:
    stem = f"{Path(item['source']).stem}_{item['idx']}"
    output_path = output_dir / f"{stem}.json"
    events_path = output_dir / f"{stem}.events.jsonl"
    events_path.write_text("", encoding="utf-8")
    # Keep the code agent's private API channel independent from the main
    # controller channel so a slow code-generation request cannot consume the
    # main controller's transport budget.
    code_client = InternChatClient(
        timeout=min(60.0, max(10.0, code_timeout_seconds * 6.0)),
        max_retries=0,
    )
    code_agent = CodeAgentLLM(
        code_client,
        max_tokens=code_agent_max_tokens,
        temperature=0.0,
        code_timeout=code_timeout_seconds,
        max_iterations=3,
    )
    dispatcher = MathToolDispatcher(
        timeout=120.0,
        code_agent_llm=code_agent,
        code_agent_timeout=120.0,
    )
    solve_code_tool = dispatcher.openai_tools_for_names(["solve_code_agent"])[0]
    events: list[dict[str, Any]] = []
    usage: list[dict[str, Any]] = []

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
        print(f"[{stem} event {event['event_id']:03d}] {event_type}", flush=True)

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": MAIN_CODE_ONLY_PROMPT},
        {
            "role": "user",
            "content": (
                f"Problem idx: {item['idx']}\n\n"
                f"Original problem:\n{item['problem']}\n\n"
                "Use solve_code_agent for numeric computations when needed. "
                "Submit the final answer when ready."
            ),
        },
    ]
    diagnostics: dict[str, Any] = {
        **item,
        "model": model,
        "configuration": {
            "reason_max_tokens": reason_max_tokens,
            "code_agent_max_tokens": code_agent_max_tokens,
            "max_main_turns": max_main_turns,
            "code_timeout_seconds": code_timeout_seconds,
        },
        "events": events,
        "event_stream": str(events_path),
        "main_turns": [],
        "final_answer": "",
        "stopped_reason": "",
        "code_tool_timings": [],
    }

    for turn in range(1, max(1, max_main_turns) + 1):
        has_code_result = any(
            turn.get("parsed_tool", {}).get("name") == "solve_code_agent"
            and turn.get("tool_result", {}).get("status") == "llm_returned"
            for turn in diagnostics["main_turns"]
        )
        tools = [SUBMIT_FINAL_ANSWER_TOOL] if has_code_result else [solve_code_tool]
        forced_tool = "submit_final_answer" if has_code_result else "solve_code_agent"
        request = {
            "model": model,
            "messages": deepcopy(messages),
            "tools": tools,
            "tool_choice": {"type": "function", "function": {"name": forced_tool}},
            "temperature": 0,
            "max_tokens": reason_max_tokens,
            "stream": False,
            "thinking_mode": False,
        }
        emit("main_llm_request", turn=turn, request=deepcopy(request))
        started = time.perf_counter()
        response = client.chat(**request)
        raw = response_record(response)
        elapsed = round(time.perf_counter() - started, 3)
        usage.append(raw.get("usage") or {})
        turn_record = {"turn": turn, "request": request, "response": raw, "elapsed_seconds": elapsed}
        diagnostics["main_turns"].append(turn_record)
        emit("main_llm_response", turn=turn, response=raw, elapsed_seconds=elapsed)

        parsed = parse_single_tool(raw)
        if parsed is None:
            messages.append({"role": "assistant", "content": str(raw.get("content") or "")})
            messages.append(
                {
                    "role": "user",
                    "content": "Return exactly one native tool call: solve_code_agent or submit_final_answer.",
                }
            )
            emit("protocol_recovery", turn=turn, content=raw.get("content"))
            continue
        call_id, tool_name, arguments = parsed
        turn_record["parsed_tool"] = {"name": tool_name, "arguments": arguments}
        if tool_name == "solve_code_agent":
            emit("solve_code_agent_request", turn=turn, arguments=arguments)
            code_started = time.perf_counter()
            result = dispatcher.execute(
                {"id": call_id, "tool_name": tool_name, "arguments": arguments},
                active_tools=["solve_code_agent"],
            ).to_dict()
            code_elapsed = round(time.perf_counter() - code_started, 3)
            timing = {
                "turn": turn,
                "elapsed_seconds": code_elapsed,
                "status": result.get("status", ""),
                "result_status": (result.get("result") or {}).get("status", "")
                if isinstance(result.get("result"), dict)
                else "",
                "code_agent_call_count": code_agent.context_snapshot().get("call_count", 0),
                "code_agent_iterations": len(
                    code_agent.context_snapshot().get("calls", [])[-1].get("turns", [])
                ) if code_agent.context_snapshot().get("calls") else 0,
            }
            diagnostics["code_tool_timings"].append(timing)
            turn_record["tool_result"] = result
            emit("solve_code_agent_result", turn=turn, result=result, timing=timing)
            messages.extend([native_assistant_message(raw), tool_message(call_id, tool_name, result)])
            continue
        if tool_name == "submit_final_answer":
            final_answer = str(arguments.get("final_answer") or "").strip()
            diagnostics["final_answer"] = final_answer
            diagnostics["stopped_reason"] = "answer_submitted" if final_answer else "empty_final_answer"
            emit("answer_submitted", turn=turn, final_answer=final_answer)
            break
        messages.append(native_assistant_message(raw))
        messages.append(
            {
                "role": "user",
                "content": "Unexpected tool. Use solve_code_agent or submit_final_answer.",
            }
        )
        emit("unexpected_tool", turn=turn, tool_name=tool_name)

    if not diagnostics["stopped_reason"]:
        diagnostics["stopped_reason"] = "max_main_turns"
    expected = [str(item["expected_answer"])] if str(item.get("expected_answer") or "").strip() else REFERENCE_ANSWERS.get(str(item.get("source_name") or ""), [])
    diagnostics["code_agent_private_context"] = code_agent.context_snapshot()
    diagnostics["summary"] = {
        "final_answer": diagnostics["final_answer"],
        "stopped_reason": diagnostics["stopped_reason"],
        "main_turn_count": len(diagnostics["main_turns"]),
        "code_agent_call_count": code_agent.context_snapshot()["call_count"],
        "main_prompt_tokens": sum(int(row.get("prompt_tokens", 0) or 0) for row in usage),
        "main_completion_tokens": sum(int(row.get("completion_tokens", 0) or 0) for row in usage),
                "expected_reference_answers": expected,
        "reference_match": answer_contains_reference(diagnostics["final_answer"], expected),
        "code_tool_timings": diagnostics["code_tool_timings"],
    }
    output_path.write_text(json.dumps(diagnostics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    emit("diagnostics_saved", path=str(output_path), summary=diagnostics["summary"])
    return diagnostics


def main() -> int:
    args = parse_args()
    output_dir = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    client = InternChatClient(timeout=args.transport_timeout_seconds, max_retries=1)
    model = os.environ.get("INTERN_MODEL") or os.environ.get("INTERN_OPENAI_MODEL") or client.model
    all_items: list[dict[str, Any]] = []
    for path in args.inputs:
        all_items.extend(load_jsonl(path))
    results = [
        run_one(
            item=item,
            client=client,
            model=model,
            output_dir=output_dir,
            reason_max_tokens=args.reason_max_tokens,
            code_agent_max_tokens=args.code_agent_max_tokens,
            max_main_turns=args.max_main_turns,
            code_timeout_seconds=args.code_timeout_seconds,
        )
        for item in all_items
    ]
    timing_rows = [
        {
            "idx": item.get("idx"),
            "difficulty": item.get("difficulty", ""),
            "reference_match": bool(item.get("summary", {}).get("reference_match", False)),
            "main_turns": item.get("summary", {}).get("main_turn_count", 0),
            "code_agent_calls": item.get("summary", {}).get("code_agent_call_count", 0),
            "code_tool_elapsed_seconds": round(
                sum(
                    float(timing.get("elapsed_seconds", 0) or 0)
                    for timing in item.get("code_tool_timings", [])
                    if isinstance(timing, dict)
                ),
                3,
            ),
            "code_tool_timings": item.get("code_tool_timings", []),
        }
        for item in results
    ]
    total_code_seconds = sum(row["code_tool_elapsed_seconds"] for row in timing_rows)
    summary = {
        "count": len(results),
        "submitted": sum(1 for item in results if item.get("stopped_reason") == "answer_submitted"),
        "reference_matches": sum(1 for item in results if item.get("summary", {}).get("reference_match")),
        "total_code_tool_elapsed_seconds": round(total_code_seconds, 3),
        "average_code_tool_elapsed_seconds": round(total_code_seconds / len(timing_rows), 3) if timing_rows else 0.0,
        "timing_rows": timing_rows,
        "outputs": [
            {
                "source": item.get("source"),
                "idx": item.get("idx"),
                "final_answer": item.get("final_answer"),
                "stopped_reason": item.get("stopped_reason"),
                "reference_match": item.get("summary", {}).get("reference_match"),
            }
            for item in results
        ],
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["submitted"] == summary["count"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
