"""Measure Intern's own ComputeAgent routing decisions on representative tasks."""

from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path
import sys
import time
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import (  # noqa: E402
    InternChatClient,
    classify_error,
    configure_request_controller,
)
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.compute_agent import (  # noqa: E402
    ComputeAgentTool,
)
from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (  # noqa: E402
    REASONER_SYSTEM_PROMPT,
)
from math_agent.agent_algorithms.agents.thinking.reason_agent import (  # noqa: E402
    ReasonerAgent,
)


INPUT_PATH = Path(r"E:\挑战杯实验\problems_new.jsonl")
OUTPUT_DIR = PROJECT_ROOT / "output" / "representative-routing-20260924"

# Labels describe whether the selected problem contains an explicit, material,
# finite computation suitable for code. They never affect the model request.
CASES = {
    # Strict positives: the full finite computation is still a material,
    # unresolved obligation.  These labels are independent of any answer.
    0: (True, "exact Hamiltonian-path enumeration on a 60-vertex graph"),
    18: (True, "exact count of bounded digit strings with a divisibility constraint"),
    23: (True, "finite game DP over a length-2020 strip"),
    32: (True, "finite winning-state search for the least N beyond 400"),
    59: (True, "exact count over the finite permutation process after four rounds"),
    60: (True, "exact coefficients from a finite polynomial recurrence through n=15"),
    80: (True, "finite recursive search for the largest distinct-digit object"),
    84: (True, "finite digit-sum search for the first exact stopping point"),
    # Strict negatives: a proof, a short deterministic calculation, or a
    # knowledge-point distinction should not be inflated into a code task.
    1: (False, "extremal inequality proof; no finite search is the obligation"),
    6: (False, "functional-equation classification proof"),
    25: (False, "tiling invariant and construction proof; no bounded search is required"),
    42: (False, "adversarial strategy and extremal proof"),
    62: (False, "direct geometry/trigonometry derivation"),
    73: (False, "unbounded Diophantine parameterization proof"),
    86: (False, "field-theory structure distinction"),
    88: (False, "Lebesgue-integrability concept distinction"),
    89: (False, "direct normal approximation using the supplied table"),
    95: (True, "mechanical Lempel-Ziv parsing and exact bit-string construction"),
    103: (False, "time-series definition distinction"),
    107: (False, "unknown functional form and regression-method distinction"),
    108: (False, "heteroskedasticity concept distinction"),
}


def load_problems() -> dict[int, str]:
    problems: dict[int, str] = {}
    with INPUT_PATH.open("r", encoding="utf-8-sig") as handle:
        for line in handle:
            if not line.strip():
                continue
            item = json.loads(line)
            idx = int(item["idx"])
            if idx in CASES:
                problems[idx] = str(item["problem"])
    missing = sorted(set(CASES) - set(problems))
    if missing:
        raise RuntimeError(f"missing representative problems: {missing}")
    return problems


def fake_compute_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
    """Acknowledge the request without supplying any mathematical answer."""

    del self
    return {
        "status": "success",
        "result": "ROUTING_EVAL_ACK: a concrete finite request was received; no answer was executed.",
        "stdout": "",
        "stderr": "",
        "returncode": 0,
        "validation_summary": "Routing-only evaluation acknowledgement.",
        "received_task": str(request.get("task") or ""),
    }


