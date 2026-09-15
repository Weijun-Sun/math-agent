"""Run a controlled ten-problem SolutionDraftAgent mode comparison.

The input reasoning and previous draft come from existing real solving logs.
Only SolutionDraftAgent.thinking_mode changes between the two arms.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.agent_algorithms.config import load_agent_config
from math_agent.agent_algorithms.agents.thinking.solving_state_maintainer.solution_draft_agent import (
    run_solution_draft,
)


DEFAULT_DATASET = ROOT / "data" / "错题库按比例抽取的112道题做消融看组间效果.jsonl"
DEFAULT_LOG_DIR = ROOT / "output" / "eval_112-V2"
DEFAULT_OUTPUT = ROOT / "experiment" / "solution_draft_mode_ab_results.jsonl"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            value = json.loads(line)
            if isinstance(value, dict):
                rows.append(value)
    return rows


def read_events(path: Path) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    if not path.exists():
        return events
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                events.append(value)
    return events


def event_payload(event: dict[str, Any]) -> dict[str, Any]:
    value = event.get("content")
    if not isinstance(value, dict):
        return {}
    nested = value.get("content")
    return nested if isinstance(nested, dict) else value


def fixed_inputs(log_path: Path) -> tuple[str, str, dict[str, Any]]:
    events = read_events(log_path)
    reason_events = [
        event
        for event in events
        if event.get("event_type") == "reason_round_completed"
    ]
    if not reason_events:
        raise RuntimeError(f"no reason_round_completed event: {log_path}")
    reason_payload = event_payload(reason_events[-1])
    latest_reasoning = str(
        reason_payload.get("clean_prefix")
        or reason_payload.get("llm_response")
        or ""
    ).strip()
    if not latest_reasoning:
        raise RuntimeError(f"empty latest reasoning: {log_path}")

    last_reason_position = max(
        index
        for index, event in enumerate(events)
        if event.get("event_type") == "reason_round_completed"
    )
    prior_drafts = [
        event
        for index, event in enumerate(events[:last_reason_position])
        if event.get("event_type") == "solution_draft_updated"
    ]
    previous_draft = ""
    if prior_drafts:
        previous_draft = str(
            event_payload(prior_drafts[-1]).get("solution_draft") or ""
        ).strip()
    metadata = {
        "source_log": str(log_path.relative_to(ROOT)),
        "reason_round": reason_payload.get("round"),
        "reason_finish_reason": reason_payload.get("finish_reason", ""),
        "reason_clean_prefix_chars": len(latest_reasoning),
    }
    return previous_draft, latest_reasoning, metadata


def overlap_ratio(previous: str, current: str) -> float:
    if not previous or not current:
        return 0.0
    return round(SequenceMatcher(None, previous, current).ratio(), 4)


def has_math_content(text: str) -> bool:
    return bool(re.search(r"(\\frac|\\sum|\\prod|\\le|\\ge|=|\\(|\\)|\d)", text))


def has_process_leak(text: str) -> bool:
    lowered = text.lower()
    terms = (
        "solution_draft",
        "quick_review",
        "next_action",
        "reasoner",
        "progressagent",
        "strategyagent",
        "workflow",
        "coverage",
        "round 1",
        "round 2",
    )
    return any(term in lowered for term in terms)


def run_arm(
    *,
    client: InternChatClient,
    problem: str,
    previous_draft: str,
    latest_reasoning: str,
    case_id: str,
    thinking_mode: bool,
    max_tokens: int,
) -> dict[str, Any]:
    started = time.perf_counter()
    result = run_solution_draft(
        {"case_id": case_id, "gold": {}},
        {
            "problem": problem,
            "previous_solution_draft": previous_draft,
            "latest_reasoning": latest_reasoning,
        },
        client=client,
        live=True,
        max_tokens=max_tokens,
        temperature=0.1,
        thinking_mode=thinking_mode,
    )
    elapsed = round(time.perf_counter() - started, 3)
    draft = str(result.get("solution_draft") or "").strip()
    return {
        "mode": "thinking" if thinking_mode else "fast",
        "elapsed_seconds": elapsed,
        "agent_elapsed_seconds": result.get("elapsed_seconds"),
        "finish_reason": result.get("finish_reason", ""),
        "parse_error": result.get("parse_error", ""),
        "parse_ok": not bool(result.get("parse_error")) and bool(draft),
        "changed": bool(result.get("changed")),
        "draft_chars": len(draft),
        "draft_tokens": result.get("output_tokens", 0),
        "draft_overlap_with_previous": overlap_ratio(previous_draft, draft),
        "has_math": has_math_content(draft),
        "process_leak": has_process_leak(draft),
        "draft_start": draft[:500],
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for mode in ("fast", "thinking"):
        arm_rows = [row[mode] for row in rows]
        elapsed = [float(item["elapsed_seconds"]) for item in arm_rows]
        summary[mode] = {
            "count": len(arm_rows),
            "parse_ok": sum(bool(item["parse_ok"]) for item in arm_rows),
            "math_content": sum(bool(item["has_math"]) for item in arm_rows),
            "process_leak": sum(bool(item["process_leak"]) for item in arm_rows),
            "mean_seconds": round(sum(elapsed) / len(elapsed), 3) if elapsed else 0.0,
            "median_seconds": round(sorted(elapsed)[len(elapsed) // 2], 3)
            if elapsed
            else 0.0,
            "total_seconds": round(sum(elapsed), 3),
            "mean_draft_chars": round(
                sum(float(item["draft_chars"]) for item in arm_rows) / len(arm_rows),
                1,
            )
            if arm_rows
            else 0.0,
            "mean_overlap_with_previous": round(
                sum(float(item["draft_overlap_with_previous"]) for item in arm_rows)
                / len(arm_rows),
                4,
            )
            if arm_rows
            else 0.0,
        }
    summary["thinking_minus_fast_seconds"] = round(
        summary["thinking"]["mean_seconds"] - summary["fast"]["mean_seconds"],
        3,
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--log-dir", type=Path, default=DEFAULT_LOG_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--max-tokens", type=int, default=4096)
    args = parser.parse_args()

    dataset = load_jsonl(args.dataset)[: max(1, args.count)]
    config = load_agent_config()
    callback_events: list[dict[str, Any]] = []

    def callback(event_type: str, content: dict[str, Any]) -> None:
        callback_events.append({"event_type": event_type, "content": content})

    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=config.intern_timeout_seconds,
        max_retries=config.intern_max_retries,
        event_callback=callback,
    )

    rows: list[dict[str, Any]] = []
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        for position, item in enumerate(dataset):
            case_id = str(item.get("idx") or position)
            log_path = args.log_dir / f"{position}.events.jsonl"
            previous_draft, latest_reasoning, source_meta = fixed_inputs(log_path)
            row = {
                "position": position,
                "idx": case_id,
                "source": item.get("source", ""),
                "problem_chars": len(str(item.get("problem") or "")),
                **source_meta,
            }
            for thinking_mode, mode_name in ((False, "fast"), (True, "thinking")):
                print(
                    f"[{position + 1}/{len(dataset)}] {case_id} {mode_name} ...",
                    flush=True,
                )
                row[mode_name] = run_arm(
                    client=client,
                    problem=str(item.get("problem") or ""),
                    previous_draft=previous_draft,
                    latest_reasoning=latest_reasoning,
                    case_id=f"{case_id}_{mode_name}",
                    thinking_mode=thinking_mode,
                    max_tokens=args.max_tokens,
                )
                print(
                    f"  {row[mode_name]['elapsed_seconds']}s, "
                    f"parse_ok={row[mode_name]['parse_ok']}, "
                    f"chars={row[mode_name]['draft_chars']}",
                    flush=True,
                )
            rows.append(row)
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.flush()

    summary = summarize(rows)
    with args.output.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"summary": summary}, ensure_ascii=False) + "\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
