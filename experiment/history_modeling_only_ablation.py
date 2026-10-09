"""Isolate compression of the first modeling turn; keep the latest turn in both arms."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from copy import deepcopy
import json
from pathlib import Path
import statistics
import sys
import time
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiment.initial_modeling_workflow_ablation import (  # noqa: E402
    LoggedClient,
    RunLog,
    normalized_answer,
    production_fingerprint,
    save,
)
from math_agent.agent_algorithms.agents.model_response import normalize_model_response  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.history_compression import (  # noqa: E402
    HISTORY_COMPRESSION_SYSTEM_PROMPT,
)
from math_agent.agent_algorithms.agents.thinking.macro_control import MacroControllerAgent  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.reason_agent import _estimate_message_tokens  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from math_agent.agent_algorithms.state import (  # noqa: E402
    initial_solve_state,
    reset_runtime_event_sink,
    set_runtime_event_sink,
)
from math_agent.agent_algorithms.workflow import build_workflow  # noqa: E402


ARMS = ("keep_modeling", "compress_modeling")
CASE_IDS = (
    "AIME2025-I-13", "AIME2025-I-14", "AIME2025-I-15",
    "AIME2025-II-13", "AIME2025-II-14", "AIME2025-II-15",
)


def load_checkpoints() -> tuple[list[dict], list[dict]]:
    cases = []
    skipped = []
    for case_id in CASE_IDS:
        path = ROOT / "output" / "10.8-V2" / f"{case_id}.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        prefix = []
        pending = set()
        rounds = 0
        for message in payload["reasoning_messages"]:
            prefix.append(deepcopy(message))
            if message["role"] == "assistant":
                rounds += 1
                pending.update(call["id"] for call in message.get("tool_calls", []))
            elif message["role"] == "tool":
                pending.discard(message.get("tool_call_id"))
            if (
                rounds >= 4 and message["role"] == "assistant"
                and message.get("content") and not message.get("tool_calls")
                and not pending and _estimate_message_tokens(prefix) >= 12000
            ):
                break
        else:
            skipped.append({"case": case_id, "reason": "no safe 12000-token checkpoint"})
            continue
        assert [m["role"] for m in prefix[:3]] == ["system", "user", "assistant"]
        cases.append({
            "id": case_id,
            "source_path": str(path.relative_to(ROOT)),
            "problem": prefix[1]["content"],
            "messages": prefix,
            "source_rounds": rounds,
            "source_tokens": _estimate_message_tokens(prefix),
            "problem_modeling": payload.get("problem_modeling", ""),
        })
    return cases, skipped


def load_recent_checkpoint() -> tuple[list[dict], list[dict]]:
    folder = ROOT / "output" / "initial_modeling_full_workflow_ablation_20261009" / "modeling_first" / "AIME2025-I-14"
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    requests = [json.loads(line) for line in (folder / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
    compression = [row for row in requests if row["request"]["request_label"] == "history_compression"]
    assert len(compression) == 1
    final_messages = result["reasoning_messages"]
    assert len(final_messages) == 5
    middle = json.loads(compression[0]["request"]["messages"][1]["content"])["message_history"]
    original = [*deepcopy(final_messages[:3]), *middle, deepcopy(final_messages[-1])]
    assert _estimate_message_tokens(original) >= 12000
    return [{
        "id": "AIME2025-I-14", "source_path": str(folder.relative_to(ROOT)),
        "problem": original[1]["content"], "messages": original,
        "source_rounds": result["rounds"], "source_tokens": _estimate_message_tokens(original),
        "problem_modeling": result["problem_modeling"],
        "macro_state": deepcopy(result["macro_state"]),
    }], []


def build_arm_messages(source: list[dict], summary: str, arm: str) -> list[dict]:
    if arm == "keep_modeling":
        result = [*deepcopy(source[:3]), {"role": "assistant", "content": summary}, deepcopy(source[-1])]
    elif arm == "compress_modeling":
        result = [*deepcopy(source[:2]), {"role": "assistant", "content": summary}, deepcopy(source[-1])]
    else:
        raise ValueError(arm)
    assert result[:2] == source[:2]
    assert result[-1] == source[-1]
    assert not any(m.get("tool_calls") or m["role"] == "tool" for m in result)
    return result


def prepare_state(case: dict, output: Path) -> dict:
    folder = output / "checkpoints" / case["id"]
    if "macro_state" in case:
        save(folder / "checkpoint.json", case)
        return case
    log = RunLog(folder, case["id"], "shared_state")
    config = load_agent_config()
    assert config.macro_controller_thinking_mode is False
    client = LoggedClient(config, log)
    try:
        with client.isolated_request_scope(
            deadline=time.monotonic() + config.macro_controller_timeout_seconds,
            timeout_seconds=config.macro_controller_timeout_seconds,
        ):
            macro = MacroControllerAgent(client, config).update(
                previous_state={}, recent_evidence=case["messages"][-1]["content"],
            )
        prepared = {**case, "macro_state": macro}
        save(folder / "checkpoint.json", prepared)
        print(json.dumps({"event": "shared_state_prepared", "case": case["id"]}), flush=True)
        return prepared
    finally:
        client.client.close()


def run_arm(case: dict, arm: str, output: Path, additional_rounds: int, budget: float) -> dict:
    folder = output / arm / case["id"]
    log = RunLog(folder, case["id"], arm)
    config = load_agent_config()
    assert config.macro_controller_thinking_mode is False
    # Identical fresh continuation windows let late checkpoints receive the
    # same number of new turns. The production files and first-turn policy stay intact.
    config.reasoner_max_external_rounds = case["source_rounds"] + additional_rounds
    config.history_compression_enabled = False
    client = LoggedClient(config, log)
    sink = set_runtime_event_sink(log.event)
    print(json.dumps({"event": "arm_started", "case": case["id"], "arm": arm}), flush=True)
    started = time.monotonic()
    try:
        source = case["messages"]
        first = 3 if arm == "keep_modeling" else 2
        with client.isolated_request_scope(
            deadline=time.monotonic() + config.history_compression_timeout_seconds,
            timeout_seconds=config.history_compression_timeout_seconds,
        ):
            response = normalize_model_response(client.chat(
                messages=[
                    {"role": "system", "content": HISTORY_COMPRESSION_SYSTEM_PROMPT},
                    {"role": "user", "content": json.dumps(
                        {"message_history": source[first:-1]}, ensure_ascii=False,
                    )},
                ],
                temperature=config.history_compression_temperature,
                max_tokens=config.history_compression_max_tokens,
                thinking_mode=config.history_compression_thinking_mode,
                request_label="history_compression",
            ))
        summary = str(response.content or "").strip()
        if not summary or response.finish_reason in {"length", "token_limit"}:
            raise ValueError(f"compression failed: {response.finish_reason}")
        messages = build_arm_messages(source, summary, arm)
        compressed_tokens = _estimate_message_tokens(messages)
        if compressed_tokens >= case["source_tokens"]:
            raise ValueError("compression did not reduce context")
        compression_seconds = round(time.monotonic() - started, 3)
        save(folder / "compressed_context.json", {
            "messages": messages, "summary": summary, "tokens": compressed_tokens,
            "compression_seconds": compression_seconds,
            "finish_reason": response.finish_reason, "usage": dict(response.usage or {}),
        })

        now = time.monotonic()
        solve = initial_solve_state({"module_switches": {"history_compression": False}},
                                    session_id=f"modeling-history-{case['id']}-{arm}")
        solve.update({
            "problem": case["problem"], "problem_modeling": case["problem_modeling"],
            "reasoning_messages": messages, "reasoning_context_tokens": compressed_tokens,
            "macro_state": deepcopy(case["macro_state"]),
            "used_reasoning_rounds": case["source_rounds"],
            "reasoning_started_at": now, "reasoning_deadline_at": now + budget,
            "reasoning_deadline_seconds": budget, "answer_finalization_deadline_seconds": budget,
        })
        state = {"problem": case["problem"], "metadata": {"idx": case["id"], "arm": arm},
                 "session_id": solve["session_id"], "solve_state": solve, "event_log": []}
        save(folder / "initial_state.json", state)
        final = build_workflow(SimpleNamespace(client=client, config=config)).invoke(
            state, config={"recursion_limit": config.graph_recursion_limit},
        )
        save(folder / "final_state.json", final)
        metrics = collect_metrics(case, arm, log, final, compressed_tokens, compression_seconds)
        save(folder / "metrics.json", metrics)
        save(folder / "request_summary.json", log.requests)
        return metrics
    except Exception as exc:
        row = {"case": case["id"], "arm": arm, "error": f"{type(exc).__name__}: {exc}",
               "elapsed_seconds": round(time.monotonic() - started, 3)}
        save(folder / "failure.json", row)
        return row
    finally:
        reset_runtime_event_sink(sink)
        client.client.close()


def collect_metrics(case: dict, arm: str, log: RunLog, final: dict, tokens: int, compression_seconds: float) -> dict:
    solve = final.get("solve_state") or {}
    requests = log.requests
    events = log.events
    reasoning = [r for r in requests if r["label"].startswith("reasoner_round_")]
    empty = [e for e in events if e["event_type"] == "reasoner_request_completed"
             and not e["content"].get("content_chars") and not e["content"].get("tool_call_count")]
    return {
        "case": case["id"], "arm": arm, "source_rounds": case["source_rounds"],
        "source_tokens": case["source_tokens"], "compressed_tokens": tokens,
        "compression_seconds": compression_seconds,
        "elapsed_seconds": round(time.monotonic() - log.started, 3),
        "reasoner_requests": len(reasoning),
        "additional_rounds": int(solve.get("used_reasoning_rounds") or 0) - case["source_rounds"],
        "tool_calls": int(solve.get("compute_call_requested_count") or 0),
        "tool_successes": int(solve.get("compute_call_success_count") or 0),
        "empty_responses": len(empty),
        "request_errors": sum(bool(r.get("error")) for r in requests),
        "rate_limits": sum(e["event_type"] == "request_rate_limited" for e in events),
        "repeat_events": [e for e in events if "stagnation" in e["event_type"] or "repeat" in e["event_type"]],
        "macro_updates": sum(e["event_type"] == "macro_control_updated" for e in events),
        "macro_failures": sum(e["event_type"] == "macro_control_failed" for e in events),
        "coverage": solve.get("latest_coverage_check") or {},
        "answer_mode": solve.get("answer_mode"), "best_effort_reason": solve.get("best_effort_reason"),
        "final_response": str(final.get("final_response") or "").strip(),
        "completion_tokens": sum(int(r.get("usage", {}).get("completion_tokens") or 0) for r in requests),
        "prompt_tokens": sum(int(r.get("usage", {}).get("prompt_tokens") or 0) for r in requests),
        "reasoner_finish_reasons": [r.get("finish_reason") for r in reasoning],
    }


def references() -> dict[str, str]:
    path = ROOT / "data" / "AIME2025_题目测试集_with_answers.jsonl"
    return {row["idx"]: str(row["reference_answer"])
            for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
            for row in [json.loads(line)]}


def update_report(report: dict, output: Path, gold: dict) -> None:
    for row in report["results"]:
        row["reference_answer"] = gold[row["case"]]
        row["correct"] = normalized_answer(row.get("final_response", "")) == normalized_answer(gold[row["case"]])
        folder = output / row["arm"] / row["case"]
        requests = [json.loads(line) for line in (folder / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
        first_request = next((r["request"] for r in requests
                              if r["request"]["request_label"].startswith("reasoner_round_")), None)
        checkpoint = json.loads((output / "checkpoints" / row["case"] / "checkpoint.json").read_text(encoding="utf-8"))
        if first_request is not None:
            row["input_integrity"] = {
                "original_problem_preserved": first_request["messages"][1] == checkpoint["messages"][1],
                "latest_raw_turn_preserved": first_request["messages"][-1] == checkpoint["messages"][-1],
                "shared_macro_state_preserved": first_request["state"] == checkpoint["macro_state"],
                "raw_modeling_preserved": first_request["messages"][2] == checkpoint["messages"][2],
                "reasoner_token_cap": first_request["max_tokens"],
                "first_tool_choice": first_request.get("tool_choice"),
            }
        events = [json.loads(line) for line in (folder / "events.jsonl").read_text(encoding="utf-8").splitlines()]
        row["degeneration_events"] = [
            {"label": event["content"]["request_label"],
             "repeat_fragment": event["content"]["response"]["repeat_fragment"],
             "repeat_count": event["content"]["response"]["repeat_count"]}
            for event in events
            if event["event_type"] == "request_finished"
            and str(event["content"].get("request_label", "")).startswith("reasoner_round_")
            and int(event["content"].get("response", {}).get("repeat_count") or 0) > 0
        ]
    report["summary"] = {}
    for arm in ARMS:
        rows = [r for r in report["results"] if r["arm"] == arm and not r.get("error")]
        if rows:
            report["summary"][arm] = {
                "completed_pairs": len(rows), "correct": sum(r["correct"] for r in rows),
                **{f"mean_{field}": round(statistics.mean(r[field] for r in rows), 2)
                   for field in ("compressed_tokens", "elapsed_seconds", "additional_rounds", "compression_seconds")},
                **{field: sum(r[field] for r in rows) for field in (
                    "tool_calls", "tool_successes", "empty_responses", "request_errors",
                    "macro_updates", "macro_failures", "completion_tokens", "prompt_tokens",
                )},
                "repeat_events": sum(len(r["repeat_events"]) for r in rows),
                "repeated_text_responses": sum(len(r["degeneration_events"]) for r in rows),
                "coverage_sufficient": sum(r["coverage"].get("coverage_status") == "sufficient" for r in rows),
                "fallback_answers": sum(r["answer_mode"] == "best_effort" for r in rows),
            }
    save(output / "report.json", report)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "output" / "history_modeling_only_ablation_20261009")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--additional-rounds", type=int, default=3)
    parser.add_argument("--budget", type=float, default=600.0)
    parser.add_argument("--cases", nargs="*")
    parser.add_argument("--source", choices=("legacy", "recent"), default="legacy")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if args.report_only:
        report = json.loads((output / "report.json").read_text(encoding="utf-8"))
        update_report(report, output, references())
        print(json.dumps(report["summary"], ensure_ascii=True, indent=2))
        return
    before = production_fingerprint()
    cases, skipped = load_recent_checkpoint() if args.source == "recent" else load_checkpoints()
    if args.cases:
        cases = [c for c in cases if c["id"] in args.cases]
    report = {
        "experiment": "modeling_only_history_compression",
        "arms": {"keep_modeling": "system,user,raw modeling,summary,raw latest",
                 "compress_modeling": "system,user,summary including modeling,raw latest"},
        "state_extraction": "single Fast JSON request; same shared checkpoint state",
        "history_threshold_tokens": 12000, "additional_round_cap": args.additional_rounds,
        "continuation_budget_seconds": args.budget,
        "recompression_during_continuation": False,
        "modeling_extraction_field_unchanged": True,
        "checkpoint_state_note": (
            "actual saved Fast state immediately before compression; no future state used"
            if args.source == "recent" else
            "one Fast extraction of latest raw thought from empty previous state; no future state used"
        ),
        "cases": [{k: c[k] for k in ("id", "source_path", "source_rounds", "source_tokens")} for c in cases],
        "skipped": skipped, "results": [],
    }
    save(output / "report.json", report)
    # Verify the only message-layout difference without consuming API requests.
    for case in cases:
        for arm in ARMS:
            build_arm_messages(case["messages"], "<history_summary>offline</history_summary>", arm)
    if args.dry_run:
        print(json.dumps(report, ensure_ascii=True, indent=2))
        return
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = [pool.submit(prepare_state, c, output) for c in cases]
        prepared = [f.result() for f in as_completed(futures)]
    gold = references()
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = [pool.submit(run_arm, c, a, output, args.additional_rounds, args.budget)
                   for c in prepared for a in ARMS]
        for future in as_completed(futures):
            row = future.result()
            report["results"].append(row)
            update_report(report, output, gold)
            print(json.dumps({"event": "arm_completed", **row}, ensure_ascii=True), flush=True)
    report["production_files_unchanged"] = production_fingerprint() == before
    report["results"].sort(key=lambda r: (r["case"], r["arm"]))
    update_report(report, output, gold)
    print(json.dumps(report["summary"], ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
