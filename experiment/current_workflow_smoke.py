"""Run one real problem through the current production entry point unchanged."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import re
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiment.math_heuristic_solver_eval import file_hashes as production_fingerprint  # noqa: E402
from llm_client import InternChatClient, configure_request_controller  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from math_agent.agent_algorithms.state import reset_runtime_event_sink, set_runtime_event_sink  # noqa: E402
from user_agent import ReasoningAgent  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.history_compression import (  # noqa: E402
    HISTORY_COMPRESSION_SYSTEM_PROMPT,
)
from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (  # noqa: E402
    REASONER_SYSTEM_PROMPT,
)


WORKFLOW_VERSION = "direct_reasoning_v1"


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def save(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def normalized_answer(text: str) -> str:
    value = str(text or "").strip()
    for pattern in (r"<answer>\s*(.*?)\s*</answer>", r"\\boxed\{([^{}]+)\}"):
        match = re.fullmatch(pattern, value, re.DOTALL)
        if match:
            value = match.group(1).strip()
    return str(int(value)) if re.fullmatch(r"[+-]?\d+", value) else value


class SmokeLog:
    """Keep production requests and events without any workflow overrides."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.started = time.monotonic()
        self.events: list[dict[str, Any]] = []
        self.requests: list[dict[str, Any]] = []
        folder.mkdir(parents=True, exist_ok=True)

    def append(self, name: str, row: dict) -> None:
        with (self.folder / name).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

    def event(self, event_type: str, content: dict | None = None, **fields: Any) -> None:
        row = {"event_type": event_type, "content": {**(content or {}), **fields},
               "elapsed_seconds": round(time.monotonic() - self.started, 3)}
        self.events.append(row)
        self.append("events.jsonl", row)


class LoggedClient(InternChatClient):
    def __init__(self, config, log: SmokeLog):
        self.log = log
        self.sequence = 0
        super().__init__(api_key=config.intern_api_key, base_url=config.intern_base_url,
                         model=config.intern_model, timeout=config.intern_timeout_seconds,
                         max_retries=config.intern_max_retries,
                         timeout_retries=config.intern_timeout_retries, event_callback=log.event)

    def chat(self, **kwargs: Any):
        self.sequence += 1
        number = self.sequence
        self.log.append("requests.jsonl", {"number": number, "request": kwargs})
        started = time.monotonic()
        try:
            response = super().chat(**kwargs)
        except Exception as exc:
            error = re.sub(r"sk-[A-Za-z0-9_-]+", "[REDACTED]", str(exc))
            row = {"number": number, "label": kwargs.get("request_label"),
                   "elapsed_seconds": round(time.monotonic() - started, 3),
                   "error": {"type": type(exc).__name__, "message": error}}
            self.log.requests.append(row)
            self.log.append("responses.jsonl", row)
            raise
        raw = response.model_dump(mode="json") if hasattr(response, "model_dump") else response
        self.log.append("responses.jsonl", {"number": number, "response": raw})
        choices = raw.get("choices") or []
        self.log.requests.append({"number": number, "label": kwargs.get("request_label"),
                                  "elapsed_seconds": round(time.monotonic() - started, 3),
                                  "finish_reason": choices[0].get("finish_reason") if choices else None,
                                  "usage": raw.get("usage") or {}, "error": None})
        return response


