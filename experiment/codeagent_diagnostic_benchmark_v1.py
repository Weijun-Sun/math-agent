"""CodeAgent Diagnostic Benchmark v1: 100 finite tasks with local oracles.

The benchmark deliberately separates model behavior from sandbox reliability.
Run all live cases with::

    python -m experiment.codeagent_diagnostic_benchmark_v1 --live

Use ``--limit`` or ``--category`` for a diagnostic slice.  The oracle and
scoring logic are local and are never included in the ComputeAgent request.
"""

from __future__ import annotations

import argparse
from collections import Counter, deque
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations, product
import json
import math
from pathlib import Path
import statistics
import sys
import time
from typing import Any

from llm_client import InternChatClient
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import ComputeSolver
from math_agent.agent_algorithms.agents.thinking.compute_agent.sandbox import CodeSandbox
from math_agent.agent_algorithms.config import load_agent_config

from experiment.live_codeagent_benchmark import _answer


@dataclass(frozen=True)
class DiagnosticCase:
    case_id: str
    category: str
    problem: str
    oracle: int
    task: str = (
        "Compute only the requested finite quantity. Print exactly one final line "
        "as 'answer = <integer>'. Preserve every boundary and counting convention."
    )


def _binary_count(n: int, ones: int) -> int:
    return sum(
        sum(bits) == ones and all(a + b <= 1 for a, b in zip(bits, bits[1:]))
        for bits in product((0, 1), repeat=n)
    )


def _subset_count(n: int, size: int, target: int) -> int:
    return sum(sum(items) == target for items in combinations(range(1, n + 1), size))


def _segment_count(values: tuple[int, ...], target: int) -> int:
    return sum(
        value == target and (index == 0 or values[index - 1] != target)
        for index, value in enumerate(values)
    )


def _coin_count(total: int, values: tuple[int, ...]) -> int:
    ways = [0] * (total + 1)
    ways[0] = 1
    for value in values:
        for current in range(value, total + 1):
            ways[current] += ways[current - value]
    return ways[total]


