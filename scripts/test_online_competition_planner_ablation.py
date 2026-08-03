"""Compare planner fast/thinking modes on public competition problems."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.agent_algorithms.openai_math.planning import (
    STEP_PLANNER_SYSTEM_PROMPT,
    build_step_planner_prompt,
    parse_step_plan,
)


def load_problems(path: Path) -> list[dict[str, Any]]:
    problems: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line)
            problems.append(item)
    if not problems:
        raise ValueError(f"No problems found in {path}")
    return problems


def run_one(
    client: InternChatClient,
    *,
    model: str,
    problem_item: dict[str, Any],
    thinking_mode: bool,
    repeat: int,
    max_tokens: int,
) -> dict[str, Any]:
    problem = str(problem_item["problem"])
    messages = [
        {"role": "system", "content": STEP_PLANNER_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": build_step_planner_prompt(
                problem=problem,
                problem_spec={},
                mode="initial",
            ),
        },
    ]
    started = time.perf_counter()
    record: dict[str, Any] = {
        "idx": problem_item.get("idx"),
        "source": problem_item.get("source", ""),
        "repeat": repeat,
        "mode": "thinking" if thinking_mode else "fast",
        "request": {
            "model": model,
            "temperature": 0,
            "max_tokens": max_tokens,
            "thinking_mode": thinking_mode,
        },
    }
    try:
        response = client.chat(
            model=model,
            messages=messages,
            temperature=0,
            max_tokens=max_tokens,
            thinking_mode=thinking_mode,
        )
        choice = response.choices[0]
        content = str(choice.message.content or "")
        reasoning_content = str(getattr(choice.message, "reasoning_content", None) or "")
        parsed = parse_step_plan(content)
        usage = response.usage.model_dump() if response.usage else {}
        record.update(
            {
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "response": {
                    "model": getattr(response, "model", ""),
                    "finish_reason": choice.finish_reason,
                    "content": content,
                    "reasoning_content": reasoning_content,
                    "usage": usage,
                },
                "parsed": parsed.to_dict(),
                "stable_plan": bool(parsed.parse_ok and parsed.steps),
            }
        )
    except Exception as exc:
        record.update(
            {
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "error": {"type": type(exc).__name__, "message": str(exc)},
                "stable_plan": False,
            }
        )
    return record


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input",
        type=Path,
        default=ROOT / "data" / "online_imo_2017_planning_test.jsonl",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "outputs" / "planner_thinking_ablation" / "online_imo_2017.json",
    )
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--timeout", type=float, default=120.0)
    args = parser.parse_args()

    input_path = args.input if args.input.is_absolute() else ROOT / args.input
    output_path = args.output if args.output.is_absolute() else ROOT / args.output
    problems = load_problems(input_path)
    client = InternChatClient(timeout=args.timeout, max_retries=0)
    model = os.environ.get("INTERN_MODEL") or os.environ.get("INTERN_OPENAI_MODEL") or client.model
    result: dict[str, Any] = {
        "model": model,
        "input_file": str(input_path),
        "repeats": max(1, args.repeats),
        "results": [],
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)

    for problem_item in problems:
        for repeat in range(1, max(1, args.repeats) + 1):
            for thinking_mode in (False, True):
                record = run_one(
                    client,
                    model=model,
                    problem_item=problem_item,
                    thinking_mode=thinking_mode,
                    repeat=repeat,
                    max_tokens=args.max_tokens,
                )
                result["results"].append(record)
                output_path.write_text(
                    json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
                print(
                    json.dumps(
                        {
                            "idx": record["idx"],
                            "repeat": repeat,
                            "mode": record["mode"],
                            "stable_plan": record["stable_plan"],
                            "elapsed_seconds": record["elapsed_seconds"],
                        },
                        ensure_ascii=False,
                    ),
                    flush=True,
                )
    return 0 if all(item.get("stable_plan") for item in result["results"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
