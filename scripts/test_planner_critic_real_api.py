"""Run the real Planner -> Plan Critic loop on a JSONL problem set.

This diagnostic tests only plan generation and plan review.  The Planner and
Critic use separate system prompts and separate request records.  A rejected
candidate causes the Planner to generate a complete new plan from Step 1;
the solver workflow is not entered by this script.
"""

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
    PLAN_CRITIC_SYSTEM_PROMPT,
    STEP_PLANNER_SYSTEM_PROMPT,
    build_plan_critic_prompt,
    build_step_planner_prompt,
    parse_plan_critic_response,
    parse_step_plan,
    planner_quality_feedback,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Real API Planner and Plan Critic diagnostic"
    )
    parser.add_argument(
        "--input_file",
        type=Path,
        default=ROOT / "data" / "discrete_online_hard_test.jsonl",
    )
    parser.add_argument(
        "--output_dir",
        type=Path,
        default=ROOT / "outputs" / "planner_critic_real_api_20260805",
    )
    parser.add_argument("--max_tokens", type=int, default=4096)
    parser.add_argument("--critic_max_tokens", type=int, default=2048)
    parser.add_argument("--max_attempts", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--model", default="")
    return parser.parse_args()


def load_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict):
                continue
            row.setdefault("idx", line_number)
            rows.append(row)
    return rows


def response_record(response: Any) -> dict[str, Any]:
    choice = response.choices[0]
    message = choice.message
    usage = getattr(response, "usage", None)
    if usage is not None and hasattr(usage, "model_dump"):
        usage_value: Any = usage.model_dump()
    else:
        usage_value = str(usage or "")
    return {
        "id": getattr(response, "id", ""),
        "model": getattr(response, "model", ""),
        "finish_reason": getattr(choice, "finish_reason", ""),
        "content": str(getattr(message, "content", "") or ""),
        "usage": usage_value,
    }


def emit(handle: Any, event: str, **payload: Any) -> None:
    handle.write(
        json.dumps(
            {"timestamp": time.time(), "event": event, **payload},
            ensure_ascii=False,
            default=str,
        )
        + "\n"
    )
    handle.flush()


def retry_prompt(error: str) -> str:
    return (
        "The previous complete candidate plan was rejected. Generate a new "
        "complete plan from Step 1 without explanation or review text. Audit "
        "every step. Rejection: "
        + str(error or "invalid candidate plan")
        + ". Required correction: "
        + planner_quality_feedback(error)
    )


