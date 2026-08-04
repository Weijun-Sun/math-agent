"""Trace each real API request while the production solver handles one item."""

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
from user_agent import AgentConfig, ReasoningAgent


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=ROOT / "data" / "card_averaging_problem.jsonl")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--max-rounds", type=int, default=15)
    parser.add_argument("--timeout", type=float, default=45.0)
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--max-model-request-failures", type=int, default=4)
    parser.add_argument("--reason-max-tokens", type=int, default=16000)
    parser.add_argument("--planner-max-tokens", type=int, default=4096)
    parser.add_argument("--disable-adversarial-verifier", action="store_true")
    parser.add_argument("--disable-verification-arbitrator", action="store_true")
    parser.add_argument("--disable-step-verifier", action="store_true")
    return parser.parse_args()


def append_event(path: Path, event: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
        stream.flush()


def response_summary(response: Any) -> dict[str, Any]:
    choice = response.choices[0]
    message = choice.message
    usage = getattr(response, "usage", None)
    return {
        "finish_reason": choice.finish_reason,
        "content": str(message.content or "")[:1200],
        "tool_calls": [call.function.name for call in (message.tool_calls or [])],
        "usage": usage.model_dump() if usage is not None else {},
    }


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    event_path = args.output_dir / "requests.events.jsonl"
    result_path = args.output_dir / "result.json"
    event_path.unlink(missing_ok=True)

    item = json.loads(args.input.read_text(encoding="utf-8").splitlines()[0])
    client = InternChatClient(timeout=args.timeout, max_retries=max(0, args.max_retries))
    original_chat = client.chat
    request_number = 0

    def traced_chat(messages: list[dict[str, Any]], **kwargs: Any):
        nonlocal request_number
        request_number += 1
        tools = kwargs.get("tools") or []
        tool_names = [
            str((tool.get("function") or {}).get("name") or "")
            for tool in tools
            if isinstance(tool, dict)
        ]
        append_event(
            event_path,
            {
                "event": "request_started",
                "request_number": request_number,
                "message_roles": [message.get("role") for message in messages],
                "tool_names": tool_names,
                "tool_choice": kwargs.get("tool_choice"),
                "max_tokens": kwargs.get("max_tokens"),
                "thinking_mode": kwargs.get("thinking_mode"),
            },
        )
        started = time.perf_counter()
        try:
            response = original_chat(messages, **kwargs)
        except Exception as exc:
            append_event(
                event_path,
                {
                    "event": "request_failed",
                    "request_number": request_number,
                    "elapsed_seconds": round(time.perf_counter() - started, 3),
                    "error_type": type(exc).__name__,
                    "message": str(exc),
                },
            )
            raise
        append_event(
            event_path,
            {
                "event": "request_finished",
                "request_number": request_number,
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "response": response_summary(response),
            },
        )
        return response

    client.chat = traced_chat
    agent = ReasoningAgent(
        client=client,
        config=AgentConfig(
            max_reasoning_rounds=max(1, args.max_rounds),
            reason_max_tokens=max(256, args.reason_max_tokens),
            planner_max_tokens=max(256, args.planner_max_tokens),
            max_model_request_failures=max(1, args.max_model_request_failures),
            enable_fallback_reason=False,
            enable_verifier=False,
            enable_recover=False,
            enable_step_verifier=not args.disable_step_verifier,
            enable_adversarial_verifier=not args.disable_adversarial_verifier,
            enable_verification_arbitrator=not args.disable_verification_arbitrator,
        ),
    )
    append_event(event_path, {"event": "solve_started", "idx": item.get("idx")})
    started = time.perf_counter()
    try:
        result = agent.solve(
            item["problem"],
            {"idx": item.get("idx"), "session_id": "card-solver-entry-diagnostic"},
        )
        result_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n",
            encoding="utf-8",
        )
        append_event(
            event_path,
            {
                "event": "solve_finished",
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "final_response": result.get("final_response"),
                "event_count": len(result.get("event_log", []) or []),
            },
        )
    except Exception as exc:
        append_event(
            event_path,
            {
                "event": "solve_failed",
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "error_type": type(exc).__name__,
                "message": str(exc),
            },
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
