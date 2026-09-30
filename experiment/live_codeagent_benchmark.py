"""Live Intern CodeAgent benchmark with independent finite-task oracles.

Run from the repository root: python -m experiment.live_codeagent_benchmark
The model sees only the task; the oracle is evaluated locally after the run.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations, product
from math import comb
import argparse
import math
from pathlib import Path
import json
import re
import statistics
import sys

from llm_client import InternChatClient
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import ComputeSolver
from math_agent.agent_algorithms.config import load_agent_config


@dataclass(frozen=True)
class Case:
    name: str
    problem: str
    oracle: object


def _coin_oracle() -> int:
    return sum(2 * a + 5 * b + 7 * c == 40
               for a in range(21) for b in range(9) for c in range(6))


def _graph_oracle() -> int:
    edges = {0: (1, 2), 1: (3, 4), 2: (4,), 3: (5,),
             4: (5,), 5: (6,), 6: ()}
    queue = deque([(0, 0)])
    seen = {0}
    while queue:
        node, distance = queue.popleft()
        if node == 6:
            return distance
        for next_node in edges[node]:
            if next_node not in seen:
                seen.add(next_node)
                queue.append((next_node, distance + 1))
    raise AssertionError("unreachable")


def _digits_oracle() -> int:
    states = {(0, -1): 1}
    for _ in range(6):
        next_states: dict[tuple[int, int], int] = {}
        for (total, previous), count in states.items():
            for digit in range(1 if previous == -1 else 0, 10):
                if digit == previous or total + digit > 17:
                    continue
                key = (total + digit, digit)
                next_states[key] = next_states.get(key, 0) + count
        states = next_states
    return sum(count for (total, _), count in states.items() if total == 17)


def _hamilton_oracle() -> int:
    vertices = [(x, y) for x in range(3) for y in range(3)]
    index = {vertex: i for i, vertex in enumerate(vertices)}
    edges = {index[x, y]: [index[(x + 1) % 3, y]] +
             [index[x, v] for v in (y - 1, y + 1) if 0 <= v < 3]
             for x, y in vertices}

    def dfs(node: int, visited: int) -> int:
        if visited == (1 << len(vertices)) - 1:
            return int(vertices[node][1] == 0)
        return sum(dfs(neighbor, visited | (1 << neighbor))
                   for neighbor in edges[node] if not visited & (1 << neighbor))

    start = index[0, 2]
    return dfs(start, 1 << start)


CASES = (
    Case("fibonacci", "Compute F(93) exactly, where F(0)=0, F(1)=1 and F(n)=F(n-1)+F(n-2).", 12200160415121876738),
    Case("binomial", "Compute the exact number of 12-element subsets of a set of 35 labeled elements.", comb(35, 12)),
    Case("coin_dp", "Count unordered multisets of coins of values 2, 5, 7 whose total is 40; unlimited coins of each kind.", _coin_oracle()),
    Case("binary_enumeration", "Count binary strings of length 12 with exactly five 1s and no adjacent 1s.", sum(sum(bits) == 5 and all(a + b <= 1 for a, b in zip(bits, bits[1:])) for bits in product((0, 1), repeat=12))),
    Case("directed_graph", "For directed edges 0->1, 0->2, 1->3, 1->4, 2->4, 3->5, 4->5, 5->6, find the shortest directed path length from 0 to 6.", _graph_oracle()),
    Case("subset_constraints", "Count 5-element subsets of {1,...,24} with sum 46 and no pair of consecutive elements.", sum(sum(s) == 46 and all(b - a > 1 for a, b in zip(s, s[1:])) for s in combinations(range(1, 25), 5))),
    Case("recurrence", "Given a(0)=1, a(1)=2, a(n)=3a(n-1)-2a(n-2) for n>=2, calculate a(35) exactly.", 2**35),
    Case("digit_dp", "Count six-digit positive integers whose decimal digits sum to 17 and whose adjacent digits are unequal.", _digits_oracle()),
    Case("exact_fraction", "Compute the reduced numerator of the exact rational sum of 1/(k(k+1)) for k from 1 to 1000.", sum((Fraction(1, k * (k + 1)) for k in range(1, 1001)), Fraction(0)).numerator),
    Case("debug_representation", "Repair this Python code, preserving integer vertex IDs and the graph. Return the number of edges in the path. Code: adj={0:[1],1:[2],2:[3],3:[]}; path=[0,1,2,3]; assert all(b in adj[a] for a,b in zip(path,path[1:])); print(len(adj[(path[0],0)]))  # raises KeyError because path stores integer IDs.", 3),
    Case("hamilton_cycle_graph", "In a directed graph with vertices (x,y), x in Z_3, y in {0,1,2}, horizontal edges (x,y)->(x+1 mod 3,y) and vertical edges (x,y)<->(x,y+1) for adjacent rows, count Hamilton paths visiting all nine vertices exactly once, starting at (0,2), ending at any vertex with y=0. Different vertex sequences count separately.", _hamilton_oracle()),
    Case("numeric_quadrature", "Use the midpoint rule with exactly 4096 equal intervals for integral sin(x) from x=0 to x=pi. Compute the estimate numerically and return the nearest integer to 10^8 times the estimate.", round(10**8 * math.pi / (4096 * math.sin(math.pi / (2 * 4096))))),
)


def _answer(stdout: str) -> int | None:
    lines = str(stdout or "").strip().splitlines()
    if not lines:
        return None
    final = lines[-1].strip()
    labeled = re.fullmatch(r"(?:answer|result|count|total)\s*[:=]\s*(-?\d+)", final, re.I)
    if labeled:
        return int(labeled.group(1))
    return int(final) if re.fullmatch(r"-?\d+", final) else None


def _score_attempts(attempts: list[dict[str, object]], oracle: object) -> dict[str, object]:
    first = attempts[0] if attempts else {}
    execution = first.get("execution") or {}
    validation = first.get("validation") or {}
    first_actual = _answer(str(execution.get("stdout") or ""))
    first_correct = bool(
        execution.get("accepted") and execution.get("returncode") == 0
        and not execution.get("timed_out") and first_actual == oracle
    )
    signatures = [
        str((attempt.get("validation") or {}).get("failure_signature") or "")
        for attempt in attempts
    ]
    return {
        "first_run_correct": first_correct,
        "first_run_verified": first_correct and validation.get("status") == "PASS",
        "first_run_actual": first_actual,
        "repeated_failure_pairs": sum(
            bool(previous and previous == current)
            for previous, current in zip(signatures, signatures[1:])
        ),
    }


def _summary(rows: list[dict[str, object]]) -> dict[str, object]:
    total = len(rows)
    passed = sum(bool(row.get("passed")) for row in rows)
    first = sum(bool(row.get("first_run_correct")) for row in rows)
    first_verified = sum(bool(row.get("first_run_verified")) for row in rows)
    recovered = sum(bool(row.get("passed")) and not row.get("first_run_correct") for row in rows)
    durations = sorted(float(row["elapsed_seconds"]) for row in rows if "elapsed_seconds" in row)

    def percentile(p: float) -> float | None:
        if not durations:
            return None
        i = (len(durations) - 1) * p
        low, high = math.floor(i), math.ceil(i)
        return round(durations[low] + (durations[high] - durations[low]) * (i - low), 2)

    return {
        "final_success": {"passed": passed, "total": total, "rate": passed / total if total else None},
        "first_run_success": {"passed": first, "total": total, "rate": first / total if total else None},
        "first_run_verified": {"passed": first_verified, "total": total,
                               "rate": first_verified / total if total else None},
        "recovery": {"passed": recovered, "eligible": total - first,
                     "rate": recovered / (total - first) if total > first else None},
        "repeated_failure_pairs": sum(int(row.get("repeated_failure_pairs") or 0) for row in rows),
        "latency_seconds": {"median": round(statistics.median(durations), 2) if durations else None,
                            "p90": percentile(0.9), "p95": percentile(0.95)},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", choices=[case.name for case in CASES])
    parser.add_argument("--output", type=Path, help="Write this run to a separate result file")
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
    output = args.output or Path("output") / (
        "live_codeagent_diagnostics.json" if args.only else "live_codeagent_benchmark.json"
    )
    for case in selected:
        try:
            result = solver.solve(
                problem=case.problem,
                task="Compute only the requested value using a finite Python program. "
                     "Print its final exact integer as 'answer = <integer>'.",
                done_when="The printed exact integer is verified against the original constraints.",
                remaining_seconds=270,
            )
            actual = _answer(str(result.get("stdout") or ""))
            passed = (result.get("status") == "validated"
                      and result.get("execution_ok") is True
                      and actual == case.oracle)
            row = {
                "name": case.name, "passed": passed, "expected": case.oracle,
                "actual": actual, "status": result.get("status"),
                "reason": result.get("rejection_reason", ""),
                "requests": result.get("compute_request_count"),
                "repairs": result.get("code_repair_count"),
                "sandbox_runs": len(result.get("attempts") or []),
                "elapsed_seconds": round(result.get("elapsed_seconds") or 0, 2),
                **_score_attempts(result.get("attempts") or [], case.oracle),
                "attempt_diagnostics": [
                    {
                        "code": attempt.get("code", ""),
                        "stdout": attempt.get("execution", {}).get("stdout", "")[:600],
                        "stderr": attempt.get("execution", {}).get("stderr", "")[:1500],
                        "validation": attempt.get("validation", {}),
                    }
                    for attempt in result.get("attempts") or []
                ],
            }
        except Exception as exc:
            row = {"name": case.name, "passed": False,
                   "reason": f"{type(exc).__name__}: {str(exc)[:300]}",
                   "error_category": str(getattr(exc, "error_category", "") or ""),
                   "retryable": bool(getattr(exc, "retryable", False)),
                   "cause": str(getattr(exc, "__cause__", "") or "")[:1000]}
        rows.append(row)
        print(json.dumps({key: value for key, value in row.items()
                          if key != "attempt_diagnostics"}, ensure_ascii=False), flush=True)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({"model": config.intern_model, "cases": rows,
                                      "summary": _summary(rows)},
                                     indent=2, ensure_ascii=False), encoding="utf-8")
    summary = _summary(rows)
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0 if (summary["final_success"]["rate"] or 0) > 0.9 else 1


if __name__ == "__main__":
    sys.exit(main())
