"""Concurrent deterministic fault injection; not a model-capability benchmark."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
from pathlib import Path
import time

from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import ComputeSolver
from math_agent.agent_algorithms.config import AgentConfig


def action(kind, payload):
    raw = json.dumps(payload) if isinstance(payload, dict) else payload
    return f"<{kind}>{raw}</{kind}>"


class ScriptedClient:
    def __init__(self, responses):
        self.responses = list(responses)

    @contextmanager
    def runtime_scope(self, *, deadline):
        yield

    def chat(self, **kwargs):
        value = self.responses.pop(0)
        if isinstance(value, Exception):
            raise value
        return value


def trial(index):
    n = index + 3
    expected = n * (n + 1) // 2
    source = ("def solve(n):\n    return sum(range(n+1))\n"
              "assert solve(0) == 0\nassert solve(3) == 6\n"
              f"print('RESULT =', repr(solve({n})))")
    mode = index % 10
    expected_status = "executed"
    if mode == 0:
        seed = source.replace("range(n+1)", "range(n)")
        replies = [action("patch", {"reason": "Include the right endpoint; keep helper", "edits": [
            {"old": "range(n)", "new": "range(n+1)"}]})]
    elif mode == 1:
        seed = source.replace("solve(3) == 6", "solve(3) == 7")
        replies = [action("patch", {"reason": "Checker expectation incorrect; 0+1+2+3=6", "edits": [
            {"old": "solve(3) == 7", "new": "solve(3) == 6"}]})]
    elif mode == 2:
        seed = ""
        replies = [action("unresolved", "Injected provider-side inability")]
        expected_status = "unresolved"
    elif mode == 3:
        seed = ""
        replies = ["<patch>malformed</patch>", "<patch>malformed</patch>"]
        expected_status = "unresolved"
    elif mode == 4:
        seed = "import os\n" + source
        replies = [action("patch", {"reason": "Unused disallowed import; preserve algorithm", "edits": [
            {"old": "import os\n", "new": ""}]})]
    elif mode == 5:
        seed = ("def helper(n):\n    return sum(range(n))\n"
                "def solve(n):\n    return helper(n)\nassert solve(3) == 6\n"
                f"print('RESULT =', repr(solve({n})))")
        replies = [action("patch", {"reason": "Bypass the broken helper", "edits": [
            {"old": "return helper(n)", "new": "return sum(range(n+1))"}]}),
            action("patch", {"reason": "Repair original helper and keep its caller", "edits": [
            {"old": "range(n)", "new": "range(n+1)"}]})]
    elif mode == 6:
        seed = source.rsplit("\n", 1)[0]
        replies = [action("patch", {"reason": "The computation printed no result", "edits": [
            {"old": "assert solve(3) == 6",
             "new": f"assert solve(3) == 6\nprint('RESULT =', repr(solve({n})))"}]})]
    elif mode == 7:
        seed = ""
        replies = [action("unresolved", "No executable implementation available")]
        expected_status = "unresolved"
    elif mode == 8:
        seed = source.replace("def solve(n):", "def solve(n)")
        replies = [action("patch", {"reason": "Restore required syntax without replacing the program", "edits": [
            {"old": "def solve(n)\n", "new": "def solve(n):\n"}]})]
    else:
        seed = "while True: pass\n" + source
        replies = [action("patch", {"reason": "Remove accidental infinite loop, retain full target and checks", "edits": [
            {"old": "while True: pass\n", "new": ""}]})]
    started = time.monotonic()
    crashed = False
    try:
        result = ComputeSolver(ScriptedClient(replies), AgentConfig(compute_timeout_seconds=2)).solve(
            problem="Sum 0 through n including n", task=f"Compute n={n}",
            known_context=json.dumps({"current_code": seed}))
    except Exception as exc:
        crashed = True
        result = {"status": "crashed", "result": "", "rejection_reason": repr(exc)}
    backed = result.get("traceability", {}).get("returned_from_successful_execution", False)
    expected_result = f"RESULT = {expected}" if expected_status == "executed" else ""
    return {"trial": index, "fault": mode,
            "expected_outcome": "recovery" if expected_status == "executed" else "safe_rejection",
            "passed": result["status"] == expected_status and result["result"] == expected_result,
            "crashed": crashed, "unsupported_result": result["status"] == "executed" and not backed,
            "seconds": time.monotonic() - started, "reason": result["rejection_reason"],
            "executions": len(result.get("attempts", []))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--trials", type=int, default=100)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(trial, range(args.trials)))
    report = {"type": "deterministic_engineering_stress_not_llm_accuracy", "workers": args.workers,
        "completed": len(rows), "passed": sum(row["passed"] for row in rows),
        "recoveries_passed": sum(row["passed"] and row["expected_outcome"] == "recovery" for row in rows),
        "recoveries_planned": sum(row["expected_outcome"] == "recovery" for row in rows),
        "safe_rejections_passed": sum(row["passed"] and row["expected_outcome"] == "safe_rejection" for row in rows),
        "safe_rejections_planned": sum(row["expected_outcome"] == "safe_rejection" for row in rows),
        "crashes": sum(row["crashed"] for row in rows),
        "unsupported_results": sum(row["unsupported_result"] for row in rows),
        "seconds": time.monotonic() - started, "cases": rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "cases"}))


if __name__ == "__main__":
    main()
