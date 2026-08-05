"""Run only the step planner against every row in a JSONL dataset.

The model is asked for the line protocol. The parser still accepts the legacy
marker protocol, so this diagnostic records which protocol was returned and
whether the complete plan passed validation. No solver or verifier is called.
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
    STEP_PLANNER_SYSTEM_PROMPT,
    build_step_planner_prompt,
    parse_step_plan,
    planner_quality_feedback,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Real API step-planner protocol diagnostic")
    parser.add_argument("--input_file", type=Path, required=True)
    parser.add_argument("--output_dir", type=Path, required=True)
    parser.add_argument("--max_tokens", type=int, default=4096)
    parser.add_argument("--max_attempts", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=60.0)
    return parser.parse_args()


def load_rows(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle):
            if line.strip():
                row = json.loads(line)
                row.setdefault("idx", line_number)
                rows.append(row)
    return rows


def response_record(response: Any) -> dict[str, Any]:
    choice = response.choices[0]
    message = choice.message
    usage = getattr(response, "usage", None)
    return {
        "id": getattr(response, "id", ""),
        "model": getattr(response, "model", ""),
        "finish_reason": choice.finish_reason,
        "content": message.content or "",
        "usage": usage.model_dump() if usage is not None and hasattr(usage, "model_dump") else str(usage or ""),
    }


def main() -> int:
    args = parse_args()
    input_path = args.input_file if args.input_file.is_absolute() else ROOT / args.input_file
    output_dir = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    events_path = output_dir / "planner_events.jsonl"
    summary_path = output_dir / "planner_summary.json"
    if events_path.exists():
        events_path.unlink()

    rows = load_rows(input_path)
    client = InternChatClient(timeout=args.timeout, max_retries=0)
    model = os.environ.get("INTERN_MODEL") or os.environ.get("INTERN_OPENAI_MODEL") or client.model
    summaries: list[dict[str, Any]] = []

    with events_path.open("a", encoding="utf-8") as events:
        for number, row in enumerate(rows, start=1):
            started = time.perf_counter()
            record: dict[str, Any] = {
                "case": number,
                "idx": row.get("idx", number - 1),
                "problem": str(row.get("problem", "")),
                "request": {
                    "model": model,
                    "temperature": 0.2,
                    "max_tokens": args.max_tokens,
                    "thinking_mode": False,
                    "tools": [],
                },
            }
            try:
                base_prompt = build_step_planner_prompt(
                    problem=record["problem"],
                    problem_spec={},
                    mode="initial",
                )
                attempts = []
                parsed = None
                raw = {}
                parse_error = ""
                conversation = []
                user_prompt = base_prompt
                for attempt in range(1, max(1, args.max_attempts) + 1):
                    response = client.chat(
                        model=model,
                        messages=[
                            {"role": "system", "content": STEP_PLANNER_SYSTEM_PROMPT},
                            *conversation,
                            {"role": "user", "content": user_prompt},
                        ],
                        temperature=0.2,
                        max_tokens=args.max_tokens,
                        stream=False,
                        thinking_mode=False,
                    )
                    raw = response_record(response)
                    parsed = parse_step_plan(raw["content"], problem=record["problem"])
                    parse_error = parsed.parse_error
                    attempts.append(
                        {
                            "attempt": attempt,
                            "parse_ok": parsed.parse_ok,
                            "parse_error": parsed.parse_error,
                            "response": raw,
                        }
                    )
                    if parsed.parse_ok:
                        break
                    conversation.extend(
                        [
                            {"role": "user", "content": user_prompt},
                            {"role": "assistant", "content": str(raw.get("content") or "")},
                        ]
                    )
                    user_prompt = (
                        "The previous complete plan was rejected. Generate a new complete "
                        "plan from Step 1 without explanation. Audit every step. Rejection: "
                        + parse_error
                        + ". Required correction: "
                        + planner_quality_feedback(parse_error)
                    )
                assert parsed is not None
                record.update(
                    {
                        "status": "success",
                        "elapsed_seconds": round(time.perf_counter() - started, 3),
                        "response": raw,
                        "parsed": parsed.to_dict(),
                        "attempts": attempts,
                    }
                )
            except Exception as exc:  # Keep the remaining rows testable.
                record.update(
                    {
                        "status": "error",
                        "elapsed_seconds": round(time.perf_counter() - started, 3),
                        "error": {"type": type(exc).__name__, "message": str(exc)},
                    }
                )
            summaries.append(
                {
                    "case": record["case"],
                    "idx": record["idx"],
                    "status": record["status"],
                    "elapsed_seconds": record["elapsed_seconds"],
                    "parse_ok": record.get("parsed", {}).get("parse_ok", False),
                    "parse_error": record.get("parsed", {}).get("parse_error", record.get("error", {}).get("message", "")),
                    "step_count": len(record.get("parsed", {}).get("steps", [])),
                    "attempt_count": len(record.get("attempts", [])),
                    "protocol": "marker" if "[[PLAN_BEGIN]]" in record.get("response", {}).get("content", "") else "line",
                }
            )
            events.write(json.dumps(record, ensure_ascii=False) + "\n")
            events.flush()
            print(json.dumps(summaries[-1], ensure_ascii=False), flush=True)

    summary_path.write_text(json.dumps(summaries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if all(item["status"] == "success" and item["parse_ok"] for item in summaries) else 1


if __name__ == "__main__":
    raise SystemExit(main())
