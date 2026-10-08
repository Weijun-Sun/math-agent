"""Small public-tool baseline with independent oracles, not the paused AIME set."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import time

from experiment.core_solver_v1_diagnostics import source_hashes
from experiment.live_codeagent_benchmark import CASES, _answer
from llm_client import InternChatClient
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import ComputeAgentTool
from math_agent.agent_algorithms.config import load_agent_config
from math_agent.agent_algorithms.state import reset_runtime_event_sink, set_runtime_event_sink


def run_case(case, config, budget):
    client = InternChatClient(api_key=config.intern_api_key, base_url=config.intern_base_url,
        model=config.intern_model, timeout=min(100, budget), max_retries=config.intern_max_retries)
    events = []
    token = set_runtime_event_sink(lambda event_type, **content:
                                  events.append({"event_type": event_type, "content": content}))
    started = time.monotonic()
    try:
        result = ComputeAgentTool(client=client, config=config,
                                  deadline_at=started + budget).execute({
            "problem": case.problem,
            "task": "Compute the requested value faithfully. Print the final integer as answer = <integer>.",
            "context": "", "constraints": "Verify semantics and boundary cases independently.",
        })
        actual = _answer(str(result.get("stdout") or result.get("result") or ""))
        return {"name": case.name, "passed": result.get("status") == "success" and actual == case.oracle,
                "actual": actual, "expected": case.oracle, "result": result,
                "elapsed_seconds": round(time.monotonic() - started, 3), "events": events}
    except Exception as exc:
        return {"name": case.name, "passed": False, "crashed": True,
                "error": f"{type(exc).__name__}: {exc}", "events": events}
    finally:
        reset_runtime_event_sink(token)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--only", nargs="+", choices=[case.name for case in CASES], required=True)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--budget", type=float, default=180)
    args = parser.parse_args()
    config = replace(load_agent_config(), skill_routing_enabled=False)
    if not config.intern_api_key:
        raise RuntimeError("INTERN_API_KEY not configured")
    selected = [case for case in CASES if case.name in args.only]
    before = source_hashes()
    rows = []
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=max(1, min(5, args.workers))) as executor:
        futures = [executor.submit(run_case, case, config, args.budget) for case in selected]
        for future in as_completed(futures):
            row = future.result()
            rows.append(row)
            print(json.dumps({key: row.get(key) for key in
                              ("name", "passed", "actual", "expected", "elapsed_seconds", "error")}), flush=True)
            report = {"label": args.label, "created_at": datetime.now(timezone.utc).isoformat(),
                      "model": config.intern_model, "budget_seconds": args.budget,
                      "workers": args.workers, "source_hashes": before,
                      "source_unchanged_during_run": before == source_hashes(),
                      "passed": sum(bool(item["passed"]) for item in rows), "total": len(rows),
                      "planned": len(selected), "cases": sorted(rows, key=lambda item: item["name"]),
                      "graduation_evidence_sufficient": False}
            args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{report['passed']}/{report['total']} live oracle cases passed", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