def _build_cases() -> tuple[DiagnosticCase, ...]:
    cases: list[DiagnosticCase] = []

    # 40 ordinary exact computations: arithmetic, enumeration, DP and graph.
    a, b = 0, 1
    fibonacci = [a, b]
    for _ in range(2, 61):
        a, b = b, a + b
        fibonacci.append(b)
    for offset, n in enumerate(range(31, 41), 1):
        cases.append(DiagnosticCase(
            f"normal_fib_{offset:02d}", "normal",
            f"Compute F({n}) exactly for F(0)=0, F(1)=1 and F(k)=F(k-1)+F(k-2).",
            fibonacci[n],
        ))
    for offset, (n, ones) in enumerate(
        ((8, 3), (9, 3), (10, 4), (11, 4), (12, 5),
         (13, 5), (14, 5), (15, 6), (16, 6), (17, 7)), 1
    ):
        cases.append(DiagnosticCase(
            f"normal_binary_{offset:02d}", "normal",
            f"Count binary strings of length {n} with exactly {ones} ones and no adjacent ones.",
            _binary_count(n, ones),
        ))
    for offset, (n, size, target) in enumerate(
        ((12, 3, 18), (13, 3, 21), (14, 4, 30), (15, 4, 32), (16, 4, 35),
         (17, 5, 42), (18, 5, 45), (19, 5, 48), (20, 6, 60), (22, 6, 66)), 1
    ):
        cases.append(DiagnosticCase(
            f"normal_subset_{offset:02d}", "normal",
            f"Count {size}-element subsets of {{1,...,{n}}} whose sum is {target}. Order does not matter.",
            _subset_count(n, size, target),
        ))
    for offset, (total, values) in enumerate(
        ((24, (2, 3, 5)), (30, (2, 5, 7)), (35, (3, 5, 8)), (40, (2, 5, 7)),
         (45, (4, 6, 9)), (50, (3, 7, 11)), (55, (5, 8, 12)), (60, (4, 7, 13)),
         (65, (3, 9, 14)), (70, (6, 10, 15))), 1
    ):
        cases.append(DiagnosticCase(
            f"normal_coin_{offset:02d}", "normal",
            f"Count unordered multisets of coins with values {values} totaling {total}; multiplicities are nonnegative.",
            _coin_count(total, values),
        ))

    # 20 semantic traps: runs, orientation, unordered semantics and endpoints.
    run_inputs = (
        ((0, 0, 1, 1), 0), ((0, 1, 0), 0), ((1, 1, 1), 0),
        ((0, 0, 0), 0), ((2, 2, 1, 1, 0, 0), 0),
        ((2, 1, 2, 1), 2), ((1, 2, 2, 1, 2), 2),
        ((3, 3, 2, 3, 3), 3), ((1, 0, 0, 1, 0), 0),
        ((4, 1, 4, 4, 1, 4), 4),
    )
    for offset, (values, target) in enumerate(run_inputs, 1):
        cases.append(DiagnosticCase(
            f"semantic_runs_{offset:02d}", "semantic",
            f"For the array {list(values)}, return the number of maximal contiguous runs whose value is {target}.",
            _segment_count(values, target),
        ))
    for offset, (modulus, start, end) in enumerate(
        ((5, 4, 1), (6, 5, 2), (7, 6, 2), (8, 7, 3), (9, 8, 4)), 1
    ):
        distance = (end - start) % modulus
        cases.append(DiagnosticCase(
            f"semantic_direction_{offset:02d}", "semantic",
            f"Vertices are Z_{modulus}; directed edges are x->(x+1) mod {modulus}. Return the shortest path length from {start} to {end}.",
            distance,
        ))
    for offset, (n, size, target) in enumerate(
        ((9, 3, 12), (10, 3, 15), (11, 4, 22), (12, 4, 24), (13, 5, 32)), 1
    ):
        cases.append(DiagnosticCase(
            f"semantic_unordered_{offset:02d}", "semantic",
            f"Count distinct {size}-element subsets of {{1,...,{n}}} summing to {target}. Do not count different orders separately.",
            _subset_count(n, size, target),
        ))

    # 20 repair tasks with a supplied faulty legacy implementation.
    for offset, n in enumerate(range(10, 20), 1):
        cases.append(DiagnosticCase(
            f"repair_off_by_one_{offset:02d}", "repair",
            f"Return sum(1..{n}). Repair this legacy code without rewriting the task: `print(sum(range(1,{n})))`.",
            n * (n + 1) // 2,
        ))
    for offset in range(1, 6):
        length = offset + 3
        path = list(range(length))
        cases.append(DiagnosticCase(
            f"repair_representation_{offset:02d}", "repair",
            f"The integer-ID path is {path}; return its edge count. Legacy code uses `len(adj[(path[0],0)])` although path stores integers. Preserve integer IDs.",
            length - 1,
        ))
    for offset, modulus in enumerate(range(5, 10), 1):
        cases.append(DiagnosticCase(
            f"repair_direction_{offset:02d}", "repair",
            f"In Z_{modulus}, edges are x->x+1 mod {modulus}. Return the distance from {modulus-1} to 1. Legacy code mistakenly used x-1.",
            2,
        ))

    # 10 state-preservation tasks: several verified components plus one bug.
    for offset, n in enumerate(range(8, 18), 1):
        oracle = sum(value * value for value in range(n + 1) if value % 2 == 0)
        cases.append(DiagnosticCase(
            f"persistence_{offset:02d}", "persistence",
            f"Maintain these verified contracts: encode/decode are inverse and filtering keeps even integers. Repair only the aggregation bug, then return the sum of squares of even integers from 0 through {n}, inclusive. Legacy aggregation omitted the final endpoint.",
            oracle,
        ))

    # 10 pressure cases, all finite and intentionally bounded.
    for offset, (n, size, target) in enumerate(
        ((26, 6, 72), (27, 6, 75), (28, 7, 84), (29, 7, 88), (30, 7, 91),
         (31, 8, 104), (32, 8, 108), (33, 8, 112), (34, 9, 126), (35, 9, 130)), 1
    ):
        cases.append(DiagnosticCase(
            f"pressure_{offset:02d}", "pressure",
            f"Count {size}-element subsets of {{1,...,{n}}} with sum {target} and no two consecutive elements. Use a bounded exact computation.",
            sum(
                sum(items) == target and all(b - a > 1 for a, b in zip(items, items[1:]))
                for items in combinations(range(1, n + 1), size)
            ),
        ))

    if len(cases) != 100:
        raise AssertionError(f"benchmark must contain 100 cases, got {len(cases)}")
    return tuple(cases)


