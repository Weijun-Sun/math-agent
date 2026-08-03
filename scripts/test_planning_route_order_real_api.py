"""Real API A/B test for placing the step planner before or after routing."""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict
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
from math_agent.agent_algorithms.openai_math.nodes.route import build_route, route_to_dict
from math_agent.schemas import ParsedProblem


PROBLEM = (
    "设 f:{1,2,…,8}→{1,2,…,5} 是一个满射，并且对每个 i∈{1,2,…,5}，均有 f(i)≠i。"
    "满足条件的函数 f 共有多少个？"
)


class _Dispatcher:
    def has_available_tool(self, name: str) -> bool:
        return name == "solve_local_goal"

    def active_tool_names(self, hints: list[str], limit: int = 7) -> list[str]:
        return ["solve_local_goal"]


class _Agent:
    class _Config:
        helper_only = False
        enable_dynamic_tools = True
        enable_verifier = False

    config = _Config()
    tool_dispatcher = _Dispatcher()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "planning_route_order_real_api.json")
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--timeout", type=float, default=180.0)
    return parser.parse_args()


def _parsed() -> ParsedProblem:
    return ParsedProblem(
        problem_type="discrete_mathematics",
        subfield_candidates=["combinatorics"],
        variables=["f"],
        conditions=["f is surjective", "f(i) != i for i=1,...,5"],
        target="count functions",
        domain="finite set",
        answer_type="number",
    )


def _request_prompt(*, routed: bool, route: dict[str, Any]) -> str:
    spec = asdict(_parsed())
    if routed:
        spec["route"] = route
        spec["active_tools"] = list(route.get("tools", []) or [])
    prompt = build_step_planner_prompt(problem=PROBLEM, problem_spec=spec, mode="initial")
    if routed:
        prompt += (
            "\n\nCoarse route constraints (use these to keep the candidate path executable):\n"
            + json.dumps(route, ensure_ascii=False)
        )
    return prompt


def _record_response(response: Any) -> dict[str, Any]:
    choice = response.choices[0]
    message = choice.message
    usage = getattr(response, "usage", None)
    return {
        "id": getattr(response, "id", ""),
        "model": getattr(response, "model", ""),
        "finish_reason": choice.finish_reason,
        "content": message.content,
        "tool_call_count": len(message.tool_calls or []),
        "usage": usage.model_dump() if usage is not None and hasattr(usage, "model_dump") else {},
    }


def main() -> int:
    args = parse_args()
    parsed = _parsed()
    route = route_to_dict(build_route(_Agent(), PROBLEM, parsed))
    client = InternChatClient(timeout=args.timeout, max_retries=1)
    model = os.environ.get("INTERN_MODEL") or os.environ.get("INTERN_OPENAI_MODEL") or client.model
    records: list[dict[str, Any]] = []

    for label, routed in (("before_route", False), ("after_route", True)):
        prompt = _request_prompt(routed=routed, route=route)
        record: dict[str, Any] = {
            "variant": label,
            "request": {
                "model": model,
                "messages": [
                    {"role": "system", "content": STEP_PLANNER_SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0,
                "max_tokens": args.max_tokens,
                "tools": [],
            },
            "route": route if routed else {},
        }
        started = time.perf_counter()
        try:
            response = client.chat(
                model=model,
                messages=record["request"]["messages"],
                temperature=0,
                max_tokens=args.max_tokens,
                stream=False,
            )
            raw = _record_response(response)
            parsed_plan = parse_step_plan(str(raw.get("content") or ""))
            record.update(
                {
                    "elapsed_seconds": round(time.perf_counter() - started, 3),
                    "response": raw,
                    "parsed": parsed_plan.to_dict(),
                }
            )
            print(f"===== {label} =====")
            print(json.dumps({"response": raw, "parsed": parsed_plan.to_dict()}, ensure_ascii=False, indent=2))
        except Exception as exc:  # Keep the A/B record even when the service is unavailable.
            record.update(
                {
                    "elapsed_seconds": round(time.perf_counter() - started, 3),
                    "error": {"type": type(exc).__name__, "message": str(exc)},
                }
            )
            print(f"===== {label} ERROR =====")
            print(json.dumps(record["error"], ensure_ascii=False, indent=2))
        records.append(record)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved to {args.output}")
    return 0 if all("response" in record for record in records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
