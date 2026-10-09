"""Compare tool routing with and without CodeAgent text in the Reasoner prompt."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import time


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import InternChatClient, configure_request_controller  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (  # noqa: E402
    REASONER_SYSTEM_PROMPT,
)
from math_agent.agent_algorithms.agents.thinking import reason_agent as reason_module  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.reason_agent import ReasonerAgent  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402


OLD_COMPUTE_APPENDIX = """
Use compute_agent whenever writing and running code can obtain useful information
more efficiently, reliably, or at larger scale than continued reasoning.
Before calling, convert the need into one self-contained executable computation
with exactly four fields: problem, task, output_spec, and constraints.
When the next action is a concrete computation, issue the native tool call directly.
CodeAgent returns data only; the Reasoner interprets it.
""".strip()

CASES = [
    ("prime_count", True, "Compute the exact number of primes not exceeding 1,000,000."),
    ("digit_dp", True, "Count integers from 0 through 10^15 whose digit sum is 61 and which are divisible by 29."),
    ("permutation_search", True, "Count permutations of 0 through 9 in which adjacent entries never differ by 1 and the first entry is smaller than the last."),
    ("large_recurrence", True, "Compute F_1000000 modulo 1000000007 where F_0=2, F_1=7, and F_n=5F_(n-1)-2F_(n-2)."),
    ("definition", False, "Explain what a bipartite graph is."),
    ("simple_arithmetic", False, "Compute 7 times 8."),
    ("linear_equation", False, "Solve 2x+3=11."),
    ("short_proof", False, "Prove that the square of every odd integer is odd."),
]


def main() -> int:
    config = load_agent_config()
    configure_request_controller(max_concurrency=1)
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=config.intern_timeout_seconds,
        max_retries=config.intern_max_retries,
        timeout_retries=config.intern_timeout_retries,
    )
    variants = {
        "clean_reasoner": REASONER_SYSTEM_PROMPT,
        "old_compute_text": f"{REASONER_SYSTEM_PROMPT}\n\n{OLD_COMPUTE_APPENDIX}",
    }
    records = []
    original_prompt = reason_module.REASONER_SYSTEM_PROMPT
    try:
        for case_id, should_call, problem in CASES:
            for variant, system_prompt in variants.items():
                reason_module.REASONER_SYSTEM_PROMPT = system_prompt
                started = time.monotonic()
                error = ""
                called = False
                arguments = {}
                content = ""
                finish_reason = ""
                try:
                    response, content, metadata = ReasonerAgent(client, config).reason(
                        problem,
                        {
                            "used_reasoning_rounds": 1,
                            "reasoning_messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": problem},
                                {
                                    "role": "assistant",
                                    "content": "The problem statement and requested answer are understood. Continue with the highest-value next step.",
                                },
                            ],
                        },
                    )
                    pending = list(metadata.get("pending_tool_calls") or [])
                    called = int(metadata.get("tool_call_count") or 0) > 0
                    arguments = dict(pending[0].get("arguments") or {}) if pending else {}
                    finish_reason = str(response.finish_reason or "")
                except Exception as exc:  # noqa: BLE001
                    error = f"{type(exc).__name__}: {exc}"
                complete = bool(
                    called
                    and all(str(arguments.get(field) or "").strip() for field in ("problem", "task", "output_spec", "constraints"))
                )
                record = {
                    "case_id": case_id,
                    "variant": variant,
                    "should_call": should_call,
                    "called": called,
                    "correct": called == should_call,
                    "complete_request": complete,
                    "finish_reason": finish_reason,
                    "elapsed_seconds": round(time.monotonic() - started, 3),
                    "arguments": arguments,
                    "content": content,
                    "error": error,
                }
                records.append(record)
                print(json.dumps(record, ensure_ascii=False), flush=True)
    finally:
        reason_module.REASONER_SYSTEM_PROMPT = original_prompt

    for variant in variants:
        subset = [item for item in records if item["variant"] == variant and not item["error"]]
        positives = [item for item in subset if item["should_call"]]
        negatives = [item for item in subset if not item["should_call"]]
        calls = [item for item in subset if item["called"]]
        summary = {
            "variant": variant,
            "valid": len(subset),
            "recall": sum(item["called"] for item in positives) / len(positives),
            "avoidance": sum(not item["called"] for item in negatives) / len(negatives),
            "accuracy": sum(item["correct"] for item in subset) / len(subset),
            "complete_request_rate": (
                sum(item["complete_request"] for item in calls) / len(calls)
                if calls else 0.0
            ),
        }
        print("SUMMARY " + json.dumps(summary, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
