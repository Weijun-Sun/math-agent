"""Evaluate the first-turn understanding response without running the solver."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import sys
import statistics
import time
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (  # noqa: E402
    build_initial_reasoning_messages,
    INITIAL_REASONING_SYSTEM_PROMPT,
)


def load_cases(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8-sig").strip()
    if not text:
        return []
    if text.startswith("["):
        value = json.loads(text)
        if not isinstance(value, list):
            raise ValueError("dataset JSON must contain a list")
        return [item for item in value if isinstance(item, dict)]
    return [
        json.loads(line)
        for line in text.splitlines()
        if line.strip()
    ]


def value(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def run_item(item: dict[str, Any]) -> dict[str, Any]:
    config = load_agent_config()
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=config.intern_timeout_seconds,
        max_retries=config.intern_max_retries,
        timeout_retries=config.intern_timeout_retries,
    )
    started = time.monotonic()
    try:
        response = client.chat(
            messages=build_initial_reasoning_messages(str(item["problem"])),
            temperature=float(config.reasoner_temperature),
            max_tokens=int(config.reasoner_first_round_max_tokens),
            thinking_mode=bool(config.reasoner_thinking_mode),
            request_label=f"understanding_eval_{item['idx']}",
        )
        choices = list(value(response, "choices", []) or [])
        choice = choices[0] if choices else {}
        message = value(choice, "message", {})
        usage = value(response, "usage", {})
        return {
            "idx": str(item["idx"]),
            "trial": int(item.get("_trial", 1)),
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "finish_reason": str(value(choice, "finish_reason", "")),
            "content": str(value(message, "content", "") or "").strip(),
            "reasoning_content_chars": len(
                str(value(message, "reasoning_content", "") or "")
            ),
            "prompt_tokens": int(value(usage, "prompt_tokens", 0) or 0),
            "completion_tokens": int(value(usage, "completion_tokens", 0) or 0),
            "error": "",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "idx": str(item["idx"]),
            "trial": int(item.get("_trial", 1)),
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "finish_reason": "error",
            "content": "",
            "reasoning_content_chars": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "error": f"{type(exc).__name__}: {exc}",
        }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dataset",
        type=Path,
        default=ROOT / "data" / "AIME2025_6题测试集.jsonl",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "output" / "initial_understanding_first_turn_eval.json",
    )
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--ids", nargs="*")
    parser.add_argument("--repeats", type=int, default=1)
    args = parser.parse_args()

    selected = [
        item
        for item in load_cases(args.dataset)
        if not args.ids or str(item["idx"]) in args.ids
    ]
    items = [
        {**item, "_trial": trial}
        for item in selected
        for trial in range(1, max(1, args.repeats) + 1)
    ]
    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        futures = [executor.submit(run_item, item) for item in items]
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            print(
                json.dumps(
                    {key: result[key] for key in (
                        "idx", "trial", "finish_reason", "elapsed_seconds", "completion_tokens"
                    )},
                    ensure_ascii=False,
                ),
                flush=True,
            )

    results.sort(key=lambda row: (row["idx"], row["trial"]))
    successful = [row for row in results if not row.get("error")]
    total = len(results)
    stop = [row for row in results if row["finish_reason"] == "stop"]
    non_empty = [row for row in results if row.get("content")]
    stop_non_empty = [row for row in stop if row.get("content")]
    completion_tokens = sorted(
        int(row["completion_tokens"]) for row in successful
    )
    def percentile(values: list[int], fraction: float) -> float:
        if not values:
            return 0.0
        position = (len(values) - 1) * fraction
        low = int(position)
        high = min(low + 1, len(values) - 1)
        return round(values[low] + (values[high] - values[low]) * (position - low), 1)

    report = {
        "thinking_mode": True,
        "max_tokens": int(load_agent_config().reasoner_first_round_max_tokens),
        "system_prompt": INITIAL_REASONING_SYSTEM_PROMPT,
        "message_source": "production build_initial_reasoning_messages",
        "summary": {
            "total": total,
            "stop": len(stop),
            "stop_rate": round(len(stop) / max(1, total), 4),
            "stop_and_non_empty": len(stop_non_empty),
            "stop_and_non_empty_rate": round(len(stop_non_empty) / max(1, total), 4),
            "non_empty": len(non_empty),
            "non_empty_rate": round(len(non_empty) / max(1, total), 4),
            "errors": total - len(successful),
            "error_rate": round((total - len(successful)) / max(1, total), 4),
            "mean_completion_tokens": round(
                statistics.mean(completion_tokens), 1
            ) if completion_tokens else 0.0,
            "p50_completion_tokens": percentile(completion_tokens, 0.50),
            "p95_completion_tokens": percentile(completion_tokens, 0.95),
        },
        "results": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
