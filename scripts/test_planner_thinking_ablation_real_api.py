"""Compare planner fast mode and thinking mode on one real problem."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import os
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


def load_problem(path: Path) -> tuple[int, str]:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line)
            return int(item.get("idx", 0)), str(item["problem"])
    raise ValueError(f"No problem found in {path}")


def run_mode(
    client: InternChatClient,
    *,
    model: str,
    problem: str,
    enable_thinking: bool,
    max_tokens: int,
) -> dict[str, Any]:
    messages = [
        {"role": "system", "content": STEP_PLANNER_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": build_step_planner_prompt(problem=problem, problem_spec={}, mode="initial"),
        },
    ]
    started = time.perf_counter()
    record: dict[str, Any] = {
        "mode": "thinking" if enable_thinking else "fast",
        "request": {
            "model": model,
            "temperature": 0,
            "max_tokens": max_tokens,
            "thinking_mode": enable_thinking,
        },
    }
    try:
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": max_tokens,
            "stream": False,
        }
        kwargs["thinking_mode"] = enable_thinking
        response = client.chat(**kwargs)
        choice = response.choices[0]
        content = str(choice.message.content or "")
        parsed = parse_step_plan(content)
        record.update(
            {
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "response": {
                    "model": getattr(response, "model", ""),
                    "finish_reason": choice.finish_reason,
                    "content": content,
                    "usage": (
                        response.usage.model_dump()
                        if getattr(response, "usage", None) is not None
                        and hasattr(response.usage, "model_dump")
                        else {}
                    ),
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
    parser.add_argument("--input", type=Path, default=ROOT / "data" / "card_averaging_problem.jsonl")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "outputs" / "planner_thinking_ablation" / "card.json",
    )
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--repeats", type=int, default=1)
    args = parser.parse_args()

    input_path = args.input if args.input.is_absolute() else ROOT / args.input
    output_path = args.output if args.output.is_absolute() else ROOT / args.output
    _, problem = load_problem(input_path)
    client = InternChatClient(timeout=args.timeout, max_retries=0)
    model = os.environ.get("INTERN_MODEL") or os.environ.get("INTERN_OPENAI_MODEL") or client.model
    records: list[dict[str, Any]] = []
    for repeat in range(1, max(1, args.repeats) + 1):
        for enable_thinking in (False, True):
            record = run_mode(
                client,
                model=model,
                problem=problem,
                enable_thinking=enable_thinking,
                max_tokens=args.max_tokens,
            )
            record["repeat"] = repeat
            records.append(record)
    result = {
        "model": model,
        "problem_file": str(input_path),
        "results": records,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if all(item.get("stable_plan") for item in result["results"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
