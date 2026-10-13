"""Audit completed solver conversations and request-scoped routing decisions."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiment.math_heuristic_answer_eval import answer_content
from math_agent.agent_ability.math_heuristics.router import open_tool_transaction


def _unfinished_submission(text: str) -> bool:
    value = answer_content(text).strip()
    return bool(re.search(r"^(?:we need\b|i need\b|let me\b|让我|我需要|接下来|首先分析)", value, re.I))


def audit(output_dir: Path) -> dict:
    records = []
    for path in sorted(output_dir.glob("*.json")):
        if not path.stem.isdigit():
            continue
        result = json.loads(path.read_text(encoding="utf-8"))
        messages = result.get("reasoning_messages") or []
        routes = result.get("math_heuristics", {}).get("state", {}).get("routes", [])
        executions = result.get("compute_integrity", {}).get("tool_trace", [])
        # Compression may remove old assistant calls, but not the execution trace.
        tool_calls = ([{"id": item.get("call_id", ""), "function": {"name": item.get("name", "")}}
                       for item in executions] if executions else
                      [call for message in messages for call in message.get("tool_calls", [])])
        recovered = [call for call in tool_calls if str(call.get("id", "")).startswith("recovered_compute_call_")]
        failures = Counter(item.get("result", {}).get("rejection_reason", "") for item in
                           executions
                           if item.get("result", {}).get("status") != "success")
        records.append({"idx": result["idx"],
                        "persisted_hint_messages": sum(
                            message.get("role") == "user" and "<math_heuristic_hint>" in str(message.get("content"))
                            for message in messages
                        ),
                        "assistant_hint_mentions": sum(
                            message.get("role") == "assistant" and "<math_heuristic_hint>" in str(message.get("content"))
                            for message in messages
                        ),
                        "open_tool_transaction": open_tool_transaction(messages),
                        "native_calls": len(tool_calls) - len(recovered),
                        "content_recovered_calls": len(recovered),
                        "native_names": sorted({call.get("function", {}).get("name", "") for call in tool_calls if call not in recovered}),
                        "injections": [{"round": route.get("round"), "reason": route.get("reason"),
                                        "names": [item["name"] for item in route.get("selected", [])]}
                                       for route in routes if route.get("decision") == "INJECT"],
                        "injected_during_recovery": any(route.get("decision") == "INJECT" and route.get("reason") == "protocol_recovery" for route in routes),
                        "compute_failures": dict(failures), "answer_nonempty": bool(answer_content(result.get("final_response", ""))),
                        "unfinished_submission": _unfinished_submission(result.get("final_response", "")),
                        "finalization": result.get("answer_finalization", {})})
    report = {"completed": len(records),
              "persisted_hint_messages": sum(row["persisted_hint_messages"] for row in records),
              "assistant_hint_mentions": sum(row["assistant_hint_mentions"] for row in records),
              "open_tool_transactions": sum(row["open_tool_transaction"] for row in records),
              "recovery_injections": sum(row["injected_during_recovery"] for row in records),
              "empty_answer_payloads": sum(not row["answer_nonempty"] for row in records),
              "unfinished_submissions": sum(row["unfinished_submission"] for row in records),
              "native_call_count": sum(row["native_calls"] for row in records),
              "content_recovered_call_count": sum(row["content_recovered_calls"] for row in records),
              "notes": "This audits observed protocol invariants. It does not certify mathematical correctness or every injection's relevance.",
              "records": records}
    (output_dir / "process_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.output_dir)
    print(json.dumps({key: value for key, value in report.items() if key != "records"}, ensure_ascii=False, indent=2))
