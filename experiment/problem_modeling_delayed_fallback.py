"""Compare one-turn modeling extraction with a delayed Fast fallback."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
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

from experiment.problem_modeling_extraction_ab import (  # noqa: E402
    DEFAULT_DATASET,
    DEFAULT_LOG_DIR,
    SYSTEM_PROMPT,
    load_case,
    load_jsonl,
)
from experiment.thinking_state_history_stream import collect  # noqa: E402
from llm_client import InternChatClient  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402


USER_SUFFIX = (
    "直接从给的内容将建模的内容提取出来，你的任务就只是提取，"
    "内部禁止思考其他的任何事情，直接输出提取的信息"
)
DEFAULT_OUTPUT = ROOT / "output" / "problem_modeling_one_round_delayed_fast_20261009"


def save(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def make_request(case: dict, model: str, max_tokens: int, mode: str) -> dict:
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": case["first_reasoning"] + "\n\n" + USER_SUFFIX,
            },
        ],
        "max_tokens": max_tokens,
        "temperature": 0.0,
        "extra_body": {"thinking_mode": mode == "thinking"},
        "stream": True,
        "stream_options": {"include_usage": True},
    }


def run_arm(
    client: InternChatClient,
    request: dict,
    folder: Path,
    timeout: float,
    origin: float,
    started: threading.Event | None = None,
) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    save(folder / "request.json", request)
    started_at = time.monotonic()
    if started is not None:
        started.set()
    result = collect(client, request, folder, timeout)
    result["started_seconds"] = round(started_at - origin, 3)
    result["completed_seconds"] = round(time.monotonic() - origin, 3)
    save(folder / "result.json", result)
    print(
        f"  {folder.parent.name}: {result['elapsed_seconds']}s "
        f"finish={result['finish_reason']} chars={len(result['content'])}",
        flush=True,
    )
    return result


def usable(result: dict) -> bool:
    return (
        result.get("error") is None
        and result.get("finish_reason") == "stop"
        and bool(str(result.get("content") or "").strip())
    )


def select_result(thinking: dict, fast: dict) -> dict:
    truncated = thinking.get("finish_reason") in {"length", "token_limit"}
    mode = "fast" if truncated else "thinking"
    result = fast if truncated else thinking
    return {
        "mode": mode,
        "reason": "thinking_truncated" if truncated else "thinking_primary",
        "content": result["content"],
        "finish_reason": result["finish_reason"],
        "error": result["error"],
        "usable": usable(result),
        "ready_seconds": (
            max(thinking["completed_seconds"], fast["completed_seconds"])
            if truncated
            else thinking["completed_seconds"]
        ),
    }


def summarize(rows: list[dict]) -> dict:
    summary: dict[str, Any] = {}
    for mode in ("thinking", "fast"):
        results = [row[mode] for row in rows]
        summary[mode] = {
            "samples": len(results),
            "usable": sum(usable(result) for result in results),
            "nonempty": sum(bool(result["content"].strip()) for result in results),
            "truncated": sum(
                result["finish_reason"] in {"length", "token_limit"}
                for result in results
            ),
            "errors": sum(result["error"] is not None for result in results),
            "mean_request_seconds": round(
                statistics.mean(result["elapsed_seconds"] for result in results), 3
            ),
        }
    selections = [row["selected"] for row in rows]
    summary["selected"] = {
        "samples": len(selections),
        "usable": sum(result["usable"] for result in selections),
        "nonempty": sum(bool(result["content"].strip()) for result in selections),
        "thinking_selected": sum(result["mode"] == "thinking" for result in selections),
        "fast_selected": sum(result["mode"] == "fast" for result in selections),
        "mean_ready_seconds": round(
            statistics.mean(result["ready_seconds"] for result in selections), 3
        ),
    }
    summary["requests"] = 2 * len(rows)
    summary["total_completion_tokens"] = sum(
        int((row[mode].get("usage") or {}).get("completion_tokens") or 0)
        for row in rows
        for mode in ("thinking", "fast")
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--log-dir", type=Path, default=DEFAULT_LOG_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--delay-seconds", type=float, default=3.0)
    parser.add_argument("--timeout", type=float, default=240.0)
    parser.add_argument("--ids", nargs="*")
    args = parser.parse_args()
    if args.max_tokens < 1 or args.delay_seconds < 0:
        parser.error("max-tokens must be positive and delay-seconds nonnegative")
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    config = load_agent_config()
    cases = [
        load_case(str(row["idx"]), str(row.get("problem") or ""), args.log_dir.resolve())
        for row in load_jsonl(args.dataset.resolve())
        if not args.ids or str(row["idx"]) in args.ids
    ]
    if not cases:
        parser.error("no cases selected")
    clients = {
        mode: InternChatClient(
            api_key=config.intern_api_key,
            base_url=config.intern_base_url,
            model=config.intern_model,
            timeout=args.timeout,
            max_retries=0,
            timeout_retries=0,
        )
        for mode in ("thinking", "fast")
    }
    report = {
        "experiment": "one_round_modeling_thinking_with_delayed_fast_fallback",
        "system_prompt": SYSTEM_PROMPT,
        "user_suffix": USER_SUFFIX,
        "max_tokens": args.max_tokens,
        "delay_seconds": args.delay_seconds,
        "temperature": 0.0,
        "stream": True,
        "requests_per_mode_per_case": 1,
        "selection_rule": "Use Fast only when Thinking ends with length/token_limit.",
        "production_workflow_modified": False,
        "results": [],
    }
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            for position, case in enumerate(cases, start=1):
                print(f"[{position}/{len(cases)}] {case['id']}", flush=True)
                origin = time.monotonic()
                started = threading.Event()
                thinking_future = executor.submit(
                    run_arm,
                    clients["thinking"],
                    make_request(case, config.intern_model, args.max_tokens, "thinking"),
                    args.output / "thinking" / case["id"],
                    args.timeout,
                    origin,
                    started,
                )
                if not started.wait(timeout=args.timeout):
                    raise TimeoutError("Thinking request did not start")
                time.sleep(args.delay_seconds)
                fast_future = executor.submit(
                    run_arm,
                    clients["fast"],
                    make_request(case, config.intern_model, args.max_tokens, "fast"),
                    args.output / "fast" / case["id"],
                    args.timeout,
                    origin,
                )
                thinking = thinking_future.result()
                fast = fast_future.result()
                selected = select_result(thinking, fast)
                row = {
                    "id": case["id"],
                    "source_path": case["source_path"],
                    "source_chars": len(case["first_reasoning"]),
                    "thinking": thinking,
                    "fast": fast,
                    "selected": selected,
                }
                print(
                    f"  selected={selected['mode']} usable={selected['usable']} "
                    f"ready={selected['ready_seconds']}s",
                    flush=True,
                )
                save(args.output / f"{case['id']}.json", row)
                report["results"].append(row)
                save(args.output / "report.partial.json", report)
    finally:
        for client in clients.values():
            client.client.close()

    report["summary"] = summarize(report["results"])
    save(args.output / "report.json", report)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