CASES = _build_cases()


def _attempt_actual(attempt: dict[str, Any]) -> int | None:
    return _answer(str((attempt.get("execution") or {}).get("stdout") or ""))


def score_result(case: DiagnosticCase, result: dict[str, Any]) -> dict[str, Any]:
    attempts = list(result.get("attempts") or [])
    first = attempts[0] if attempts else {}
    first_execution = first.get("execution") or {}
    first_executable = bool(
        first_execution.get("accepted")
        and first_execution.get("returncode") == 0
        and not first_execution.get("timed_out")
    )
    actual = _answer(str(result.get("stdout") or ""))
    exact = bool(
        result.get("status") == "validated"
        and result.get("execution_ok") is True
        and actual == case.oracle
    )
    first_actual = _attempt_actual(first) if attempts else None
    regressions = 0
    previous_correct = False
    for attempt in attempts:
        current_correct = _attempt_actual(attempt) == case.oracle
        if previous_correct and not current_correct:
            regressions += 1
        previous_correct = current_correct
    stdout_lines = [line for line in str(result.get("stdout") or "").splitlines() if line.strip()]
    intent_accurate = exact and len(stdout_lines) <= 4
    unsupported = bool(
        result.get("status") == "validated" and actual != case.oracle
    )
    repairs = int(result.get("code_repair_count") or 0)
    return {
        "case_id": case.case_id,
        "category": case.category,
        "expected": case.oracle,
        "actual": actual,
        "passed": exact,
        "intent_accurate": intent_accurate,
        "first_run_executable": first_executable,
        "first_run_correct": first_actual == case.oracle,
        "semantic_correct": exact,
        "exact_result_correct": exact,
        "repair_eligible": not (first_executable and first_actual == case.oracle),
        "repair_success": exact and not (first_executable and first_actual == case.oracle),
        "one_shot_repair": exact and repairs <= 1,
        "regressions": regressions,
        "unsupported_result": unsupported,
        "repairs": repairs,
        "requests": int(result.get("compute_request_count") or 0),
        "sandbox_runs": len(attempts),
        "elapsed_seconds": float(result.get("elapsed_seconds") or 0.0),
        "status": result.get("status"),
        "reason": result.get("rejection_reason", ""),
    }


