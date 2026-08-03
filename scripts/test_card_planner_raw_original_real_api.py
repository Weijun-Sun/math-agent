"""Send the card problem with no planner-context wrapper at all."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.agent_algorithms.openai_math.planning import STEP_PLANNER_SYSTEM_PROMPT, parse_step_plan


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=ROOT / "data" / "card_averaging_problem.jsonl")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "card_planning_context_experiment" / "raw_original.json")
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--timeout", type=float, default=180.0)
    args = parser.parse_args()

    item = next(json.loads(line) for line in args.input.read_text(encoding="utf-8").splitlines() if line.strip())
    problem = str(item["problem"])
    client = InternChatClient(timeout=args.timeout, max_retries=1)
    model = os.environ.get("INTERN_MODEL") or os.environ.get("INTERN_OPENAI_MODEL") or client.model
    messages = [
        {"role": "system", "content": STEP_PLANNER_SYSTEM_PROMPT},
        {"role": "user", "content": problem},
    ]
    started = time.perf_counter()
    record = {
        "variant": "raw_original_only",
        "request": {"model": model, "messages": messages, "temperature": 0, "max_tokens": args.max_tokens, "tools": []},
    }
    try:
        response = client.chat(model=model, messages=messages, temperature=0, max_tokens=args.max_tokens, stream=False)
        choice = response.choices[0]
        content = str(choice.message.content or "")
        usage = getattr(response, "usage", None)
        parsed = parse_step_plan(content)
        record.update({
            "elapsed_seconds": round(time.perf_counter() - started, 3),
            "response": {
                "id": getattr(response, "id", ""),
                "model": getattr(response, "model", ""),
                "finish_reason": choice.finish_reason,
                "content": content,
                "tool_call_count": len(choice.message.tool_calls or []),
                "usage": usage.model_dump() if usage is not None and hasattr(usage, "model_dump") else {},
            },
            "parsed": parsed.to_dict(),
        })
        print(json.dumps({"finish_reason": choice.finish_reason, "parse_ok": parsed.parse_ok, "parse_error": parsed.parse_error, "content_chars": len(content)}, ensure_ascii=False))
    except Exception as exc:
        record.update({"elapsed_seconds": round(time.perf_counter() - started, 3), "error": {"type": type(exc).__name__, "message": str(exc)}})
        print(json.dumps(record["error"], ensure_ascii=False))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved to {args.output}")
    return 0 if "response" in record else 1


if __name__ == "__main__":
    raise SystemExit(main())
