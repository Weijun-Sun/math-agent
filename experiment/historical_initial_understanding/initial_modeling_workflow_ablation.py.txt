"""End-to-end ablation of the dedicated initial modeling turn.

Each job runs in its own process. Experimental overrides never modify repository
files or affect another arm. Gold answers are used only by the parent scorer.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack, contextmanager
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re
import statistics
import sys
import threading
import time
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient  # noqa: E402
from math_agent.agent_algorithms.agents.thinking import reason_agent  # noqa: E402
from math_agent.agent_algorithms.agents.thinking import thinking_workflow  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (  # noqa: E402
    INITIAL_REASONING_SYSTEM_PROMPT,
    REASONER_SYSTEM_PROMPT,
    build_initial_reasoning_messages,
)
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from math_agent.agent_algorithms.state import (  # noqa: E402
    reset_runtime_event_sink,
    set_runtime_event_sink,
)
from math_agent.agent_algorithms import workflow as workflow_module  # noqa: E402
from user_agent import ReasoningAgent  # noqa: E402


ARMS = ("direct_reasoning", "modeling_first")
DEFAULT_OUTPUT = ROOT / "output" / "initial_modeling_full_workflow_ablation_20261009"


def load_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]


def save(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )


def production_fingerprint() -> dict[str, str]:
    paths = [ROOT / name for name in ("main.py", "user_agent.py", "llm_client.py")]
    paths.extend(sorted((ROOT / "math_agent").rglob("*.py")))
    return {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in paths
    }


class NoModelingExtractor:
    def extract(self, reasoning_text: str) -> str:
        return ""


@contextmanager
def arm_overrides(arm: str):
    with ExitStack() as stack:
        if arm == "direct_reasoning":
            # The graph supplies system/user before calling Reasoner. Disabling
            # its initial-pair classification enables the ordinary Reasoner path.
            stack.enter_context(
                patch.object(reason_agent, "_is_initial_conversation", return_value=False)
            )
            stack.enter_context(
                patch.object(thinking_workflow, "ProblemModelingAgent", NoModelingExtractor)
            )
            original_after_reason = workflow_module.after_reason

            def after_direct_reason(agent: Any, state: dict) -> str:
                decision = original_after_reason(agent, state)
                solve = state.get("solve_state") or {}
                if (
                    decision == "reason"
                    and solve.get("used_reasoning_rounds") == 1
                    and solve.get("finish_reason") == "stop"
                    and not solve.get("reasoner_tool_route_recovery_pending")
                ):
                    return "coverage_check"
                return decision

            stack.enter_context(
                patch.object(workflow_module, "after_reason", after_direct_reason)
            )
        yield


class RunLog:
    def __init__(self, folder: Path, case_id: str, arm: str):
        self.folder = folder
        self.case_id = case_id
        self.arm = arm
        self.started = time.monotonic()
        self.lock = threading.Lock()
        self.events: list[dict] = []
        self.requests: list[dict] = []
        folder.mkdir(parents=True, exist_ok=True)

    def append(self, name: str, row: dict) -> None:
        with self.lock:
            with (self.folder / name).open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

    def event(self, event_type: str, **content: Any) -> None:
        row = {
            "event_type": event_type,
            "elapsed_seconds": round(time.monotonic() - self.started, 3),
            "content": content,
        }
        self.events.append(row)
        self.append("events.jsonl", row)
        if event_type in {
            "initial_reason_finished", "reason_finished", "compute_node_call_completed",
            "coverage_check_completed", "answer_formatted", "reason_failed",
        }:
            print(
                json.dumps(
                    {
                        "case": self.case_id,
                        "arm": self.arm,
                        "event": event_type,
                        "seconds": row["elapsed_seconds"],
                        "round": content.get("round"),
                        "finish": content.get("finish_reason"),
                    },
                    ensure_ascii=True,
                ),
                flush=True,
            )


class LoggedClient(InternChatClient):
    def __init__(self, config: Any, log: RunLog):
        self.log = log
        self.sequence = 0
        super().__init__(
            api_key=config.intern_api_key,
            base_url=config.intern_base_url,
            model=config.intern_model,
            timeout=config.intern_timeout_seconds,
            max_retries=config.intern_max_retries,
            timeout_retries=config.intern_timeout_retries,
            event_callback=lambda event_type, content: log.event(event_type, **content),
        )

    def chat(self, **kwargs: Any):
        self.sequence += 1
        number = self.sequence
        label = str(kwargs.get("request_label") or "")
        if label == "reasoner_round_1":
            messages = kwargs.get("messages") or []
            expected = (
                REASONER_SYSTEM_PROMPT
                if self.log.arm == "direct_reasoning"
                else INITIAL_REASONING_SYSTEM_PROMPT
            )
            assert [message["role"] for message in messages] == ["system", "user"]
            assert messages[0]["content"] == expected
            assert bool(kwargs.get("tools")) == (self.log.arm == "direct_reasoning")
            save(self.log.folder / "first_request.json", kwargs)
        self.log.append("requests.jsonl", {"number": number, "request": kwargs})
        started = time.monotonic()
        try:
            response = super().chat(**kwargs)
        except Exception as exc:
            error = re.sub(r"sk-[A-Za-z0-9_-]+", "[REDACTED]", str(exc))
            row = {
                "number": number,
                "label": label,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "error": {"type": type(exc).__name__, "message": error},
            }
            self.log.requests.append(row)
            self.log.append("responses.jsonl", row)
            raise
        raw = response.model_dump(mode="json") if hasattr(response, "model_dump") else response
        self.log.append("responses.jsonl", {"number": number, "response": raw})
        choices = raw.get("choices") or []
        row = {
            "number": number,
            "label": label,
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "finish_reason": choices[0].get("finish_reason") if choices else None,
            "usage": raw.get("usage") or {},
            "error": None,
        }
        self.log.requests.append(row)
        return response


def run_case(item: dict, arm: str, output: Path) -> dict:
    case_id = str(item["idx"])
    log = RunLog(output / arm / case_id, case_id, arm)
    config = load_agent_config()
    client = LoggedClient(config, log)
    token = set_runtime_event_sink(log.event)
    print(f"started {case_id} {arm}", flush=True)
    try:
        with arm_overrides(arm):
            agent = ReasoningAgent(client, config=config)
            result = agent.solve(
                problem=str(item["problem"]),
                metadata={key: value for key, value in item.items() if key != "problem"},
            )
        elapsed = round(time.monotonic() - log.started, 3)
        save(log.folder / "result.json", result)
        save(log.folder / "request_summary.json", log.requests)
        calls = list(result.get("tool_trace") or [])
        physical_attempts = sum(
            event["event_type"] == "request_attempt_started" for event in log.events
        )
        row = {
            "case": case_id,
            "arm": arm,
            "final_response": str(result.get("final_response") or "").strip(),
            "status": result.get("status"),
            "elapsed_seconds": elapsed,
            "rounds": int(result.get("rounds") or 0),
            "logical_requests": len(log.requests),
            "provider_attempts": physical_attempts,
            "completion_tokens": sum(
                int(row.get("usage", {}).get("completion_tokens") or 0)
                for row in log.requests
            ),
            "prompt_tokens": sum(
                int(row.get("usage", {}).get("prompt_tokens") or 0)
                for row in log.requests
            ),
            "compute_integrity": result.get("compute_integrity") or {},
            "coverage_check": result.get("coverage_check") or {},
            "answer_finalization": result.get("answer_finalization") or {},
            "empty_responses": sum(
                event["event_type"] == "reasoner_request_completed"
                and event["content"].get("content_chars") == 0
                and event["content"].get("tool_call_count") == 0
                for event in log.events
            ),
            "reasoner_length_count": sum(
                str(row.get("label") or "").startswith("reasoner_round_")
                and row.get("finish_reason") in {"length", "token_limit"}
                for row in log.requests
            ),
            "tool_trace_entries": len(calls),
        }
        save(log.folder / "metrics.json", row)
        return row
    finally:
        reset_runtime_event_sink(token)
        client.client.close()


def normalized_answer(text: str) -> str:
    value = str(text or "").strip()
    for pattern in (r"<answer>\s*(.*?)\s*</answer>", r"\\boxed\{([^{}]+)\}"):
        match = re.fullmatch(pattern, value, re.DOTALL)
        if match:
            value = match.group(1).strip()
    return str(int(value)) if re.fullmatch(r"[+-]?\d+", value) else value


def summarize(rows: list[dict]) -> dict:
    summary = {}
    for arm in ARMS:
        selected = [row for row in rows if row["arm"] == arm]
        if not selected:
            continue
        summary[arm] = {
            "samples": len(selected),
            "correct": sum(row["correct"] for row in selected),
            "success_status": sum(row["status"] == "success" for row in selected),
            "mean_elapsed_seconds": round(statistics.mean(row["elapsed_seconds"] for row in selected), 3),
            "mean_rounds": round(statistics.mean(row["rounds"] for row in selected), 3),
            "logical_requests": sum(row["logical_requests"] for row in selected),
            "provider_attempts": sum(row["provider_attempts"] for row in selected),
            "completion_tokens": sum(row["completion_tokens"] for row in selected),
            "prompt_tokens": sum(row["prompt_tokens"] for row in selected),
            "empty_responses": sum(row["empty_responses"] for row in selected),
            "tool_calls": sum(int(row["compute_integrity"].get("call_requested_count") or 0) for row in selected),
            "tool_successes": sum(int(row["compute_integrity"].get("call_success_count") or 0) for row in selected),
            "fallback_answers": sum(
                row["answer_finalization"].get("mode") in {"best_effort", "FALLBACK"}
                for row in selected
            ),
            "coverage_passed": sum(
                row["coverage_check"].get("coverage_status") == "sufficient"
                for row in selected
            ),
        }
    return summary


def verify_branches(config: Any) -> None:
    class FakeClient:
        def chat(self, **kwargs: Any):
            self.request = kwargs
            return {"choices": [{"message": {"content": "recorded mathematical content"}, "finish_reason": "stop"}]}

    for arm in ARMS:
        fake = FakeClient()
        with arm_overrides(arm):
            reason_agent.ReasonerAgent(fake, config).reason(
                "Compute the stated quantity.",
                {
                    "used_reasoning_rounds": 0,
                    "reasoning_messages": build_initial_reasoning_messages("Compute the stated quantity."),
                },
            )
            expected = REASONER_SYSTEM_PROMPT if arm == "direct_reasoning" else INITIAL_REASONING_SYSTEM_PROMPT
            assert fake.request["messages"][0]["content"] == expected
            assert bool(fake.request.get("tools")) == (arm == "direct_reasoning")
            assert fake.request["max_tokens"] == (
                config.reasoner_max_tokens if arm == "direct_reasoning"
                else config.reasoner_first_round_max_tokens
            )
            decision = workflow_module.after_reason(
                None,
                {"solve_state": {"used_reasoning_rounds": 1, "finish_reason": "stop"}},
            )
            assert decision == ("coverage_check" if arm == "direct_reasoning" else "reason")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=ROOT / "data" / "AIME2025_6题测试集.jsonl")
    parser.add_argument("--references", type=Path, default=ROOT / "data" / "AIME2025_题目测试集_with_answers.jsonl")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--ids", nargs="*")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--summarize-only", action="store_true")
    args = parser.parse_args()
    if args.summarize_only:
        path = args.output.resolve() / "report.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        report["summary"] = summarize(report["results"])
        save(path, report)
        print(json.dumps(report["summary"], ensure_ascii=False, indent=2), flush=True)
        return
    config = load_agent_config()
    verify_branches(config)
    references = {str(item["idx"]): str(item["reference_answer"]) for item in load_jsonl(args.references)}
    forbidden = {"answer", "answers", "reference_answer", "reference_solution", "solution", "ground_truth"}
    cases = [
        {key: value for key, value in item.items() if key not in forbidden and not key.endswith(("_answer", "_answers"))}
        for item in load_jsonl(args.dataset)
        if not args.ids or str(item["idx"]) in args.ids
    ]
    assert cases and all(str(item["idx"]) in references for item in cases)
    output = args.output.resolve()
    public_config = asdict(config)
    public_config.pop("intern_api_key", None)
    report = {
        "experiment": "dedicated_initial_modeling_full_workflow_ablation",
        "config": public_config,
        "arms": {
            "direct_reasoning": "Normal Reasoner prompt, tools auto and normal token cap from first request; no modeling extraction; first stop enters coverage.",
            "modeling_first": "Unmodified production first modeling turn; subsequent production Reasoner loop.",
        },
        "cases": [str(item["idx"]) for item in cases],
        "stream": False,
        "gold_sent_to_solver": False,
        "model_extraction_experiments_integrated": False,
        "production_fingerprint_before": production_fingerprint(),
        "dry_run": args.dry_run,
        "results": [],
    }
    save(output / "report.json", report)
    if args.dry_run:
        print(f"Verified both branches; {len(cases)} cases; no API calls.", flush=True)
        return
    jobs = []
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as executor:
        for position, item in enumerate(cases):
            order = ARMS if position % 2 == 0 else tuple(reversed(ARMS))
            for arm in order:
                jobs.append(executor.submit(run_case, item, arm, output))
        for future in as_completed(jobs):
            row = future.result()
            row["reference_answer"] = references[row["case"]]
            row["correct"] = normalized_answer(row["final_response"]) == normalized_answer(row["reference_answer"])
            report["results"].append(row)
            report["results"].sort(key=lambda item: (item["case"], item["arm"]))
            report["summary"] = summarize(report["results"])
            save(output / "report.json", report)
            print(
                json.dumps(
                    {key: row[key] for key in ("case", "arm", "final_response", "correct", "elapsed_seconds", "rounds", "logical_requests")},
                    ensure_ascii=True,
                ),
                flush=True,
            )
    report["production_fingerprint_after"] = production_fingerprint()
    report["production_files_unchanged"] = report["production_fingerprint_before"] == report["production_fingerprint_after"]
    save(output / "report.json", report)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
