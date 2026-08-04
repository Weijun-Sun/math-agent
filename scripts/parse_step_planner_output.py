"""Strictly parse a planner response and print extracted step fields."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from math_agent.agent_algorithms.openai_math.planning import parse_step_plan


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Parse an OpenAI-Math step-planner response")
    parser.add_argument("input", nargs="?", type=Path, help="UTF-8 response text file; stdin when omitted")
    parser.add_argument("--mode", default="initial", choices=("initial", "replan"))
    return parser.parse_args()


def parse_steps(text: str, *, mode: str = "initial") -> dict:
    """Return protocol diagnostics and only the extracted planning steps."""

    plan = parse_step_plan(text, mode=mode)
    return {
        "parse_ok": plan.parse_ok,
        "parse_error": plan.parse_error,
        "steps": [
            {
                "step_id": step.step_id,
                "goal": step.goal,
            }
            for step in plan.steps
        ],
    }


def main() -> int:
    args = parse_args()
    text = args.input.read_text(encoding="utf-8") if args.input else sys.stdin.read()
    result = parse_steps(text, mode=args.mode)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["parse_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
