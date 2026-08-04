"""Probe every production LLM wrapper through the canonical client path."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.agent_algorithms.openai_math.bootstrap import build_environment
from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.planning.step_planner import (
    build_step_planner_prompt,
)
from math_agent.agent_algorithms.openai_math.reasoning import control_tools


def _response_summary(response: Any) -> dict[str, Any]:
    if hasattr(response, "to_dict"):
        data = response.to_dict()
        return {
            "finish_reason": data.get("finish_reason", ""),
            "content_chars": len(str(data.get("content") or "")),
            "tool_calls": [call.get("name", "") for call in data.get("tool_calls", [])],
        }
    return {"type": type(response).__name__, "content_chars": len(str(response or ""))}


def _request_history(wrapper: Any) -> list[dict[str, Any]]:
    history = getattr(wrapper, "request_history", [])
    return list(history) if isinstance(history, list) else []


def _run_probe(name: str, action: Callable[[], Any], wrapper: Any) -> dict[str, Any]:
    started = time.perf_counter()
    record: dict[str, Any] = {"name": name}
    try:
        result = action()
        record.update(
            {
                "status": "success",
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "result": result if isinstance(result, dict) else _response_summary(result),
            }
        )
    except Exception as exc:
        record.update(
            {
                "status": "failed",
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "error": {"type": type(exc).__name__, "message": str(exc)},
            }
        )
    record["request_history"] = _request_history(wrapper)
    record["last_request"] = getattr(wrapper, "last_request_summary", {})
    print(json.dumps(record, ensure_ascii=False), flush=True)
    return record


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "outputs" / "request_contract_real_api_20260803" / "all_llm_profiles.json",
    )
    parser.add_argument("--timeout", type=float, default=60.0)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    events_path = args.output.with_suffix(".events.jsonl")
    if events_path.exists():
        events_path.unlink()

    client = InternChatClient(timeout=args.timeout, max_retries=0)
    config = AgentConfig(
        extractor_max_tokens=1024,
        planner_max_tokens=4096,
        reason_max_tokens=4096,
        helper_max_tokens=16000,
        code_agent_max_tokens=16000,
        answer_formatter_max_tokens=2048,
        answer_formatter_thinking_mode=False,
        planner_thinking_mode=False,
    )
    env = build_environment(client, config)
    problem = "Compute the number of integers in {1, 2, 3, 4} that are even."
    probes: list[tuple[str, Callable[[], Any], Any]] = [
        (
            "extractor",
            lambda: env.openai_extract_llm(
                f"Original problem:\n{problem}",
                temperature=0.0,
                max_tokens=config.extractor_max_tokens,
            ),
            env.openai_extract_llm,
        ),
        (
            "planner",
            lambda: env.openai_planner_llm(
                build_step_planner_prompt(
                    problem=problem,
                    problem_spec={},
                    mode="initial",
                ),
                temperature=config.planner_temperature,
                max_tokens=config.planner_max_tokens,
                thinking_mode=config.planner_thinking_mode,
            ),
            env.openai_planner_llm,
        ),
        (
            "reasoner",
            lambda: env.openai_reason_llm(
                "Submit the final answer 2 using the available native tool.",
                tools=control_tools.control_tool_schemas(["submit_answer"]),
                tool_choice="required",
                temperature=config.policy_temperature,
                max_tokens=config.reason_max_tokens,
            ),
            env.openai_reason_llm,
        ),
        (
            "local_helper",
            lambda: env.helper_llm.solve_local_goal(
                "State whether 2 is an even integer.",
                context="Use the standard definition of an even integer.",
                expected_output="success or uncertain local conclusion",
            ),
            env.helper_llm,
        ),
        (
            "code_agent",
            lambda: env.code_agent_llm.solve_code_agent(
                local_goal="Compute 17 * 19 and return the integer result.",
                context="This is a numeric calculation only.",
                expected_output="one integer",
            ),
            env.code_agent_llm,
        ),
        (
            "helper_code_agent",
            lambda: env.helper_code_agent_llm.solve_code_agent(
                local_goal="Compute 23 + 29 and return the integer result.",
                context="This is a numeric calculation only.",
                expected_output="one integer",
            ),
            env.helper_code_agent_llm,
        ),
        (
            "answer_formatter",
            lambda: env.openai_answer_formatter_llm(
                "conclusions.content: 2\ncompiled_answer: 2\nraw_solver_output: 2",
                temperature=0.0,
                max_tokens=config.answer_formatter_max_tokens,
                thinking_mode=config.answer_formatter_thinking_mode,
            ),
            env.openai_answer_formatter_llm,
        ),
        (
            "verifier",
            lambda: env.openai_verifier_agent(
                "Check this claim only: 2 is even. Return your verification report.",
                temperature=config.verifier_temperature,
                max_tokens=1024,
            ),
            env.openai_verifier_agent,
        ),
        (
            "proof_reasoner",
            lambda: env.openai_proof_reason_llm(
                "Submit the short proof conclusion that 2 is even using the available native tool.",
                tools=control_tools.control_tool_schemas(["submit_answer"]),
                tool_choice="required",
                temperature=0.0,
                max_tokens=config.reason_max_tokens,
            ),
            env.openai_proof_reason_llm,
        ),
        (
            "proof_verifier",
            lambda: env.openai_proof_verifier_agent(
                "Review the statement: 2 is even. Return a concise verification report.",
                temperature=0.0,
                max_tokens=1024,
            ),
            env.openai_proof_verifier_agent,
        ),
    ]

    records: list[dict[str, Any]] = []
    for name, action, wrapper in probes:
        record = _run_probe(name, action, wrapper)
        records.append(record)
        with events_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
            handle.flush()

    summary = {
        "total": len(records),
        "success": sum(item.get("status") == "success" for item in records),
        "failed": sum(item.get("status") == "failed" for item in records),
        "canonical_fields": [
            "model", "messages", "tools", "tool_choice", "temperature",
            "top_p", "max_tokens", "n", "stream", "thinking_mode",
        ],
        "records": records,
    }
    args.output.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: summary[key] for key in ("total", "success", "failed")}, ensure_ascii=False), flush=True)
    print(f"Saved to {args.output}", flush=True)
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
