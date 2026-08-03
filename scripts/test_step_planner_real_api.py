"""Send selected real problems to Intern and inspect step-planner round trips."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.agent_algorithms.openai_math.planning import (
    STEP_PLANNER_SYSTEM_PROMPT,
    build_step_planner_prompt,
)
from scripts.parse_step_planner_output import parse_steps


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")


DEFAULT_INPUTS = (
    ROOT / "data" / "single_intersecting_family_test.jsonl",
    ROOT / "data" / "single_surjection_derangement_test.jsonl",
    ROOT / "data" / "card_averaging_problem.jsonl",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Real API test for the standalone step planner")
    parser.add_argument("--input", action="append", type=Path, default=[])
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "outputs" / "step_planner_real_api.json",
    )
    parser.add_argument("--max-tokens", type=int, default=16000)
    return parser.parse_args()


def load_first_problem(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                return {"idx": row.get("idx", 0), "problem": str(row["problem"])}
    raise ValueError(f"no problem found in {path}")


def response_record(response: Any) -> dict[str, Any]:
    choice = response.choices[0]
    message = choice.message
    usage = getattr(response, "usage", None)
    return {
        "id": getattr(response, "id", ""),
        "model": getattr(response, "model", ""),
        "finish_reason": choice.finish_reason,
        "content": message.content,
        "tool_calls": [
            {
                "id": call.id,
                "name": call.function.name,
                "arguments": call.function.arguments,
            }
            for call in (message.tool_calls or [])
        ],
        "usage": usage.model_dump() if usage is not None and hasattr(usage, "model_dump") else str(usage or ""),
    }


def main() -> int:
    args = parse_args()
    paths = [path if path.is_absolute() else ROOT / path for path in (args.input or DEFAULT_INPUTS)]
    client = InternChatClient(timeout=120, max_retries=1)
    model = os.environ.get("INTERN_MODEL") or os.environ.get("INTERN_OPENAI_MODEL") or client.model
    records: list[dict[str, Any]] = []

    for case_number, path in enumerate(paths, start=1):
        item = load_first_problem(path)
        user_prompt = build_step_planner_prompt(
            problem=item["problem"],
            problem_spec={},
            mode="initial",
        )
        request = {
            "model": model,
            "messages": [
                {"role": "system", "content": STEP_PLANNER_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0,
            "max_tokens": args.max_tokens,
            "stream": False,
        }
        print(f"\n===== CASE {case_number} REQUEST =====", flush=True)
        print(json.dumps(request, ensure_ascii=False, indent=2), flush=True)
        record: dict[str, Any] = {
            "case": case_number,
            "source": str(path),
            "idx": item["idx"],
            "problem": item["problem"],
            "request": request,
        }
        try:
            response = client.chat(
                model=model,
                messages=request["messages"],
                temperature=0,
                max_tokens=args.max_tokens,
                stream=False,
            )
            raw = response_record(response)
            parsed = parse_steps(str(raw.get("content") or ""))
            record.update({"response": raw, "parsed": parsed})
            print(f"===== CASE {case_number} RAW RESPONSE =====", flush=True)
            print(json.dumps(raw, ensure_ascii=False, indent=2), flush=True)
            print(f"===== CASE {case_number} PARSED STEPS =====", flush=True)
            print(json.dumps(parsed, ensure_ascii=False, indent=2), flush=True)
        except Exception as exc:  # Keep diagnostics for every selected problem.
            record["error"] = {"type": type(exc).__name__, "message": str(exc)}
            print(f"===== CASE {case_number} ERROR =====", flush=True)
            print(json.dumps(record["error"], ensure_ascii=False, indent=2), flush=True)
        records.append(record)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved complete diagnostics to {args.output}", flush=True)
    return 0 if all("response" in record for record in records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
