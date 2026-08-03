"""Trace extraction-to-planning context variants for the card problem.

The planner system prompt is intentionally untouched.  Only the user-context
payload changes between variants.  Every stage is flushed to an events JSONL
file so a long-running API experiment remains inspectable.
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict
from pathlib import Path
import re
import sys
import time
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.agent_algorithms.openai_math.bootstrap import build_environment
from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.nodes.context import build_rule_context_node
from math_agent.agent_algorithms.openai_math.nodes.extract import extract_problem_node
from math_agent.agent_algorithms.openai_math.nodes.route import build_route_node
from math_agent.agent_algorithms.openai_math.planning import (
    STEP_PLANNER_SYSTEM_PROMPT,
    build_step_planner_prompt,
    parse_step_plan,
)
from math_agent.agent_algorithms.openai_math.state import (
    initial_solve_state,
    parsed_problem_from_graph_state,
)


DEFAULT_INPUT = ROOT / "data" / "card_averaging_problem.jsonl"
DEFAULT_OUTPUT_DIR = ROOT / "outputs" / "card_planning_context_experiment"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--skip-extraction", action="store_true")
    parser.add_argument("--disable-thinking", action="store_true")
    return parser.parse_args()


def load_problem(path: Path) -> tuple[int, str]:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line)
            return int(item.get("idx", 0)), str(item["problem"])
    raise ValueError(f"No JSONL item found in {path}")


def append_event(path: Path, event: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
        handle.flush()


def model_record(response: Any) -> dict[str, Any]:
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


def response_metrics(content: str, parsed: Any) -> dict[str, Any]:
    lines = str(content or "").splitlines()
    step_lines = [
        line.strip()
        for line in lines
        if re.match(r"^Step\s+\d+\s*[:：]", line.strip(), flags=re.IGNORECASE)
    ]
    return {
        "raw_chars": len(content or ""),
        "raw_lines": len(lines),
        "step_line_count": len(step_lines),
        "last_step_line": step_lines[-1] if step_lines else "",
        "parse_ok": bool(parsed.parse_ok),
        "parse_error": parsed.parse_error,
        "parsed_step_count": len(parsed.steps),
    }


def route_and_context(
    env: Any,
    *,
    problem: str,
    solve_state: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    state = {"problem": problem, "solve_state": solve_state}
    routed = build_route_node(env, state)
    route_state = {**state, **routed, "solve_state": routed["solve_state"]}
    contextual = build_rule_context_node(env, route_state)
    context_state = {**route_state, **contextual, "solve_state": contextual["solve_state"]}
    return route_state, context_state, {
        "route": context_state["solve_state"].get("route", {}),
        "active_tools": context_state["solve_state"].get("active_tools", []),
        "rule_context": context_state["solve_state"].get("rule_context", {}),
    }


def build_variant_prompt(
    *,
    problem: str,
    parsed: Any,
    routed_context: dict[str, Any],
    variant: str,
) -> str:
    parsed_spec = asdict(parsed)
    if variant == "original_only":
        spec: dict[str, Any] = {}
        suffix = ""
    elif variant == "parsed_problem_spec":
        spec = parsed_spec
        suffix = ""
    elif variant == "parsed_plus_route":
        spec = {**parsed_spec, "route": routed_context["route"]}
        suffix = ""
    elif variant == "full_routed_context":
        spec = {
            **parsed_spec,
            "route": routed_context["route"],
            "active_tools": routed_context["active_tools"],
            "rule_context": routed_context["rule_context"],
        }
        suffix = (
            "\n\nUse the routed capability context as constraints on executability. "
            "Do not solve the problem or return the final answer."
        )
    else:
        raise ValueError(f"unknown variant: {variant}")
    return build_step_planner_prompt(
        problem=problem,
        problem_spec=spec,
        completed_steps=[],
        failed_steps=[],
        mode="initial",
    ) + suffix


def main() -> int:
    args = parse_args()
    input_path = args.input if args.input.is_absolute() else ROOT / args.input
    output_dir = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    events_path = output_dir / "experiment.events.jsonl"
    result_path = output_dir / "experiment.json"
    if events_path.exists():
        events_path.unlink()

    idx, problem = load_problem(input_path)
    client = InternChatClient(timeout=args.timeout, max_retries=1)
    config = AgentConfig(planner_max_tokens=args.max_tokens, extractor_max_tokens=4096)
    env = build_environment(client, config)
    model = os.environ.get("INTERN_MODEL") or os.environ.get("INTERN_OPENAI_MODEL") or client.model
    base_state = {
        "problem": problem,
        "solve_state": initial_solve_state({"idx": idx}, session_id=f"card-plan-{idx}"),
    }
    append_event(events_path, {"event": "experiment_started", "idx": idx, "problem": problem})

    if args.skip_extraction:
        extracted_state = base_state
        extraction_record = {"skipped": True}
    else:
        started = time.perf_counter()
        extraction = extract_problem_node(env, base_state)
        extracted_state = {**base_state, **extraction, "solve_state": extraction["solve_state"]}
        extraction_record = {
            "elapsed_seconds": round(time.perf_counter() - started, 3),
            "trace": extraction.get("trace", []),
            "parsed": extraction["solve_state"].get("parsed", {}),
        }
    append_event(events_path, {"event": "extraction_finished", **extraction_record})

    route_state, context_state, routed_context = route_and_context(
        env,
        problem=problem,
        solve_state=extracted_state["solve_state"],
    )
    append_event(
        events_path,
        {
            "event": "routing_finished",
            "route": routed_context["route"],
            "active_tools": routed_context["active_tools"],
            "rule_context": routed_context["rule_context"],
        },
    )
    parsed = parsed_problem_from_graph_state(context_state)

    variants = ["original_only", "parsed_problem_spec", "parsed_plus_route", "full_routed_context"]
    records: list[dict[str, Any]] = []
    for variant in variants:
        prompt = build_variant_prompt(
            problem=problem,
            parsed=parsed,
            routed_context=routed_context,
            variant=variant,
        )
        started = time.perf_counter()
        record: dict[str, Any] = {
            "variant": variant,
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
        }
        try:
            response = client.chat(
                model=model,
                messages=record["request"]["messages"],
                temperature=0,
                max_tokens=args.max_tokens,
                stream=False,
                thinking_mode=False if args.disable_thinking else None,
            )
            raw = model_record(response)
            parsed_plan = parse_step_plan(str(raw.get("content") or ""))
            record.update(
                {
                    "elapsed_seconds": round(time.perf_counter() - started, 3),
                    "response": raw,
                    "metrics": response_metrics(str(raw.get("content") or ""), parsed_plan),
                    "parsed": parsed_plan.to_dict(),
                }
            )
        except Exception as exc:
            record.update(
                {
                    "elapsed_seconds": round(time.perf_counter() - started, 3),
                    "error": {"type": type(exc).__name__, "message": str(exc)},
                }
            )
        records.append(record)
        append_event(events_path, {"event": "planner_variant_finished", **record})
        print(
            json.dumps(
                {
                    "variant": variant,
                    "elapsed_seconds": record.get("elapsed_seconds"),
                    "finish_reason": record.get("response", {}).get("finish_reason", ""),
                    "metrics": record.get("metrics", {}),
                    "error": record.get("error", {}),
                },
                ensure_ascii=False,
            ),
            flush=True,
        )

    final = {
        "idx": idx,
        "problem": problem,
        "model": model,
        "extraction": extraction_record,
        "route": routed_context["route"],
        "active_tools": routed_context["active_tools"],
        "rule_context": routed_context["rule_context"],
        "variants": records,
    }
    result_path.write_text(json.dumps(final, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    append_event(events_path, {"event": "experiment_finished", "result": str(result_path)})
    print(f"Saved diagnostics to {result_path}")
    print(f"Saved event stream to {events_path}")
    return 0 if records and all("response" in record for record in records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