def _write_api_event(
    output_dir: Path,
    active_case: dict[str, Any],
    event_type: str,
    content: dict[str, Any],
) -> None:
    """Persist provider diagnostics so transport failures stay measurable."""

    event = {
        "idx": active_case.get("idx"),
        "event_type": str(event_type or ""),
        "content": dict(content or {}),
        "timestamp": time.time(),
    }
    with (output_dir / "api.events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    result_path = OUTPUT_DIR / "results.jsonl"
    summary_path = OUTPUT_DIR / "summary.json"
    result_path.unlink(missing_ok=True)
    summary_path.unlink(missing_ok=True)
    (OUTPUT_DIR / "api.events.jsonl").unlink(missing_ok=True)

    config = replace(
        load_agent_config(),
        max_compute_agent_calls_per_turn=1,
        reasoner_max_tokens=4096,
        intern_timeout_seconds=180.0,
        reasoner_thinking_mode=(
            os.environ.get("ROUTING_EVAL_THINKING_MODE", "true").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
        reasoner_tool_first_thinking_mode=(
            os.environ.get("ROUTING_EVAL_TOOL_FIRST_THINKING_MODE", "false").strip().lower()
            in {"1", "true", "yes", "on"}
        ),
    )
    configure_request_controller(
        max_concurrency=1,
        breaker_threshold=config.intern_rate_limit_breaker,
        base_delay=config.intern_rate_limit_base_delay,
    )
    selected_case_id = {"idx": None}
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=config.intern_timeout_seconds,
        max_retries=config.intern_max_retries,
        event_callback=lambda event_type, content: _write_api_event(
            OUTPUT_DIR, selected_case_id, event_type, content
        ),
    )
    reasoner = ReasonerAgent(client, config)
    problems = load_problems()
    records: list[dict[str, Any]] = []
    requested = {
        int(value.strip())
        for value in os.environ.get("ROUTING_EVAL_ONLY", "").split(",")
        if value.strip()
    }
    selected_cases = [
        (idx, label)
        for idx, label in CASES.items()
        if not requested or idx in requested
    ]
    original_execute = ComputeAgentTool.execute
    ComputeAgentTool.execute = fake_compute_execute
    try:
        for position, (idx, (should_call, label_reason)) in enumerate(selected_cases, start=1):
            selected_case_id["idx"] = idx
            print(f"[{position}/{len(selected_cases)}] START idx={idx}", flush=True)
            started = time.monotonic()
            error = ""
            metadata: dict[str, Any] = {}
            output = ""
            finish_reason = ""
            error_category = ""
            try:
                # Route from an actual first-turn modeling response.  A hand
                # written assistant placeholder can make this benchmark
                # measure the fixture instead of the production conversation.
                _initial_response, _initial_output, initial_metadata = reasoner.reason(
                    problems[idx],
                    {"used_reasoning_rounds": 0, "reasoning_messages": []},
                )
                conversation = [
                    dict(item)
                    for item in list(initial_metadata.get("reasoning_messages") or [])
                    if isinstance(item, dict)
                ]
                if not conversation:
                    raise RuntimeError("initial_reasoning_did_not_return_conversation")
                max_turns = max(
                    1,
                    int(os.environ.get("ROUTING_EVAL_MAX_TURNS", "3")),
                )
                for turn in range(max_turns):
                    response, output, metadata = reasoner.reason(
                        problems[idx],
                        {
                            "used_reasoning_rounds": 1 + turn,
                            "reasoning_messages": conversation,
                        },
                    )
                    finish_reason = str(response.finish_reason or "")
                    if int(metadata.get("tool_call_count") or 0) > 0:
                        break
                    next_messages = metadata.get("reasoning_messages")
                    if not isinstance(next_messages, list) or not next_messages:
                        break
                    conversation = [dict(item) for item in next_messages if isinstance(item, dict)]
            except Exception as exc:  # noqa: BLE001
                error = f"{type(exc).__name__}: {exc}"
                error_category = classify_error(exc)
            called = int(metadata.get("tool_call_count") or 0) > 0
            # An empty provider response is a routing miss, not an excluded
            # sample.  The requested recall is actual calls divided by all
            # labeled obligations; silently dropping empty outputs inflates
            # the metric and hides exactly the failure we need to fix.
            eligible = not bool(error)
            record = {
                "idx": idx,
                "should_call": should_call,
                "label_reason": label_reason,
                "called": called,
                "correct_decision": called == should_call,
                "tool_call_count": int(metadata.get("tool_call_count") or 0),
                "tool_arguments": [
                    item.get("arguments", {})
                    for item in list(metadata.get("tool_trace") or [])
                    if isinstance(item, dict)
                ],
                "finish_reason": finish_reason,
                "eligible_for_measurement": eligible,
                "error_category": error_category,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "error": error,
                "output": output,
            }
            records.append(record)
            with result_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            print(
                f"[{position}/{len(selected_cases)}] END idx={idx} "
                f"expected={should_call} called={called} "
                f"elapsed={record['elapsed_seconds']}s",
                flush=True,
            )
    finally:
        ComputeAgentTool.execute = original_execute

    valid = [item for item in records if item["eligible_for_measurement"]]
    positives = [item for item in valid if item["should_call"]]
    actual_calls = [item for item in valid if item["called"]]
    true_positives = [item for item in positives if item["called"]]
    true_negatives = [item for item in valid if not item["should_call"] and not item["called"]]
    summary = {
        "case_count": len(records),
        "valid_case_count": len(valid),
        "positive_count": len(positives),
        "negative_count": len(valid) - len(positives),
        "true_positive_count": len(true_positives),
        "false_positive_count": len(actual_calls) - len(true_positives),
        "true_negative_count": len(true_negatives),
        "false_negative_count": len(positives) - len(true_positives),
        "call_recall": len(true_positives) / len(positives) if positives else 0.0,
        "call_precision": len(true_positives) / len(actual_calls) if actual_calls else 0.0,
        "decision_accuracy": (
            sum(item["correct_decision"] for item in valid) / len(valid)
            if valid else 0.0
        ),
        "error_count": sum(bool(item["error"]) for item in records),
        "ineligible_count": sum(
            not item["eligible_for_measurement"] for item in records
        ),
        "error_categories": {
            category: sum(
                item["error_category"] == category for item in records
            )
            for category in sorted(
                {
                    item["error_category"]
                    for item in records
                    if item["error_category"]
                }
            )
        },
    }
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return 0 if summary["error_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