def run_case(
    row: dict[str, Any],
    *,
    case_number: int,
    client: InternChatClient,
    model: str,
    max_tokens: int,
    critic_max_tokens: int,
    max_attempts: int,
    events: Any,
) -> dict[str, Any]:
    problem = str(row.get("problem") or row.get("question") or "").strip()
    base_prompt = build_step_planner_prompt(
        problem=problem,
        problem_spec={},
        mode="initial",
    )
    conversation: list[dict[str, str]] = []
    user_prompt = base_prompt
    attempts: list[dict[str, Any]] = []
    final_plan: dict[str, Any] | None = None
    started = time.perf_counter()

    for attempt_number in range(1, max(1, max_attempts) + 1):
        emit(
            events,
            "planner_request",
            case=case_number,
            attempt=attempt_number,
            request={
                "model": model,
                "temperature": 0.2,
                "max_tokens": max_tokens,
                "thinking_mode": False,
                "tools": [],
            },
        )
        planner_raw = ""
        try:
            response = client.chat(
                model=model,
                messages=[
                    {"role": "system", "content": STEP_PLANNER_SYSTEM_PROMPT},
                    *conversation,
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.2,
                max_tokens=max_tokens,
                stream=False,
                thinking_mode=False,
            )
            planner_raw = response_record(response)["content"]
            parsed = parse_step_plan(planner_raw, problem=problem)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            attempts.append(
                {
                    "attempt": attempt_number,
                    "accepted": False,
                    "stage": "planner_request",
                    "error": error,
                }
            )
            emit(
                events,
                "planner_error",
                case=case_number,
                attempt=attempt_number,
                error=error,
            )
            user_prompt = retry_prompt(error)
            continue

        emit(
            events,
            "planner_response",
            case=case_number,
            attempt=attempt_number,
            content=planner_raw,
            parse_ok=parsed.parse_ok,
            parse_error=parsed.parse_error,
            step_count=len(parsed.steps),
        )
        if not parsed.parse_ok or not parsed.steps:
            error = f"planner_parse_rejected: {parsed.parse_error}"
            attempts.append(
                {
                    "attempt": attempt_number,
                    "accepted": False,
                    "stage": "planner_parse",
                    "error": error,
                    "planner_response": planner_raw,
                }
            )
            conversation.extend(
                [
                    {"role": "user", "content": user_prompt},
                    {
                        "role": "assistant",
                        "content": "The candidate plan was rejected; regenerate it from Step 1.",
                    },
                ]
            )
            user_prompt = retry_prompt(error)
            continue

        candidate_plan = parsed.to_dict()
        critic_prompt = build_plan_critic_prompt(
            problem=problem,
            candidate_plan=candidate_plan,
            verified_facts={},
            verified_artifacts={},
            failures=[],
        )
        emit(
            events,
            "critic_request",
            case=case_number,
            attempt=attempt_number,
            request={
                "model": model,
                "temperature": 0.0,
                "max_tokens": critic_max_tokens,
                "thinking_mode": False,
                "tools": [],
            },
            candidate_plan=candidate_plan,
        )
        try:
            critic_response = client.chat(
                model=model,
                messages=[
                    {"role": "system", "content": PLAN_CRITIC_SYSTEM_PROMPT},
                    {"role": "user", "content": critic_prompt},
                ],
                temperature=0.0,
                max_tokens=critic_max_tokens,
                stream=False,
                thinking_mode=False,
            )
            critic_record = response_record(critic_response)
            review = parse_plan_critic_response(critic_record["content"])
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            attempts.append(
                {
                    "attempt": attempt_number,
                    "accepted": False,
                    "stage": "critic_request",
                    "error": error,
                    "planner_response": planner_raw,
                }
            )
            emit(
                events,
                "critic_error",
                case=case_number,
                attempt=attempt_number,
                error=error,
            )
            conversation.extend(
                [
                    {"role": "user", "content": user_prompt},
                    {
                        "role": "assistant",
                        "content": "The candidate plan was rejected; regenerate it from Step 1.",
                    },
                ]
            )
            user_prompt = retry_prompt(error)
            continue

        emit(
            events,
            "critic_response",
            case=case_number,
            attempt=attempt_number,
            content=review.raw_response,
            status=review.status,
            parse_ok=review.parse_ok,
            parse_error=review.parse_error,
            issues=review.issues,
        )
        if review.parse_ok and review.status == "accepted":
            final_plan = candidate_plan
            attempts.append(
                {
                    "attempt": attempt_number,
                    "accepted": True,
                    "stage": "critic",
                    "critic_status": review.status,
                    "critic_issues": review.issues,
                    "planner_response": planner_raw,
                    "critic_response": review.raw_response,
                }
            )
            break

        error = "plan_critic_rejected: " + "; ".join(
            review.issues or [review.parse_error or "uncertain review"]
        )
        attempts.append(
            {
                "attempt": attempt_number,
                "accepted": False,
                "stage": "critic",
                "error": error,
                "critic_status": review.status,
                "critic_issues": review.issues,
                "planner_response": planner_raw,
                "critic_response": review.raw_response,
            }
        )
        conversation.extend(
            [
                {"role": "user", "content": user_prompt},
                {
                    "role": "assistant",
                    "content": "The candidate plan was rejected; regenerate it from Step 1.",
                },
            ]
        )
        user_prompt = retry_prompt(error)

    return {
        "case": case_number,
        "idx": row.get("idx", case_number - 1),
        "problem": problem,
        "status": "accepted" if final_plan is not None else "rejected",
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "attempt_count": len(attempts),
        "attempts": attempts,
        "final_plan": final_plan,
    }


def main() -> int:
    args = parse_args()
    input_path = args.input_file if args.input_file.is_absolute() else ROOT / args.input_file
    output_dir = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    events_path = output_dir / "planner_critic.events.jsonl"
    summary_path = output_dir / "planner_critic.summary.json"
    if events_path.exists():
        events_path.unlink()

    rows = load_rows(input_path)
    client = InternChatClient(timeout=args.timeout, max_retries=0)
    model = args.model or os.environ.get("INTERN_MODEL") or client.model
    results: list[dict[str, Any]] = []
    with events_path.open("a", encoding="utf-8") as events:
        for case_number, row in enumerate(rows, start=1):
            result = run_case(
                row,
                case_number=case_number,
                client=client,
                model=model,
                max_tokens=max(256, args.max_tokens),
                critic_max_tokens=max(256, args.critic_max_tokens),
                max_attempts=max(1, args.max_attempts),
                events=events,
            )
            results.append(result)
            case_path = output_dir / f"{case_number - 1}.json"
            case_path.write_text(
                json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n",
                encoding="utf-8",
            )
            print(
                json.dumps(
                    {
                        "case": result["case"],
                        "idx": result["idx"],
                        "status": result["status"],
                        "attempt_count": result["attempt_count"],
                        "elapsed_seconds": result["elapsed_seconds"],
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )

    summary = {
        "input_file": str(input_path),
        "output_dir": str(output_dir),
        "model": model,
        "planner_max_tokens": args.max_tokens,
        "critic_max_tokens": args.critic_max_tokens,
        "planner_thinking_mode": False,
        "critic_thinking_mode": False,
        "case_count": len(results),
        "accepted_count": sum(item["status"] == "accepted" for item in results),
        "rejected_count": sum(item["status"] != "accepted" for item in results),
        "results": [
            {
                "case": item["case"],
                "idx": item["idx"],
                "status": item["status"],
                "attempt_count": item["attempt_count"],
                "elapsed_seconds": item["elapsed_seconds"],
            }
            for item in results
        ],
    }
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return 0 if summary["rejected_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
