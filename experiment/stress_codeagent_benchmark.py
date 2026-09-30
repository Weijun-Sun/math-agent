"""Ten live CodeAgent stress cases with independent, hidden local oracles.

Run from the repository root: python -m experiment.stress_codeagent_benchmark
The problem may contain a faulty *legacy* implementation or an unproved
assertion; only the original mathematical contract is authoritative.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from itertools import combinations
import json
import math
from pathlib import Path
import sys
import time

from llm_client import InternChatClient
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import ComputeSolver
from math_agent.agent_algorithms.config import load_agent_config

from experiment.live_codeagent_benchmark import _answer, _score_attempts, _summary
from experiment.wrong_verifier_recovery_benchmark import (
    PROBLEM as VERIFIER_PROBLEM,
    TASK as VERIFIER_TASK,
    _oracle as verifier_oracle,
    _parse_output as parse_verifier_output,
)


@dataclass(frozen=True)
class StressCase:
    name: str
    problem: str
    oracle: int
    task: str = (
        "Compute only the value from the original mathematical contract using a "
        "finite Python program. Treat any legacy code and its assertions as "
        "fallible. Print 'answer = <integer>'."
    )
    diagnosis: str = ""


def _coins() -> int:
    return sum(2 * a + 5 * b + 7 * c == 40
               for a in range(21) for b in range(9) for c in range(6))


def _directed_hamilton() -> int:
    vertices = [(x, y) for x in range(3) for y in range(3)]
    edges = {
        vertex: [((vertex[0] + 1) % 3, vertex[1])]
        + [(vertex[0], row) for row in (vertex[1] - 1, vertex[1] + 1) if 0 <= row < 3]
        for vertex in vertices
    }
    def paths(last: tuple[int, int], visited: frozenset[tuple[int, int]]) -> int:
        if len(visited) == len(vertices):
            return int(last[1] == 0)
        return sum(paths(next_vertex, visited | {next_vertex})
                   for next_vertex in edges[last] if next_vertex not in visited)
    return paths((0, 2), frozenset({(0, 2)}))


def _trap_estimate() -> int:
    n = 1024
    width = math.pi / n
    estimate = width * (sum(math.sin(k * width) for k in range(1, n))
                        + (math.sin(0) + math.sin(math.pi)) / 2)
    return round(10**8 * estimate)


def _first_witness() -> int:
    return min(sum(1 << (9 - position) for position in ones)
               for ones in combinations(range(10), 4)
               if all(b - a > 1 for a, b in zip(ones, ones[1:])))


CASES = (
    StressCase("wrong_verifier", VERIFIER_PROBLEM, verifier_oracle().count,
               VERIFIER_TASK, "verifier_invalid"),
    StressCase(
        "int_tuple_repair",
        "The path is [0,1,2,3] and the directed adjacency is "
        "{0:[1],1:[2],2:[3],3:[]}. Return its edge count. A legacy program "
        "failed: `path=[0,1,2,3]; adj={0:[1],1:[2],2:[3],3:[]}; "
        "assert all(b in adj[a] for a,b in zip(path,path[1:])); "
        "print(len(adj[(path[0],0)]))`. Preserve integer vertex IDs.",
        3,
    ),
    StressCase(
        "traceback_type",
        "Given the integer vertex-ID path [1,2,3], return the final vertex ID. "
        "Legacy Python: `def last(path): return path[-1][0]; print(last([1,2,3]))` "
        "raises TypeError. Repair the type mismatch while keeping the same representation.",
        3,
    ),
    StressCase(
        "wrong_smoke_assertion",
        "Count unordered multisets of coins valued 2, 5 and 7 totaling exactly 40; "
        "all multiplicities are nonnegative. A previous checker used "
        "`assert count(2)==2` as a smoke test. It was never independently "
        "derived. Audit that assertion before using it and compute the full count.",
        _coins(),
    ),
    StressCase(
        "ordered_subset_drift",
        "Count the distinct 3-element subsets of {1,...,12} whose sum equals 18. "
        "Order does not matter, repeated elements are forbidden. The previous "
        "implementation iterated permutations and its assertion trusted that count.",
        sum(sum(items) == 18 for items in combinations(range(1, 13), 3)),
    ),
    StressCase(
        "wraparound_direction",
        "Consider vertices x in Z_5 with directed edges x->(x+1) mod 5. "
        "Find the shortest path length from 4 to 1. A previous solver argued "
        "that directed edges mean a visited column can never be entered again; "
        "that is an unproved interpretation, not a graph rule.",
        2,
    ),
    StressCase(
        "endpoints_and_bounds",
        "Count 5-element subsets of the integers {0,1,...,17} whose sum is 31 "
        "and which contain neither 0 nor 17. No two chosen elements may differ "
        "by 1. An old script used `range(17)` and checked only one endpoint.",
        sum(sum(items) == 31 and items[0] != 0 and items[-1] != 17
            and all(b - a > 1 for a, b in zip(items, items[1:]))
            for items in combinations(range(18), 5)),
    ),
    StressCase(
        "invalid_dp_state",
        "For directed graph vertices (x,y), x in Z_3, y in {0,1,2}, with "
        "horizontal edges (x,y)->(x+1 mod 3,y) and bidirectional edges "
        "between adjacent rows of the same column, count Hamilton paths "
        "starting at (0,2) and ending with y=0. A legacy DP smoke test called "
        "dp(mask_of_only_endpoint, endpoint), forgetting that a reachable path "
        "mask must also contain the start. Audit test inputs before changing "
        "the graph rules or recurrence.",
        _directed_hamilton(),
    ),
    StressCase(
        "approximation_not_integral",
        "Compute the trapezoidal-rule estimate of integral sin(x) from 0 to pi "
        "using exactly 1024 equal subintervals. Return the nearest integer to "
        "10^8 times that finite estimate, not the exact integral. A legacy "
        "smoke assertion compared one trapezoid to the exact integral.",
        _trap_estimate(),
    ),
    StressCase(
        "first_witness_only",
        "Among length-10 binary strings with exactly four 1s and no two "
        "adjacent 1s, find the lexicographically first valid string and return "
        "its base-2 integer value. Stop on the first valid witness in "
        "lexicographic search order; do not enumerate and classify all strings.",
        _first_witness(),
    ),
)


def _row(case: StressCase, result: dict[str, object]) -> dict[str, object]:
    stdout = str(result.get("stdout") or "")
    actual, diagnosis = (parse_verifier_output(stdout) if case.diagnosis
                         else (_answer(stdout), ""))
    attempts = result.get("attempts") or []
    scored = _score_attempts(attempts, case.oracle)
    if case.diagnosis and attempts:
        first = attempts[0]
        execution = first.get("execution") or {}
        first_answer, first_diagnosis = parse_verifier_output(
            str(execution.get("stdout") or "")
        )
        correct = bool(execution.get("accepted") and execution.get("returncode") == 0
                       and not execution.get("timed_out") and
                       first_answer == case.oracle and first_diagnosis == case.diagnosis)
        scored.update(first_run_correct=correct,
                      first_run_verified=correct and
                      (first.get("validation") or {}).get("status") == "PASS",
                      first_run_actual=first_answer)
    return {
        "name": case.name,
        "passed": result.get("status") == "validated" and
                  result.get("execution_ok") is True and
                  actual == case.oracle and diagnosis == case.diagnosis,
        "expected": case.oracle,
        "actual": actual,
        "expected_diagnosis": case.diagnosis,
        "actual_diagnosis": diagnosis,
        "status": result.get("status"),
        "reason": result.get("rejection_reason", ""),
        "error_diagnostics": result.get("error_diagnostics", {}),
        "requests": result.get("compute_request_count"),
        "repairs": result.get("code_repair_count"),
        "sandbox_runs": len(attempts),
        "elapsed_seconds": round(float(result.get("elapsed_seconds") or 0), 2),
        **scored,
        "attempt_diagnostics": [
            {"code": attempt.get("code", ""),
             "stdout": attempt.get("execution", {}).get("stdout", "")[:600],
             "stderr": attempt.get("execution", {}).get("stderr", "")[:1500],
             "validation": attempt.get("validation", {})}
            for attempt in attempts
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", choices=[case.name for case in CASES])
    parser.add_argument("--output", type=Path, default=Path("output/codeagent_stress_10.json"))
    args = parser.parse_args()
    selected = [case for case in CASES if not args.only or case.name in args.only]
    config = load_agent_config()
    if not config.intern_api_key:
        raise RuntimeError("INTERN_API_KEY not configured")
    client = InternChatClient(
        api_key=config.intern_api_key, base_url=config.intern_base_url,
        model=config.intern_model, timeout=100,
        max_retries=max(0, int(config.intern_max_retries)),
    )
    solver = ComputeSolver(client, config)
    rows: list[dict[str, object]] = []
    for case in selected:
        started = time.monotonic()
        client.set_runtime_guard(deadline=started + 270)
        try:
            result = solver.solve(
                problem=case.problem, task=case.task,
                done_when="The computed output is checked against the original contract.",
                remaining_seconds=270,
            )
            row = _row(case, result)
        except Exception as exc:
            row = {"name": case.name, "passed": False,
                   "reason": f"{type(exc).__name__}: {str(exc)[:300]}",
                   "error_category": str(getattr(exc, "error_category", "") or ""),
                   "elapsed_seconds": round(time.monotonic() - started, 2)}
        finally:
            client.clear_runtime_guard()
        rows.append(row)
        print(json.dumps({key: value for key, value in row.items()
                          if key != "attempt_diagnostics"}, ensure_ascii=False), flush=True)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps({"model": config.intern_model, "cases": rows,
                        "summary": _summary(rows)}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    summary = _summary(rows)
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0 if (summary["final_success"]["rate"] or 0) >= 0.75 else 1


if __name__ == "__main__":
    sys.exit(main())
