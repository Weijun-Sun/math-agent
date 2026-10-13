"""Measure two-turn problem understanding without changing the solver."""

from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
from pathlib import Path
import statistics
import sys
import threading
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiment.initial_understanding_first_turn_eval import load_cases, value
from llm_client import InternChatClient, configure_request_controller
from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (
    INITIAL_REASONING_FOLLOWUP,
    INITIAL_REASONING_SYSTEM_PROMPT,
    INITIAL_REASONING_USER_INSTRUCTION,
    build_initial_reasoning_messages,
)
from math_agent.agent_algorithms.config import load_agent_config

FOLLOWUP = INITIAL_REASONING_FOLLOWUP
TRUNCATED = {"length", "token_limit"}


def run_item(client: Any, item: dict[str, Any], temperature: float,
             first_tokens: int, second_tokens: int, request_timeout: float) -> dict[str, Any]:
    started = time.monotonic()
    messages = build_initial_reasoning_messages(str(item["problem"]))
    row: dict[str, Any] = {
        "idx": str(item["idx"]), "problem": str(item["problem"]),
        "rounds": [], "error": "", "error_stage": None,
    }
    for stage, tokens in ((1, first_tokens), (2, second_tokens)):
        round_started = time.monotonic()
        try:
            with client.request_scope(
                deadline=round_started + request_timeout,
                timeout_seconds=request_timeout,
            ):
                raw = client.chat(
                    messages=messages, temperature=temperature,
                    max_tokens=tokens, thinking_mode=True,
                    request_label=f"understanding_two_turn_{row['idx']}_r{stage}",
                )
            choices = list(value(raw, "choices", []) or [])
            if not choices:
                raise ValueError("Response contains no choices")
            choice = choices[0]
            message = value(choice, "message", {})
            usage = value(raw, "usage", {})
            content = str(value(message, "content", "") or "")
            reasoning = str(value(message, "reasoning_content", "") or "")
            row["rounds"].append({
                "stage": stage, "max_tokens": tokens,
                "finish_reason": str(value(choice, "finish_reason", "") or ""),
                "content": content, "reasoning_content": reasoning,
                "elapsed_seconds": round(time.monotonic() - round_started, 3),
                "prompt_tokens": int(value(usage, "prompt_tokens", 0) or 0),
                "completion_tokens": int(value(usage, "completion_tokens", 0) or 0),
                "total_tokens": int(value(usage, "total_tokens", 0) or 0),
            })
            if stage == 1:
                # Match CodeAgent: keep the first reply and append a new user turn.
                messages.append({
                    "role": "assistant",
                    "content": "\n".join(part for part in (reasoning, content) if part),
                })
                messages.append({"role": "user", "content": FOLLOWUP})
        except Exception as exc:
            row["error"] = f"{type(exc).__name__}: {exc}"
            row["error_stage"] = stage
            break
    row["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return row


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    first = [row["rounds"][0] for row in rows if row["rounds"]]
    second = [row["rounds"][1] for row in rows if len(row["rounds"]) == 2]
    truncated_ids = [row["idx"] for row in rows if len(row["rounds"]) == 2
                     and row["rounds"][1]["finish_reason"] in TRUNCATED]
    total = len(rows)
    return {
        "completed_cases": total,
        "first_finish_reasons": dict(Counter(r["finish_reason"] for r in first)),
        "first_truncated": sum(r["finish_reason"] in TRUNCATED for r in first),
        "first_truncated_rate_returned_responses": round(
            sum(r["finish_reason"] in TRUNCATED for r in first) / max(1, len(first)), 4),
        "second_responses": len(second),
        "second_finish_reasons": dict(Counter(r["finish_reason"] for r in second)),
        "second_truncated": len(truncated_ids),
        "second_truncated_rate_all_cases": round(len(truncated_ids) / max(1, total), 4),
        "second_truncated_rate_returned_responses": round(
            len(truncated_ids) / max(1, len(second)), 4),
        "second_truncated_ids": truncated_ids,
        "second_stop_non_empty": sum(r["finish_reason"] == "stop"
                                     and bool(r["content"].strip()) for r in second),
        "second_empty_content": sum(not r["content"].strip() for r in second),
        "second_complete_understanding_tags": sum(
            "<problem_understanding>" in r["content"]
            and "</problem_understanding>" in r["content"] for r in second),
        "errors": sum(bool(row["error"]) for row in rows),
        "error_ids": [row["idx"] for row in rows if row["error"]],
        "mean_second_completion_tokens": round(statistics.mean(
            r["completion_tokens"] for r in second), 1) if second else 0.0,
        "max_second_completion_tokens": max(
            (r["completion_tokens"] for r in second), default=0),
        "mean_second_elapsed_seconds": round(statistics.mean(
            r["elapsed_seconds"] for r in second), 3) if second else 0.0,
        "mean_case_elapsed_seconds": round(statistics.mean(
            row["elapsed_seconds"] for row in rows), 3) if rows else 0.0,
        "total_completion_tokens": sum(r["completion_tokens"] for row in rows
                                       for r in row["rounds"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--ids", nargs="+", help="Run only the selected case IDs.")
    parser.add_argument("--first-tokens", type=int)
    parser.add_argument("--second-tokens", type=int)
    args = parser.parse_args()
    config = load_agent_config()
    if args.first_tokens is None:
        args.first_tokens = config.reasoner_first_round_max_tokens
    if args.second_tokens is None:
        args.second_tokens = config.reasoner_initial_followup_max_tokens
    cases = load_cases(args.dataset)
    if args.ids:
        cases = [item for item in cases if str(item["idx"]) in set(args.ids)]
    args.output_dir.mkdir(parents=True, exist_ok=False)
    lock = threading.Lock()
    attempt_counts: Counter = Counter()
    failures: Counter = Counter()

    def on_event(kind: str, data: dict[str, Any]) -> None:
        if kind not in {"request_attempt_started", "request_failed", "request_finished"}:
            return
        with lock:
            if kind == "request_attempt_started":
                attempt_counts[str(data.get("request_label", ""))] += 1
            if kind == "request_failed":
                failures[str(data.get("error_category", "unknown"))] += 1
            event = {"event_type": kind, "timestamp": datetime.now().isoformat(),
                     **{key: data.get(key) for key in (
                         "request_label", "attempt", "elapsed_seconds", "error_category",
                         "retryable", "backoff_seconds")}}
            with (args.output_dir / "requests.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")

    configure_request_controller(
        max_concurrency=config.intern_max_concurrency,
        breaker_threshold=config.intern_rate_limit_breaker,
        base_delay=config.intern_rate_limit_base_delay,
    )
    client = InternChatClient(
        api_key=config.intern_api_key, base_url=config.intern_base_url,
        model=config.intern_model, timeout=config.intern_timeout_seconds,
        max_retries=config.intern_max_retries, timeout_retries=config.intern_timeout_retries,
        event_callback=on_event,
    )
    started = time.monotonic()
    rows: list[dict[str, Any]] = []
    report = {
        "experiment": f"initial_understanding_{args.first_tokens}_then_followup",
        "dataset": str(args.dataset.resolve()), "total_cases": len(cases),
        "model": config.intern_model, "thinking_mode": True, "stream": False,
        "first_tokens": args.first_tokens, "second_tokens": args.second_tokens,
        "workers": args.workers, "temperature": config.reasoner_temperature,
        "system_prompt": INITIAL_REASONING_SYSTEM_PROMPT,
        "first_user_instruction": INITIAL_REASONING_USER_INSTRUCTION,
        "second_user_instruction": FOLLOWUP,
        "message_roles": ["system", "user", "assistant", "user"],
        "started_at": datetime.now().isoformat(),
    }
    print(json.dumps({"event": "started", "total": len(cases),
                      "first_tokens": args.first_tokens, "second_tokens": args.second_tokens}), flush=True)
    with (args.output_dir / "responses.jsonl").open("w", encoding="utf-8") as f:
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futures = [pool.submit(run_item, client, item, config.reasoner_temperature,
                                   args.first_tokens, args.second_tokens, config.intern_timeout_seconds)
                       for item in cases]
            for future in as_completed(futures):
                row = future.result()
                rows.append(row)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                summary = summarize(rows)
                with lock:
                    summary["physical_request_attempts"] = sum(attempt_counts.values())
                    summary["request_failure_categories"] = dict(failures)
                report.update(summary=summary, elapsed_seconds=round(time.monotonic() - started, 3))
                (args.output_dir / "report.json").write_text(
                    json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print(json.dumps({"completed": len(rows), "total": len(cases),
                                  "idx": row["idx"],
                                  "finish_reasons": [r["finish_reason"] for r in row["rounds"]],
                                  "truncated_so_far": summary["second_truncated"],
                                  "errors_so_far": summary["errors"]}), flush=True)
    print(json.dumps({"event": "finished", "summary": report["summary"]}), flush=True)


if __name__ == "__main__":
    main()
