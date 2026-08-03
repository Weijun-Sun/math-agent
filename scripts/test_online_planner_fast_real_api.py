"""Run the production step-planner wrapper on selected online contest problems."""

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
from math_agent.agent_algorithms.openai_math.bootstrap import OpenAIModelAgent
from math_agent.agent_algorithms.openai_math.planning import (
    STEP_PLANNER_SYSTEM_PROMPT,
    StepPlannerTool,
)


def load_problems(path: Path) -> list[dict[str, Any]]:
    problems: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            problems.append(json.loads(line))
    return problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input",
        type=Path,
        default=ROOT / "data" / "online_imo2023_selected.jsonl",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "outputs" / "online_contest_planner_fast" / "imo2023.json",
    )
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument("--max-tokens", type=int, default=4096)
    args = parser.parse_args()

    input_path = args.input if args.input.is_absolute() else ROOT / args.input
    output_path = args.output if args.output.is_absolute() else ROOT / args.output
    client = InternChatClient(timeout=args.timeout, max_retries=0)
    model = os.environ.get("INTERN_MODEL") or os.environ.get("INTERN_OPENAI_MODEL") or client.model
    planner_llm = OpenAIModelAgent(client, STEP_PLANNER_SYSTEM_PROMPT, "online_step_planner")
    planner = StepPlannerTool(planner_llm, max_tokens=args.max_tokens, enable_thinking=False)

    records: list[dict[str, Any]] = []
    for item in load_problems(input_path):
        started = time.perf_counter()
        try:
            result = planner.plan_solution_steps(
                problem=str(item.get("problem") or ""),
                session_id=f"online-{item.get('idx', len(records))}",
            )
            record = {
                "idx": item.get("idx"),
                "contest": item.get("contest"),
                "problem_number": item.get("problem_number"),
                "source": item.get("source"),
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "request_policy": {
                    "thinking_mode": False,
                    "max_tokens": args.max_tokens,
                },
                "result": result,
                "stable_plan": result.get("status") == "success" and bool(result.get("steps")),
            }
        except Exception as exc:
            record = {
                "idx": item.get("idx"),
                "contest": item.get("contest"),
                "problem_number": item.get("problem_number"),
                "source": item.get("source"),
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "request_policy": {
                    "thinking_mode": False,
                    "max_tokens": args.max_tokens,
                },
                "error": {"type": type(exc).__name__, "message": str(exc)},
                "stable_plan": False,
            }
        records.append(record)
        print(json.dumps(record, ensure_ascii=False))

    output = {
        "model": model,
        "input_file": str(input_path),
        "source_policy": "Official IMO 2023 problem statement",
        "results": records,
        "stable_count": sum(bool(item.get("stable_plan")) for item in records),
        "total_count": len(records),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: output[key] for key in ("model", "stable_count", "total_count")}, ensure_ascii=False))
    return 0 if output["stable_count"] == output["total_count"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
