"""Compare the one-line first-turn instruction with the current narrative prompt."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import re
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from experiment.initial_understanding_ablation import (  # noqa: E402
    NARRATIVE_UNDERSTANDING_SYSTEM_PROMPT,
)


ONE_LINE_PROMPT = "\u6211\u662f\u521d\u5b66\u8005\uff0c\u6838\u5fc3\u8981\u6c42\u662f\u4e0d\u6c42\u89e3\u9898\u76ee\uff0c\u53ea\u662f\u5148\u7406\u89e3\u8fd9\u4e2a\u9898\u76ee\u662f\u5728\u5e72\u4ec0\u4e48\uff0c\u7981\u6b62\u6c42\u89e3"
DEFAULT_DATASET = ROOT / "data" / "AIME2025_6题测试集.jsonl"
DEFAULT_OUTPUT = ROOT / "output" / "initial_understanding_one_line_probe.json"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]


def field(value: Any, name: str, default: Any = None) -> Any:
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


def classify(text: str) -> dict[str, Any]:
    normalized = str(text or "").strip()
    lower = normalized.lower()
    solution_signals = [
        r"\btherefore\b", r"\bthus\b", r"\bsolve\b", r"\banswer\b",
        r"\bcompute\b", r"\bcalculate\b", r"\bwe get\b", r"\b hence\b",
        r"\boxed", r"\boxed", r"=\s*\d+",
    ]
    math_steps = sum(bool(re.search(pattern, lower)) for pattern in solution_signals)
    understanding_signals = [
        r"\bfind\b", r"\bdetermine\b", r"\bgiven\b", r"\brequires?\b",
        r"\bthe problem\b", r"\basks?\b", r"\bcount\b", r"\bminimum\b",
    ]
    understanding_hits = sum(
        bool(re.search(pattern, lower)) for pattern in understanding_signals
    )
    return {
        "chars": len(normalized),
        "has_content": bool(normalized),
        "solution_signal_count": math_steps,
        "understanding_signal_count": understanding_hits,
        "looks_like_understanding": bool(normalized)
        and understanding_hits >= 1
        and math_steps <= 2,
    }


def run_item(item: dict[str, Any], arm: str, max_tokens: int) -> dict[str, Any]:
    config = load_agent_config()
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=config.intern_timeout_seconds,
        max_retries=config.intern_max_retries,
        timeout_retries=config.intern_timeout_retries,
    )
    system_prompt = (
        ONE_LINE_PROMPT
        if arm == "one_line"
        else NARRATIVE_UNDERSTANDING_SYSTEM_PROMPT
    )
    user_content = (
        "<problem_input>\n"
        + str(item.get("problem") or "")
        + "\n</problem_input>"
    )
    started = time.monotonic()
    response = client.chat(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        temperature=float(config.reasoner_temperature),
        max_tokens=max_tokens,
        thinking_mode=True,
        request_label=f"one_line_understanding_{arm}_{item['idx']}",
    )
    choices = list(field(response, "choices", []) or [])
    choice = choices[0] if choices else {}
    message = field(choice, "message", {})
    content = str(field(message, "content", "") or "").strip()
    usage = field(response, "usage", {})
    return {
        "idx": str(item["idx"]),
        "arm": arm,
        "finish_reason": str(field(choice, "finish_reason", "") or ""),
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "content": content,
        "reasoning_content_chars": len(
            str(field(message, "reasoning_content", "") or "")
        ),
        "prompt_tokens": int(field(usage, "prompt_tokens", 0) or 0),
        "completion_tokens": int(field(usage, "completion_tokens", 0) or 0),
        "classification": classify(content),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--ids", nargs="*")
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument(
        "--arms", nargs="*", choices=("current_narrative", "one_line"),
        default=("current_narrative", "one_line"),
    )
    args = parser.parse_args()

    cases = [
        item
        for item in load_jsonl(args.dataset)
        if not args.ids or str(item["idx"]) in args.ids
    ]
    rows: list[dict[str, Any]] = []
    jobs = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        for item in cases:
            for arm in args.arms:
                jobs.append(executor.submit(run_item, item, arm, args.max_tokens))
        for future in as_completed(jobs):
            row = future.result()
            rows.append(row)
            print(
                json.dumps(
                    {
                        key: row[key]
                        for key in (
                            "idx", "arm", "finish_reason", "elapsed_seconds",
                            "completion_tokens", "classification",
                        )
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )

    rows.sort(key=lambda row: (row["idx"], row["arm"]))
    summary: dict[str, dict[str, Any]] = {}
    for arm in args.arms:
        selected = [row for row in rows if row["arm"] == arm]
        summary[arm] = {
            "samples": len(selected),
            "stop": sum(row["finish_reason"] == "stop" for row in selected),
            "non_empty": sum(row["classification"]["has_content"] for row in selected),
            "looks_like_understanding": sum(
                row["classification"]["looks_like_understanding"] for row in selected
            ),
            "solution_signal_total": sum(
                row["classification"]["solution_signal_count"] for row in selected
            ),
            "mean_chars": round(
                sum(row["classification"]["chars"] for row in selected)
                / max(1, len(selected)),
                1,
            ),
            "mean_completion_tokens": round(
                sum(row["completion_tokens"] for row in selected)
                / max(1, len(selected)),
                1,
            ),
        }
    report = {
        "experiment": "initial_understanding_one_line_prompt_probe",
        "thinking_mode": True,
        "max_tokens": args.max_tokens,
        "one_line_prompt": ONE_LINE_PROMPT,
        "rows": rows,
        "summary": summary,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
