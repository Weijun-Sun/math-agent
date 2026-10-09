"""Replay saved Reasoner requests without executing any other graph node."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient, _sdk_chat_request  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import (  # noqa: E402
    COMPUTE_AGENT_TOOL,
)
from math_agent.agent_algorithms.generation_guard import inspect_generation  # noqa: E402

ROLE_BOUNDARY = (
    "You are the mathematical Reasoner, not CodeAgent. Do not write Python code "
    "in your response or narrate that you will write or run code. If computation "
    "is needed, send a self-contained computational task to compute_agent using "
    "a native tool call; CodeAgent writes and runs the code. Otherwise continue "
    "mathematical reasoning or finish with <answer>...</answer>. A statement "
    "about calling a tool or writing code is not a tool call."
)
PROMISE_LINE = re.compile(
    r"(?im)^\s*(?:Let me (?:call (?:the tool|it)|write (?:the code|it)|run this)"
    r"|I(?:'ll| will) write (?:the code|it)|OK I(?:'ll| will) write it now for real)"
    r"[.!]?\s*$"
)


def save(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def fingerprint() -> dict[str, str]:
    paths = [ROOT / "main.py", ROOT / "llm_client.py"]
    paths.extend(sorted((ROOT / "math_agent").rglob("*.py")))
    return {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in paths
    }


def build_request(case: str, round_number: int, variant: str) -> dict:
    source = ROOT / "output" / "10.8-V2"
    result = json.loads((source / f"{case}.json").read_text(encoding="utf-8"))
    events = [
        json.loads(line)
        for line in (source / f"{case}.events.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    historical = next(
        event["content"] for event in events
        if event["event_type"] == "request_started"
        and event["content"].get("request_label") == f"reasoner_round_{round_number}"
    )
    messages = copy.deepcopy(result["reasoning_messages"][:historical["message_count"]])
    if sum(len(str(message.get("content") or "")) for message in messages) != historical["message_chars"]:
        raise ValueError("Saved conversation does not match historical request length")
    request = {
        "model": historical["model"],
        "messages": messages,
        "temperature": historical["temperature"],
        "max_tokens": historical["max_tokens"],
        "thinking_mode": historical["thinking_mode"],
        "state": copy.deepcopy(historical["state"]),
        "tools": [copy.deepcopy(COMPUTE_AGENT_TOOL)],
        "tool_choice": "auto",
    }
    if variant == "new_user_turn":
        messages.append({"role": "user", "content": "\u7ee7\u7eed\u6c42\u89e3\u3002"})
    elif variant == "role_boundary":
        messages[0]["content"] += "\n\n" + ROLE_BOUNDARY
    elif variant == "remove_promises":
        cleaned = []
        for message in messages:
            if message["role"] == "assistant":
                message["content"] = PROMISE_LINE.sub("", message["content"]).strip()
                if not message["content"] and not message.get("tool_calls"):
                    continue
            cleaned.append(message)
        request["messages"] = cleaned
    elif variant == "empty_state":
        request["state"] = {}
    elif variant != "baseline":
        raise ValueError(variant)
    return request


def collect_stream(client: InternChatClient, request: dict, folder: Path) -> dict:
    started = time.monotonic()
    first_delta = None
    first_tool_delta = None
    content = []
    reasoning = []
    calls = {}
    finish = None
    usage = None
    heartbeat = started
    sdk_request = _sdk_chat_request(request)
    sdk_request.update(stream=True, stream_options={"include_usage": True})
    with (folder / "chunks.jsonl").open("w", encoding="utf-8") as record:
        with client.client.chat.completions.create(**sdk_request) as stream:
            for chunk in stream:
                elapsed = round(time.monotonic() - started, 3)
                record.write(json.dumps({"elapsed_seconds": elapsed, "chunk": chunk.model_dump(exclude_none=True)}, ensure_ascii=False) + "\n")
                record.flush()
                if chunk.usage:
                    usage = chunk.usage.model_dump()
                for choice in chunk.choices:
                    delta = choice.delta
                    visible = str(delta.content or "")
                    reason = str(getattr(delta, "reasoning_content", None) or "")
                    if visible or reason or delta.tool_calls:
                        if first_delta is None:
                            first_delta = elapsed
                    content.append(visible)
                    reasoning.append(reason)
                    for call in delta.tool_calls or []:
                        if first_tool_delta is None:
                            first_tool_delta = elapsed
                        current = calls.setdefault(call.index, {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                        if call.id:
                            current["id"] = call.id
                        if call.function:
                            current["function"]["name"] += call.function.name or ""
                            current["function"]["arguments"] += call.function.arguments or ""
                    if choice.finish_reason:
                        finish = choice.finish_reason
                if time.monotonic() - heartbeat >= 20:
                    print(json.dumps({"progress_seconds": elapsed, "visible_chars": sum(map(len, content)), "tool_calls": len(calls)}, ensure_ascii=False), flush=True)
                    heartbeat = time.monotonic()
    return {
        "content": "".join(content), "reasoning_content": "".join(reasoning),
        "tool_calls": list(calls.values()), "finish_reason": finish, "usage": usage,
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "first_delta_seconds": first_delta, "first_tool_delta_seconds": first_tool_delta,
    }


def collect_nonstream(client: InternChatClient, request: dict) -> dict:
    started = time.monotonic()
    raw = client.client.chat.completions.create(**_sdk_chat_request(request))
    choice = raw.choices[0]
    return {
        "content": choice.message.content or "",
        "reasoning_content": getattr(choice.message, "reasoning_content", None) or "",
        "tool_calls": [call.model_dump() for call in choice.message.tool_calls or []],
        "finish_reason": choice.finish_reason,
        "usage": raw.usage.model_dump() if raw.usage else None,
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }


def summarize(response: dict) -> dict:
    text = response["reasoning_content"] + response["content"]
    report = inspect_generation(text, finish_reason=response["finish_reason"])
    legal_calls = []
    for call in response["tool_calls"]:
        try:
            fields = json.loads(call["function"]["arguments"])
            legal_calls.append(call["function"]["name"] == "compute_agent" and all(
                isinstance(fields.get(name), str) and fields[name].strip()
                for name in ("problem", "task", "output_spec", "constraints")
            ))
        except (ValueError, TypeError, AttributeError):
            legal_calls.append(False)
    return {
        "finish_reason": response["finish_reason"],
        "elapsed_seconds": response["elapsed_seconds"],
        "first_delta_seconds": response.get("first_delta_seconds"),
        "first_tool_delta_seconds": response.get("first_tool_delta_seconds"),
        "visible_chars": len(response["content"]), "reasoning_chars": len(response["reasoning_content"]),
        "observed_text_chars": len(text),
        "native_tool_calls": len(response["tool_calls"]),
        "nonempty_field_calls": sum(legal_calls),
        "inline_python": bool(re.search(r"```(?:python)?\s*\n|<python_code>|\bdef\s+\w+\(", text)),
        "write_code_promises": len(re.findall(r"\b(?:let me|I(?:'ll| will))\s+(?:write|code|call|run)\b", text, re.I)),
        "answer_tag": bool(re.search(r"<answer>.+?</answer>", text, re.S)),
        "generation_degenerated": report["generation_degenerated"],
        "repeat_count": report["repeat_count"],
        "clean_prefix_chars": report["clean_prefix_chars"],
        "usage": response["usage"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--variants", nargs="+", default=["baseline", "new_user_turn", "role_boundary", "remove_promises", "empty_state"])
    parser.add_argument("--cases", nargs="+", default=["AIME2025-I-10", "AIME2025-I-11"])
    parser.add_argument("--round", type=int)
    parser.add_argument("--mode", choices=["stream", "nonstream"], default="stream")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--summarize-only", action="store_true")
    args = parser.parse_args()
    output = ROOT / "output" / "reasoner_loop_diagnosis_20261008"
    output.mkdir(exist_ok=True)
    if args.summarize_only:
        rows = []
        for folder in sorted(output.iterdir()):
            if not folder.is_dir() or not (folder / "response.json").exists():
                continue
            previous = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
            response = json.loads((folder / "response.json").read_text(encoding="utf-8"))
            identity = {key: previous[key] for key in ("case", "round", "variant", "mode", "trial")}
            row = {**identity, **summarize(response)}
            save(folder / "summary.json", row)
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
        save(output / "results.json", rows)
        return
    before = fingerprint()
    config = load_agent_config()
    client = None if args.dry_run else InternChatClient(timeout=config.intern_timeout_seconds, max_retries=0)
    summaries = []
    try:
        for case in args.cases:
            round_number = args.round or (5 if case.endswith("10") else 4)
            for variant in args.variants:
                for trial in range(1, args.repeat + 1):
                    label = f"{case}_r{round_number}_{variant}_{args.mode}_{trial}"
                    folder = output / label
                    if (folder / "summary.json").exists() and not args.dry_run:
                        print(json.dumps({"skip_existing": label}), flush=True)
                        continue
                    request = build_request(case, round_number, variant)
                    if args.dry_run:
                        print(json.dumps({"case": label, "message_count": len(request["messages"]), "last_role": request["messages"][-1]["role"], "max_tokens": request["max_tokens"], "thinking_mode": request["thinking_mode"], "tool_choice": request["tool_choice"]}), flush=True)
                        continue
                    folder.mkdir(exist_ok=True)
                    save(folder / "request.json", request)
                    print(json.dumps({"started": label}), flush=True)
                    try:
                        response = collect_stream(client, request, folder) if args.mode == "stream" else collect_nonstream(client, request)
                        save(folder / "response.json", response)
                        summary = {"case": case, "round": round_number, "variant": variant, "mode": args.mode, "trial": trial, **summarize(response)}
                    except Exception as exc:
                        summary = {"case": case, "round": round_number, "variant": variant, "mode": args.mode, "trial": trial, "error_type": type(exc).__name__}
                    save(folder / "summary.json", summary)
                    summaries.append(summary)
                    print(json.dumps(summary, ensure_ascii=False), flush=True)
    finally:
        after = fingerprint()
        save(output / "frozen_components_check.json", {"unchanged": before == after, "changed_files": [name for name in before if before[name] != after.get(name)], "before": before, "after": after})
        if summaries:
            stamp = time.strftime("%Y%m%d_%H%M%S")
            save(output / f"batch_{stamp}.json", summaries)


if __name__ == "__main__":
    main()
