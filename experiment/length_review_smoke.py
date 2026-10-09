"""Replay a real length turn through the production parallel review node."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiment.initial_modeling_workflow_ablation import (  # noqa: E402
    LoggedClient,
    RunLog,
    load_jsonl,
    save,
)
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import (  # noqa: E402
    after_material_coverage,
    length_review_node,
)
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from math_agent.agent_algorithms.state import (  # noqa: E402
    initial_solve_state,
    reset_runtime_event_sink,
    set_runtime_event_sink,
)
from math_agent.agent_algorithms.workflow import _node  # noqa: E402


def main() -> None:
    source = ROOT / "output/current_workflow_smoke_20261009/modeling_first/AIME2025-I-13/requests.jsonl"
    output = ROOT / "output/length_review_smoke_20261009"
    if output.exists():
        raise FileExistsError("Preserve the existing experiment output.")
    requests = load_jsonl(source)
    next_request = next(row["request"] for row in requests
                        if row["request"]["request_label"] == "reasoner_round_6")
    previous_request = next(row["request"] for row in requests
                            if row["request"]["request_label"] == "reasoner_round_5")
    messages = next_request["messages"]
    state = initial_solve_state({})
    state.update(
        problem=messages[1]["content"],
        used_reasoning_rounds=5,
        finish_reason="length",
        reasoning_messages=messages,
        last_clean_prefix=messages[-1]["content"],
        macro_state=previous_request["state"],
    )
    config = load_agent_config()
    log = RunLog(output, "AIME2025-I-13", "length_review")
    client = LoggedClient(config, log)
    agent = SimpleNamespace(client=client, config=config)
    token = set_runtime_event_sink(log.event)
    save(output / "input.json", {
        "source": str(source), "source_round": 5, "stream": False,
        "gold_sent_to_components": False, "solve_state": state,
    })
    try:
        result = _node(agent, "length_review", length_review_node)(
            {"problem": state["problem"], "solve_state": state, "event_log": []}
        )
        save(output / "result.json", result)
        starts = [row for row in log.events if row["event_type"] == "request_attempt_started"]
        finishes = [row for row in log.events if row["event_type"] == "request_finished"]
        overlapping = bool(len(starts) == len(finishes) == 2
                           and max(row["elapsed_seconds"] for row in starts)
                           < min(row["elapsed_seconds"] for row in finishes))
        updated = result["solve_state"]
        report = {
            "case": "AIME2025-I-13", "source_round": 5,
            "elapsed_seconds": max(row["elapsed_seconds"] for row in log.events),
            "requests": log.requests, "requests_overlapped": overlapping,
            "macro_checkpoint_count": updated["macro_checkpoint_count"],
            "macro_failures": updated["macro_controller_failures"],
            "candidate_answer": updated["macro_state"].get("candidate_answer"),
            "coverage": updated["latest_coverage_check"],
            "next": after_material_coverage(agent, result),
            "messages_preserved": updated["reasoning_messages"] == messages,
        }
        save(output / "report.json", report)
        print(json.dumps(report, ensure_ascii=True, indent=2), flush=True)
    finally:
        reset_runtime_event_sink(token)
        client.client.close()


if __name__ == "__main__":
    main()
