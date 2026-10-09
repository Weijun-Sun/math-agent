"""Compare protected modeling/last-turn anchors with full history compression."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import re
import sys
import time
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient  # noqa: E402
from math_agent.agent_algorithms.agents.model_response import (  # noqa: E402
    normalize_model_response,
)
from math_agent.agent_algorithms.agents.thinking.history_compression import (  # noqa: E402
    HISTORY_COMPRESSION_SYSTEM_PROMPT,
    HistoryCompressionAgent,
    build_compressed_messages,
)
from math_agent.agent_algorithms.agents.thinking.reason_agent import (  # noqa: E402
    ReasonerAgent,
    _estimate_message_tokens,
)
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from math_agent.agent_algorithms.state import initial_solve_state  # noqa: E402
from math_agent.agent_algorithms.workflow import build_workflow  # noqa: E402


DEFAULT_CASES = (
    "AIME2025-I-13",
    "AIME2025-I-14",
    "AIME2025-I-15",
    "AIME2025-II-13",
)
SOURCE_THRESHOLD_TOKENS = 12000


def load_cases(case_ids: tuple[str, ...]) -> list[dict[str, Any]]:
    references: dict[str, dict[str, Any]] = {}
    answer_path = ROOT / "data" / "AIME2025_题目测试集_with_answers.jsonl"
    for line in answer_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line)
            references[str(item.get("idx") or "")] = item

    cases: list[dict[str, Any]] = []
    for case_id in case_ids:
        source_path = ROOT / "output" / "10.8-V2" / f"{case_id}.json"
        payload = json.loads(source_path.read_text(encoding="utf-8"))
        prefix: list[dict[str, Any]] = []
        assistant_count = 0
        reached_threshold = False
        for raw in payload.get("reasoning_messages", []):
            message = deepcopy(raw)
            prefix.append(message)
            if message.get("role") == "assistant":
                if message.get("tool_calls"):
                    raise ValueError(f"{case_id}: source prefix contains a tool call")
                assistant_count += 1
                if (
                    assistant_count >= 4
                    and _estimate_message_tokens(prefix) >= SOURCE_THRESHOLD_TOKENS
                ):
                    reached_threshold = True
                    break
        roles = [str(message.get("role") or "") for message in prefix]
        if not reached_threshold:
            raise ValueError(
                f"{case_id}: history never reaches {SOURCE_THRESHOLD_TOKENS} tokens"
            )
        if roles[:3] != ["system", "user", "assistant"]:
            raise ValueError(f"{case_id}: unusable prefix roles {roles}")
        reference = references[case_id]
        cases.append(
            {
                "id": case_id,
                "problem": str(reference.get("problem") or ""),
                "reference_answer": str(reference.get("reference_answer") or ""),
                "source_messages": prefix,
                "source_tokens": _estimate_message_tokens(prefix),
                "source_rounds": assistant_count,
            }
        )
    return cases


def request_full_compression(
    client: InternChatClient,
    config: Any,
    messages: list[dict[str, Any]],
) -> dict[str, Any]:
    body = json.dumps(
        {"message_history": [dict(item) for item in messages[2:]]},
        ensure_ascii=False,
    )
    started = time.perf_counter()
    response = normalize_model_response(
        client.chat(
            messages=[
                {"role": "system", "content": HISTORY_COMPRESSION_SYSTEM_PROMPT},
                {"role": "user", "content": body},
            ],
            temperature=float(config.history_compression_temperature),
            max_tokens=int(config.history_compression_max_tokens),
            thinking_mode=bool(config.history_compression_thinking_mode),
            request_label="ablation_compress_all",
        )
    )
    return {
        "content": str(response.content or "").strip(),
        "finish_reason": str(response.finish_reason or "stop").lower(),
        "usage": dict(response.usage or {}),
        "elapsed_seconds": round(time.perf_counter() - started, 3),
    }


def compress_case(
    client: InternChatClient,
    config: Any,
    case: dict[str, Any],
    arm: str,
) -> dict[str, Any]:
    source = [dict(item) for item in case["source_messages"]]
    started = time.perf_counter()
    if arm == "retain_anchors":
        response = HistoryCompressionAgent(client, config).compress(source)
        compressed = build_compressed_messages(source, response["content"])
        elapsed = round(time.perf_counter() - started, 3)
    elif arm == "compress_all":
        response = request_full_compression(client, config, source)
        compressed = [
            dict(source[0]),
            dict(source[1]),
            {"role": "assistant", "content": response["content"]},
        ]
        elapsed = float(response["elapsed_seconds"])
    else:
        raise ValueError(f"unknown arm: {arm}")
    if not response["content"] or response["finish_reason"] in {"length", "token_limit"}:
        raise RuntimeError(f"{case['id']} {arm}: compression failed: {response['finish_reason']}")
    return {
        "case": case["id"],
        "arm": arm,
        "messages": compressed,
        "roles": [item["role"] for item in compressed],
        "summary": response["content"],
        "summary_chars": len(response["content"]),
        "source_tokens": int(case["source_tokens"]),
        "compressed_tokens": _estimate_message_tokens(compressed),
        "compression_finish_reason": response["finish_reason"],
        "compression_usage": response.get("usage", {}),
        "compression_elapsed_seconds": elapsed,
    }


def continue_case(
    client: InternChatClient,
    config: Any,
    case: dict[str, Any],
    compressed: dict[str, Any],
) -> dict[str, Any]:
    solve_state = {
        "used_reasoning_rounds": int(case["source_rounds"]),
        "reasoning_messages": deepcopy(compressed["messages"]),
        "macro_state": {},
        "latest_coverage_check": {},
        "reasoner_empty_response_streak": 0,
        "reasoner_tool_route_recovery_pending": False,
        "reasoner_tool_route_recovery_attempts": 0,
        "compute_request_repair_exhausted": False,
        "stagnation_recovery_requested": False,
        "reasoning_repeat_count": 0,
    }
    started = time.perf_counter()
    response, output, metadata = ReasonerAgent(client, config).reason(
        case["problem"],
        solve_state,
    )
    elapsed = round(time.perf_counter() - started, 3)
    pending = [dict(item) for item in metadata.get("pending_tool_calls", [])]
    candidate = extract_answer(output)
    reference = str(case["reference_answer"])
    return {
        **{key: value for key, value in compressed.items() if key != "messages"},
        "continuation": output,
        "continuation_chars": len(output),
        "continuation_finish_reason": str(response.finish_reason or ""),
        "continuation_usage": dict(response.usage or {}),
        "continuation_elapsed_seconds": elapsed,
        "tool_call_count": len(pending),
        "tool_calls": pending,
        "candidate_answer": candidate,
        "reference_answer": reference,
        "candidate_correct": bool(candidate and candidate == reference),
        "response_empty": bool(metadata.get("response_empty")),
        "restart_markers": restart_markers(output),
        "continuation_sha1": hashlib.sha1(output.encode("utf-8", "ignore")).hexdigest()[:12],
    }


def extract_answer(text: str) -> str:
    patterns = (
        r"<answer>\s*([^<]+?)\s*</answer>",
        r"\\boxed\{([^{}]+)\}",
        r"(?:final answer|answer is)\s*[:=]?\s*([0-9]+)",
    )
    for pattern in patterns:
        matches = re.findall(pattern, str(text or ""), re.IGNORECASE)
        if matches:
            return str(matches[-1]).strip()
    return ""


def restart_markers(text: str) -> list[str]:
    lowered = str(text or "").lower()
    markers = (
        "start over",
        "from scratch",
        "restate the problem",
        "let me understand",
        "重新开始",
        "重新理解题意",
    )
    return [marker for marker in markers if marker in lowered]


def save(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "output" / "history_modeling_anchor_ablation_20261008",
    )
    parser.add_argument("--cases", nargs="+", default=list(DEFAULT_CASES))
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--workflow-only", action="store_true")
    args = parser.parse_args()

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    cases = load_cases(tuple(args.cases))
    config = replace(load_agent_config())
    config.reasoner_temperature = 0.1
    if args.workflow_only:
        run_saved_workflows(
            output=output,
            cases=cases,
            config=config,
            workers=max(1, int(args.workers)),
        )
        return
    report: dict[str, Any] = {
        "experiment": "history_modeling_anchor_ablation",
        "source": (
            "first safe assistant boundary at or above 12000 estimated tokens "
            "from output/10.8-V2"
        ),
        "arms": {
            "retain_anchors": "system, user, raw modeling, middle summary, raw latest turn",
            "compress_all": "system, user, one summary of all assistant turns",
        },
        "cases": [
            {
                "id": case["id"],
                "reference_answer": case["reference_answer"],
                "source_tokens": case["source_tokens"],
                "source_rounds": case["source_rounds"],
            }
            for case in cases
        ],
        "dry_run": bool(args.dry_run),
        "results": [],
    }
    save(output / "report.json", report)
    if args.dry_run:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=max(
            float(config.intern_timeout_seconds),
            float(config.history_compression_timeout_seconds),
        ),
        max_retries=0,
        timeout_retries=0,
    )
    compressed_rows: list[tuple[dict[str, Any], dict[str, Any]]] = []
    try:
        jobs = []
        with ThreadPoolExecutor(max_workers=max(1, int(args.workers))) as executor:
            for case in cases:
                for arm in ("retain_anchors", "compress_all"):
                    jobs.append(
                        executor.submit(compress_case, client, config, case, arm)
                    )
            case_map = {case["id"]: case for case in cases}
            for future in as_completed(jobs):
                compressed = future.result()
                case = case_map[compressed["case"]]
                compressed_rows.append((case, compressed))
                folder = output / case["id"] / compressed["arm"]
                save(folder / "compressed_context.json", compressed)
                print(
                    json.dumps(
                        {
                            "event": "compression_completed",
                            "case": case["id"],
                            "arm": compressed["arm"],
                            "compressed_tokens": compressed["compressed_tokens"],
                        },
                        ensure_ascii=False,
                    ),
                    flush=True,
                )

        continuation_jobs = []
        with ThreadPoolExecutor(max_workers=max(1, int(args.workers))) as executor:
            for case, compressed in compressed_rows:
                continuation_jobs.append(
                    executor.submit(continue_case, client, config, case, compressed)
                )
            for future in as_completed(continuation_jobs):
                row = future.result()
                report["results"].append(row)
                folder = output / row["case"] / row["arm"]
                save(folder / "result.json", row)
                (folder / "continuation.txt").write_text(
                    row["continuation"], encoding="utf-8"
                )
                save(output / "report.json", report)
                print(
                    json.dumps(
                        {
                            "event": "continuation_completed",
                            "case": row["case"],
                            "arm": row["arm"],
                            "finish_reason": row["continuation_finish_reason"],
                            "tool_calls": row["tool_call_count"],
                            "candidate": row["candidate_answer"],
                        },
                        ensure_ascii=False,
                    ),
                    flush=True,
                )
    finally:
        client.client.close()

    report["results"].sort(key=lambda item: (item["case"], item["arm"]))
    report["summary"] = summarize(report["results"])
    save(output / "report.json", report)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for arm in ("retain_anchors", "compress_all"):
        selected = [row for row in rows if row["arm"] == arm]
        summary[arm] = {
            "samples": len(selected),
            "mean_context_tokens": round(
                sum(row["compressed_tokens"] for row in selected) / max(1, len(selected)),
                1,
            ),
            "mean_compression_seconds": round(
                sum(row["compression_elapsed_seconds"] for row in selected)
                / max(1, len(selected)),
                3,
            ),
            "mean_continuation_seconds": round(
                sum(row["continuation_elapsed_seconds"] for row in selected)
                / max(1, len(selected)),
                3,
            ),
            "tool_call_rate": round(
                sum(row["tool_call_count"] > 0 for row in selected)
                / max(1, len(selected)),
                3,
            ),
            "answer_rate": round(
                sum(bool(row["candidate_answer"]) for row in selected)
                / max(1, len(selected)),
                3,
            ),
            "correct_answer_rate": round(
                sum(bool(row["candidate_correct"]) for row in selected)
                / max(1, len(selected)),
                3,
            ),
            "empty_count": sum(bool(row["response_empty"]) for row in selected),
            "length_count": sum(
                row["continuation_finish_reason"] in {"length", "token_limit"}
                for row in selected
            ),
            "restart_marker_count": sum(bool(row["restart_markers"]) for row in selected),
        }
    return summary


def run_saved_workflows(
    *,
    output: Path,
    cases: list[dict[str, Any]],
    config: Any,
    workers: int,
) -> None:
    """Continue saved A/B contexts through the real production graph."""

    config.history_compression_enabled = False
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=float(config.intern_timeout_seconds),
        max_retries=0,
        timeout_retries=0,
    )
    rows: list[dict[str, Any]] = []
    jobs = []
    try:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            for case in cases:
                for arm in ("retain_anchors", "compress_all"):
                    context_path = output / case["id"] / arm / "compressed_context.json"
                    context = json.loads(context_path.read_text(encoding="utf-8"))
                    jobs.append(
                        executor.submit(
                            run_one_saved_workflow,
                            client,
                            config,
                            case,
                            arm,
                            context,
                        )
                    )
            for future in as_completed(jobs):
                row, final_state = future.result()
                rows.append(row)
                folder = output / row["case"] / row["arm"]
                save(folder / "workflow_result.json", row)
                save(folder / "workflow_final_state.json", final_state)
                print(
                    json.dumps(
                        {
                            "event": "workflow_completed",
                            "case": row["case"],
                            "arm": row["arm"],
                            "final_response": row["final_response"],
                            "correct": row["correct"],
                            "additional_rounds": row["additional_rounds"],
                            "tool_calls": row["tool_calls"],
                        },
                        ensure_ascii=False,
                    ),
                    flush=True,
                )
    finally:
        client.client.close()

    existing_rows: dict[tuple[str, str], dict[str, Any]] = {}
    for path in output.glob("*/*/workflow_result.json"):
        try:
            item = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        key = (str(item.get("case") or ""), str(item.get("arm") or ""))
        if all(key):
            existing_rows[key] = item
    for item in rows:
        existing_rows[(item["case"], item["arm"])] = item
    rows = sorted(existing_rows.values(), key=lambda item: (item["case"], item["arm"]))
    report = {
        "experiment": "history_modeling_anchor_full_workflow_ablation",
        "history_compression_disabled_after_seed": True,
        "results": rows,
        "summary": {},
    }
    for arm in ("retain_anchors", "compress_all"):
        selected = [row for row in rows if row["arm"] == arm]
        report["summary"][arm] = {
            "samples": len(selected),
            "correct": sum(bool(row["correct"]) for row in selected),
            "mean_additional_rounds": round(
                sum(row["additional_rounds"] for row in selected)
                / max(1, len(selected)),
                2,
            ),
            "tool_calls": sum(row["tool_calls"] for row in selected),
            "tool_successes": sum(row["tool_successes"] for row in selected),
            "mean_elapsed_seconds": round(
                sum(row["elapsed_seconds"] for row in selected)
                / max(1, len(selected)),
                3,
            ),
        }
    save(output / "workflow_report.json", report)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))


def run_one_saved_workflow(
    client: InternChatClient,
    config: Any,
    case: dict[str, Any],
    arm: str,
    context: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    now = time.monotonic()
    runtime = {
        "module_switches": {
            "reasoning": True,
            "answer_formatter": True,
            "compute_agent": True,
            "macro_control": True,
            "coverage_check": True,
            "history_compression": False,
        }
    }
    solve_state = initial_solve_state(runtime, session_id=f"ablation-{case['id']}-{arm}")
    solve_state.update(
        {
            "problem": case["problem"],
            "reasoning_messages": deepcopy(context["messages"]),
            "reasoning_context_tokens": int(context["compressed_tokens"]),
            "problem_modeling": str(case["source_messages"][2].get("content") or ""),
            "used_reasoning_rounds": int(case["source_rounds"]),
            "reasoning_started_at": now,
            "reasoning_deadline_seconds": 420.0,
            "answer_finalization_deadline_seconds": 420.0,
            "reasoning_deadline_at": now + 420.0,
        }
    )
    state = {
        "problem": case["problem"],
        "metadata": {"idx": case["id"], "arm": arm},
        "session_id": solve_state["session_id"],
        "solve_state": solve_state,
        "event_log": [],
    }
    started = time.perf_counter()
    final_state = build_workflow(SimpleNamespace(client=client, config=config)).invoke(
        state,
        config={"recursion_limit": int(config.graph_recursion_limit)},
    )
    elapsed = round(time.perf_counter() - started, 3)
    final_solve = final_state.get("solve_state", {})
    final_response = str(final_state.get("final_response") or "").strip()
    reference = str(case["reference_answer"])
    events = [
        str(item.get("event_type") or "")
        for item in final_state.get("event_log", [])
        if isinstance(item, dict)
    ]
    row = {
        "case": case["id"],
        "arm": arm,
        "reference_answer": reference,
        "final_response": final_response,
        "correct": final_response == reference,
        "source_rounds": int(case["source_rounds"]),
        "final_rounds": int(final_solve.get("used_reasoning_rounds", 0) or 0),
        "additional_rounds": max(
            0,
            int(final_solve.get("used_reasoning_rounds", 0) or 0)
            - int(case["source_rounds"]),
        ),
        "tool_calls": int(final_solve.get("compute_call_requested_count", 0) or 0),
        "tool_successes": int(final_solve.get("compute_call_success_count", 0) or 0),
        "coverage_status": str(final_solve.get("coverage_status") or ""),
        "answer_mode": str(final_solve.get("answer_mode") or ""),
        "best_effort_reason": str(final_solve.get("best_effort_reason") or ""),
        "elapsed_seconds": elapsed,
        "event_types": events,
    }
    return row, final_state


if __name__ == "__main__":
    main()