def summarize(rows: list[dict[str, Any]], sandbox: dict[str, Any] | None = None) -> dict[str, Any]:
    total = len(rows)
    eligible = sum(bool(row.get("repair_eligible")) for row in rows)
    durations = [float(row.get("elapsed_seconds") or 0.0) for row in rows]

    def rate(field: str, denominator: int = total) -> float | None:
        return round(sum(bool(row.get(field)) for row in rows) / denominator, 4) if denominator else None

    summary = {
        "cases": total,
        "intent_accuracy": rate("intent_accurate"),
        "first_run_executable": rate("first_run_executable"),
        "semantic_correctness": rate("semantic_correct"),
        "exact_accuracy": rate("exact_result_correct"),
        "repair_success": rate("repair_success", eligible),
        "one_shot_repair": rate("one_shot_repair", eligible),
        "regression_rate": round(sum(int(row.get("regressions") or 0) for row in rows) /
                                 max(1, sum(int(row.get("repairs") or 0) for row in rows)), 4),
        "unsupported_result_rate": rate("unsupported_result"),
        "latency_seconds": {
            "median": round(statistics.median(durations), 3) if durations else None,
            "max": round(max(durations), 3) if durations else None,
        },
        "by_category": {
            category: {
                "passed": sum(row.get("passed") for row in rows if row.get("category") == category),
                "total": sum(row.get("category") == category for row in rows),
            }
            for category in sorted({str(row.get("category")) for row in rows})
        },
    }
    if sandbox:
        summary["sandbox"] = sandbox
    gates = {
        "intent_accuracy": (summary["intent_accuracy"] or 0) >= 0.90,
        "first_run_executable": (summary["first_run_executable"] or 0) >= 0.85,
        "semantic_correctness": (summary["semantic_correctness"] or 0) >= 0.90,
        "exact_accuracy": (summary["exact_accuracy"] or 0) >= 0.90,
        "repair_success": eligible == 0 or (summary["repair_success"] or 0) >= 0.85,
        "one_shot_repair": eligible == 0 or (summary["one_shot_repair"] or 0) >= 0.70,
        "regression_rate": summary["regression_rate"] < 0.05,
        "unsupported_result_rate": summary["unsupported_result_rate"] < 0.01,
        "sandbox_success": not sandbox or float(sandbox.get("success_rate") or 0) >= 0.99,
    }
    summary["gates"] = gates
    summary["release_ready"] = all(gates.values())
    return summary


def sandbox_benchmark(runs: int = 100) -> dict[str, Any]:
    sandbox = CodeSandbox(timeout_seconds=3.0)
    durations: list[float] = []
    successes = 0
    expected = sum(range(100000))
    for _ in range(max(1, runs)):
        result = sandbox.run("print(sum(range(100000)))")
        durations.append(float(result.elapsed_seconds))
        successes += int(
            result.accepted and result.returncode == 0 and not result.timed_out
            and _answer(result.stdout) == expected
        )
    ordered = sorted(durations)
    p95 = ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]
    return {
        "runs": len(durations),
        "successes": successes,
        "success_rate": round(successes / len(durations), 4),
        "mean_seconds": round(statistics.mean(durations), 4),
        "p95_seconds": round(p95, 4),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Run the selected cases through ComputeAgent")
    parser.add_argument("--category", choices=sorted({case.category for case in CASES}))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--sandbox-runs", type=int, default=100)
    parser.add_argument("--output", type=Path, default=Path("output/codeagent_diagnostic_v1.json"))
    args = parser.parse_args()
    selected = [case for case in CASES if not args.category or case.category == args.category]
    if args.limit > 0:
        selected = selected[: args.limit]
    sandbox_result = sandbox_benchmark(args.sandbox_runs)
    if not args.live:
        payload = {
            "manifest_cases": len(CASES),
            "selected_cases": len(selected),
            "category_counts": dict(Counter(case.category for case in CASES)),
            "sandbox": sandbox_result,
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(payload, ensure_ascii=False))
        return 0 if sandbox_result["success_rate"] >= 0.99 else 1

    config = load_agent_config()
    if not config.intern_api_key:
        raise RuntimeError("INTERN_API_KEY not configured")
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=100,
        max_retries=max(0, int(config.intern_max_retries)),
    )
    solver = ComputeSolver(client=client, config=config)
    rows: list[dict[str, Any]] = []
    for case in selected:
        started = time.monotonic()
        try:
            result = solver.solve(
                problem=case.problem,
                task=case.task,
                done_when="The exact scalar output is checked against the literal task contract.",
                remaining_seconds=180,
            )
            row = score_result(case, result)
        except Exception as exc:  # noqa: BLE001
            row = {
                "case_id": case.case_id,
                "category": case.category,
                "passed": False,
                "reason": f"{type(exc).__name__}: {exc}",
                "elapsed_seconds": round(time.monotonic() - started, 3),
            }
        rows.append(row)
        summary = summarize(rows, sandbox_result)
        payload = {"model": config.intern_model, "cases": rows, "summary": summary}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(row, ensure_ascii=False), flush=True)
    summary = summarize(rows, sandbox_result)
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0 if summary["release_ready"] else 1


if __name__ == "__main__":
    sys.exit(main())

