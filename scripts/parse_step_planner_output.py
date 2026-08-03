"""Parse only ``Step N: task`` lines from a planner model response."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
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
    if not plan.parse_ok:
        extracted = _extract_last_step_sequence(text)
        if extracted:
            return {
                "parse_ok": True,
                "parse_error": "extra_text_ignored",
                "steps": extracted,
            }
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


def _extract_last_step_sequence(text: str) -> list[dict]:
    """Extract the last numbered sequence when a reasoning model leaks prose."""

    matches = []
    for line_number, line in enumerate(str(text or "").splitlines()):
        cleaned = line.strip()
        match = re.match(r"^(?:[-*]\s*)?Step\s+(\d+)\s*[:：]\s*(.+?)\s*$", cleaned, re.IGNORECASE)
        if match:
            matches.append((line_number, int(match.group(1)), match.group(2).strip()))
    groups: list[list[tuple[int, int, str]]] = []
    for item in matches:
        if item[1] == 1:
            groups.append([item])
        elif groups and item[1] == groups[-1][-1][1] + 1:
            groups[-1].append(item)
    if not groups:
        return []
    best = max(groups, key=lambda group: (group[-1][0], len(group)))
    return [{"step_id": f"step_{number}", "goal": goal} for _, number, goal in best]


def main() -> int:
    args = parse_args()
    text = args.input.read_text(encoding="utf-8") if args.input else sys.stdin.read()
    result = parse_steps(text, mode=args.mode)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["parse_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
