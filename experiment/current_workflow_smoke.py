"""Run one real problem through the current production entry point unchanged."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiment.initial_modeling_workflow_ablation import (  # noqa: E402
    load_jsonl,
    normalized_answer,
    production_fingerprint,
    run_case,
    save,
)
from math_agent.agent_algorithms.agents.thinking.history_compression import (  # noqa: E402
    HISTORY_COMPRESSION_SYSTEM_PROMPT,
)
from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (  # noqa: E402
    INITIAL_REASONING_SYSTEM_PROMPT,
    REASONER_SYSTEM_PROMPT,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", default="AIME2025-I-13")
    parser.add_argument("--output", type=Path, default=ROOT / "output/current_workflow_smoke_20261009")
    args = parser.parse_args()
    output = args.output.resolve()
    if (output / "modeling_first" / args.id / "result.json").exists():
        raise FileExistsError("Choose a fresh output directory to preserve existing results.")
    item = next(row for row in load_jsonl(ROOT / "data/AIME2025_6题测试集.jsonl") if row["idx"] == args.id)
    forbidden = {"answer", "answers", "reference_answer", "reference_solution", "solution", "ground_truth"}
    item = {key: value for key, value in item.items()
            if key not in forbidden and not key.endswith(("_answer", "_answers"))}
    before = production_fingerprint()
    save(output / "manifest.json", {
        "case": args.id, "stream": False, "production_configuration_unchanged": True,
        "solver_entry": "ReasoningAgent.solve(problem, metadata)",
        "history_prompt": HISTORY_COMPRESSION_SYSTEM_PROMPT,
        "input": item, "gold_sent_to_solver": False,
        "production_fingerprint_before": before,
    })
    # The modeling_first arm is a no-op context: no prompt, config or graph overrides.
    metrics = run_case(item, "modeling_first", output)
    folder = output / "modeling_first" / args.id
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    requests = load_jsonl(folder / "requests.jsonl")
    events = load_jsonl(folder / "events.jsonl")
    reason_requests = [row["request"] for row in requests
                       if str(row["request"].get("request_label") or "").startswith("reasoner_round_")]
    first = reason_requests[0]
    original_user = first["messages"][1]
    check_compressions = [row["request"] for row in requests
                          if row["request"].get("request_label") == "history_compression"]
    reason_after_tools = [request for request in reason_requests
                          if request["messages"][-1]["role"] == "tool"]
    code_requests = [row["request"] for row in requests
                     if row["request"].get("request_label") == "compute_direct"]
    gold = next(row["reference_answer"] for row in load_jsonl(ROOT / "data/AIME2025_题目测试集_with_answers.jsonl")
                if row["idx"] == args.id)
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
            "first_round_modeling_prompt": first["messages"][0]["content"] == INITIAL_REASONING_SYSTEM_PROMPT,
            "first_round_no_tool_schema": not first.get("tools"),
            "later_rounds_reasoner_prompt_only": all(row["messages"][0]["content"] == REASONER_SYSTEM_PROMPT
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