def run_case(item: dict, config, output: Path) -> dict:
    log = SmokeLog(output / "direct_reasoning" / str(item["idx"]))
    client = LoggedClient(config, log)
    token = set_runtime_event_sink(log.event)
    try:
        result = ReasoningAgent(client, config=config).solve(
            problem=str(item["problem"]),
            metadata={key: value for key, value in item.items() if key != "problem"},
        )
        save(log.folder / "result.json", result)
        save(log.folder / "request_summary.json", log.requests)
        metrics = {"case": str(item["idx"]), "workflow_version": WORKFLOW_VERSION,
                   "arm": "direct_reasoning", "final_response": str(result.get("final_response") or ""),
                   "status": result.get("status"), "rounds": int(result.get("rounds") or 0),
                   "elapsed_seconds": round(time.monotonic() - log.started, 3),
                   "logical_requests": len(log.requests),
                   "provider_attempts": sum(row["event_type"] == "request_attempt_started" for row in log.events),
                   "completion_tokens": sum(int(row.get("usage", {}).get("completion_tokens") or 0)
                                            for row in log.requests),
                   "prompt_tokens": sum(int(row.get("usage", {}).get("prompt_tokens") or 0)
                                        for row in log.requests),
                   "compute_integrity": result.get("compute_integrity") or {},
                   "answer_finalization": result.get("answer_finalization") or {}}
        save(log.folder / "metrics.json", metrics)
        return metrics
    finally:
        reset_runtime_event_sink(token)
        client.client.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", default="AIME2025-I-13")
    parser.add_argument("--output", type=Path, default=ROOT / "output/current_workflow_smoke_direct")
    args = parser.parse_args()
    output = args.output.resolve()
    if (output / "direct_reasoning" / args.id).exists():
        raise FileExistsError("Choose a fresh output directory to preserve existing results.")
    item = next(row for row in load_jsonl(ROOT / "data/AIME2025_6题测试集.jsonl") if row["idx"] == args.id)
    forbidden = {"answer", "answers", "reference_answer", "reference_solution", "solution", "ground_truth"}
    item = {key: value for key, value in item.items()
            if key not in forbidden and not key.endswith(("_answer", "_answers"))}
    before = production_fingerprint()
    config = load_agent_config()
    configure_request_controller(max_concurrency=1, breaker_threshold=config.intern_rate_limit_breaker,
                                 base_delay=config.intern_rate_limit_base_delay)
    save(output / "manifest.json", {
        "case": args.id, "stream": False, "production_configuration_unchanged": True,
        "solver_entry": "ReasoningAgent.solve(problem, metadata)",
        "history_prompt": HISTORY_COMPRESSION_SYSTEM_PROMPT,
        "input": item, "gold_sent_to_solver": False,
        "production_fingerprint_before": before,
        "workflow_version": WORKFLOW_VERSION,
        "config": {key: value for key, value in asdict(config).items() if "key" not in key.lower()},
    })
    metrics = run_case(item, config, output)
    folder = output / "direct_reasoning" / args.id
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    requests = load_jsonl(folder / "requests.jsonl")
    events = load_jsonl(folder / "events.jsonl")
    reason_requests = [row["request"] for row in requests
                       if str(row["request"].get("request_label") or "").startswith("reasoner_round_")]
    if not reason_requests:
        raise RuntimeError("Production workflow did not issue a Reasoner request; inspect result.json.")
    first = reason_requests[0]
    later_tools_enabled = bool(config.enable_compute_tool and (
        config.max_compute_agent_calls_per_turn is None
        or int(config.max_compute_agent_calls_per_turn) > 0
    ))
    original_user = first["messages"][1]
    check_compressions = [row["request"] for row in requests
                          if row["request"].get("request_label") == "history_compression"]
    reason_after_tools = [request for request in reason_requests
                          if request["messages"][-1]["role"] == "tool"]
    code_requests = [row["request"] for row in requests
                     if row["request"].get("request_label") == "compute_direct"]
    gold = next(row["reference_answer"] for row in load_jsonl(ROOT / "data/AIME2025_题目测试集_with_answers.jsonl")
                if row["idx"] == args.id)
    first_finished = next((row for row in events if row["event_type"] == "reason_finished"
                           and row["content"].get("round") == 1), None)
    first_stop = bool(first_finished and first_finished["content"].get("finish_reason") == "stop")
    metrics.update({
        "reference_answer": str(gold),
        "correct": normalized_answer(metrics["final_response"]) == normalized_answer(str(gold)),
        "production_files_unchanged": before == production_fingerprint(),
        "history_compression": result.get("history_compression") or {},
        "macro_state": result.get("macro_state") or {},
        "coverage_check": result.get("coverage_check") or {},
        "request_sequence": [row["request"].get("request_label") for row in requests],
        "code_request_token_caps": [row.get("max_tokens") for row in code_requests],
        "protocol_checks": {
            "first_round_system_user_only": [m["role"] for m in first["messages"]] == ["system", "user"],
            "first_round_reasoner_prompt": first["messages"][0]["content"].startswith(REASONER_SYSTEM_PROMPT),
            "first_round_no_tools": "tools" not in first and "tool_choice" not in first,
            "second_round_compute_tool_available": bool(reason_requests[1].get("tools")) == later_tools_enabled
            if len(reason_requests) > 1 else None,
            "first_round_full_token_budget": first.get("max_tokens") == max(512, config.reasoner_max_tokens),
            "first_stop_enters_coverage": any(row["event_type"] == "coverage_check_started"
                                               and row["content"].get("round") == 1 for row in events)
            if first_stop else None,
            "no_understanding_requests": not any("understanding" in str(row["request"].get("request_label") or "")
                                                  for row in requests),
            "later_rounds_reasoner_prompt_only": all(row["messages"][0]["content"].startswith(REASONER_SYSTEM_PROMPT)
                                                    for row in reason_requests[1:]),
            "original_problem_preserved": all(row["messages"][1] == original_user for row in reason_requests),
            "state_separate_from_messages": all("state" in row for row in reason_requests[1:]),
            "original_history_prompt_used": all(row["messages"][0]["content"] == HISTORY_COMPRESSION_SYSTEM_PROMPT
                                                for row in check_compressions),
            "reasoner_requests_after_tool_results": len(reason_after_tools),
        },
        "event_counts": {name: sum(row["event_type"] == name for row in events) for name in (
            "macro_control_updated", "macro_control_failed", "history_compression_started",
            "history_compression_completed", "history_compression_failed", "coverage_check_completed",
            "reasoner_tool_result_attached", "request_rate_limited",
        )},
    })
    save(output / "report.json", metrics)
    print(json.dumps({k: v for k, v in metrics.items() if k not in ("macro_state", "compute_integrity")},
                     ensure_ascii=True, indent=2), flush=True)


if __name__ == "__main__":
    main()
