"""Sequential live benchmark for the bounded ComputeAgent workflow."""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys
import time
from typing import Any, Callable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import InternChatClient  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.compute_agent import (  # noqa: E402
    ComputeWorkflow,
)


RESULT_RE = re.compile(r"\bRESULT\s*=\s*(-?\d+)\b", re.IGNORECASE)
def prime_count(limit: int) -> int:
    sieve = bytearray(b"\x01") * (limit + 1)
    sieve[:2] = b"\x00\x00"
    for value in range(2, int(limit**0.5) + 1):
        if sieve[value]:
            sieve[value * value : limit + 1 : value] = b"\x00" * (
                (limit - value * value) // value + 1
            )
    return sum(sieve)


def coin_change(amount: int, coins: list[int]) -> int:
    ways = [0] * (amount + 1)
    ways[0] = 1
    for coin in coins:
        for total in range(coin, amount + 1):
            ways[total] += ways[total - coin]
    return ways[amount]


def obstacle_paths(size: int) -> int:
    ways = [[0] * size for _ in range(size)]
    ways[0][0] = 1
    for row in range(size):
        for col in range(size):
            if (row, col) != (0, 0) and (3 * row + 5 * col) % 17 == 0:
                continue
            if row:
                ways[row][col] += ways[row - 1][col]
            if col:
                ways[row][col] += ways[row][col - 1]
    return ways[-1][-1]


def digit_dp(limit: int, target_sum: int, modulus: int) -> int:
    digits = [int(ch) for ch in str(limit)]
    states = {(0, 0, True): 1}
    for upper in digits:
        nxt: dict[tuple[int, int, bool], int] = defaultdict(int)
        for (digit_sum, residue, tight), count in states.items():
            for digit in range((upper if tight else 9) + 1):
                new_sum = digit_sum + digit
                if new_sum <= target_sum:
                    nxt[(new_sum, (10 * residue + digit) % modulus, tight and digit == upper)] += count
        states = nxt
    return sum(
        count
        for (digit_sum, residue, _tight), count in states.items()
        if digit_sum == target_sum and residue == 0
    )


def shortest_path() -> int:
    import heapq

    edges = [
        (0, 1, 9), (0, 2, 3), (0, 5, 20), (1, 3, 7), (1, 6, 18),
        (2, 1, 2), (2, 4, 8), (2, 5, 6), (3, 7, 5), (4, 3, 1),
        (4, 7, 9), (4, 8, 11), (5, 4, 2), (5, 8, 7), (5, 9, 15),
        (6, 10, 4), (7, 6, 3), (7, 10, 8), (8, 7, 2), (8, 11, 6),
        (9, 8, 1), (9, 12, 7), (10, 13, 5), (11, 10, 2), (11, 14, 9),
        (12, 11, 3), (12, 14, 4), (13, 14, 2), (3, 9, 14), (6, 12, 10),
    ]
    graph: list[list[tuple[int, int]]] = [[] for _ in range(15)]
    for source, target, weight in edges:
        graph[source].append((target, weight))
    dist = [10**18] * 15
    dist[0] = 0
    queue = [(0, 0)]
    while queue:
        current, vertex = heapq.heappop(queue)
        if current != dist[vertex]:
            continue
        for target, weight in graph[vertex]:
            candidate = current + weight
            if candidate < dist[target]:
                dist[target] = candidate
                heapq.heappush(queue, (candidate, target))
    return dist[14]


def recurrence_value(index: int, modulus: int) -> int:
    values = [2, 5, 17]
    for _ in range(3, index + 1):
        values.append((7 * values[-1] - 10 * values[-2] + 3 * values[-3]) % modulus)
        if len(values) > 3:
            values.pop(0)
    return values[index] if index < 3 else values[-1]


def subset_count(values: list[int], target: int) -> int:
    ways = [0] * (target + 1)
    ways[0] = 1
    for value in values:
        for total in range(target, value - 1, -1):
            ways[total] += ways[total - value]
    return ways[target]


def modular_triples(bound: int, modulus: int) -> int:
    freq: dict[int, int] = defaultdict(int)
    for value in range(bound):
        freq[pow(value, 3, modulus)] += 1
    answer = 0
    for left, left_count in freq.items():
        for middle, middle_count in freq.items():
            answer += left_count * middle_count * freq.get((-left - middle) % modulus, 0)
    return answer


def binary_strings(length: int, ones: int) -> int:
    states = {(0, 0): 1}
    for _ in range(length):
        nxt: dict[tuple[int, int], int] = defaultdict(int)
        for (used, run), count in states.items():
            nxt[(used, 0)] += count
            if used < ones and run < 2:
                nxt[(used + 1, run + 1)] += count
        states = nxt
    return sum(count for (used, _run), count in states.items() if used == ones)


def bounded_dyck(semilength: int, max_height: int) -> int:
    states = {(0, 0): 1}
    for _ in range(2 * semilength):
        nxt: dict[tuple[int, int], int] = defaultdict(int)
        for (height, opens), count in states.items():
            if opens < semilength and height < max_height:
                nxt[(height + 1, opens + 1)] += count
            closes = (_ + 1) - opens
            if height > 0 and closes <= semilength:
                nxt[(height - 1, opens)] += count
        states = nxt
    return states.get((0, semilength), 0)


def cases() -> list[dict[str, Any]]:
    subset_values = [4, 7, 9, 11, 13, 16, 18, 21, 24, 27, 29, 31, 34, 36, 39, 42, 44, 47, 49, 52, 54, 57, 59, 61]
    edge_text = "[(0,1,9),(0,2,3),(0,5,20),(1,3,7),(1,6,18),(2,1,2),(2,4,8),(2,5,6),(3,7,5),(4,3,1),(4,7,9),(4,8,11),(5,4,2),(5,8,7),(5,9,15),(6,10,4),(7,6,3),(7,10,8),(8,7,2),(8,11,6),(9,8,1),(9,12,7),(10,13,5),(11,10,2),(11,14,9),(12,11,3),(12,14,4),(13,14,2),(3,9,14),(6,12,10)]"
    common = (
        "Use exact deterministic Python. Print exactly one final line RESULT=<integer>. "
        "Do not hardcode the answer."
    )
    return [
        {"id": "prime_sieve", "problem": "Count the primes not exceeding 200000.", "task": "Implement a sieve and compute the exact number of primes p with 2 <= p <= 200000.", "constraints": common, "expected": prime_count(200000)},
        {"id": "coin_change", "problem": "Count unordered coin multisets of total value 300 using denominations 1, 3, 7, and 12 with unlimited repetition.", "task": "Use one-dimensional dynamic programming to count each unordered multiset exactly once.", "constraints": common, "expected": coin_change(300, [1, 3, 7, 12])},
        {"id": "grid_paths", "problem": "On a 25 by 25 vertex grid indexed 0..24 in each coordinate, move only right or down from (0,0) to (24,24). Every non-start vertex (r,c) with (3r+5c) divisible by 17 is blocked.", "task": "Count exact valid paths, treating (24,24) as blocked if and only if it satisfies the stated rule.", "constraints": common, "expected": obstacle_paths(25)},
        {"id": "digit_dp", "problem": "Count integers n with 0 <= n <= 10^12, decimal digit sum 37, and n divisible by 17.", "task": "Use digit DP with tightness, digit sum, and residue states; count leading-zero representations only once per integer.", "constraints": common, "expected": digit_dp(10**12, 37, 17)},
        {"id": "dijkstra", "problem": f"A directed weighted graph has vertices 0..14 and edges {edge_text}.", "task": "Compute the exact shortest-path distance from vertex 0 to vertex 14 using Dijkstra's algorithm.", "constraints": common, "expected": shortest_path()},
        {"id": "linear_recurrence", "problem": "Let F0=2, F1=5, F2=17 and Fn=7F(n-1)-10F(n-2)+3F(n-3) for n>=3.", "task": "Compute F(1000000) modulo 1000000007 using logarithmic-time matrix exponentiation or polynomial recurrence acceleration.", "constraints": common, "expected": recurrence_value(1_000_000, 1_000_000_007)},
        {"id": "subset_sum", "problem": f"For the 24 distinct indexed values {subset_values}, count subsets whose selected values sum to 180.", "task": "Use exact 0/1 subset-sum counting; equal numerical sums from different indexed subsets count separately.", "constraints": common, "expected": subset_count(subset_values, 180)},
        {"id": "modular_triples", "problem": "Count ordered triples (a,b,c) with 0 <= a,b,c < 243 such that a^3+b^3+c^3 is divisible by 729.", "task": "Compute cube-residue frequencies modulo 729 and convolve them to count all ordered triples exactly.", "constraints": common, "expected": modular_triples(243, 729)},
        {"id": "binary_state_dp", "problem": "Count binary strings of length 80 containing exactly 30 ones and no substring 111.", "task": "Use DP over position, ones used, and trailing run of ones.", "constraints": common, "expected": binary_strings(80, 30)},
        {"id": "bounded_dyck", "problem": "Count Dyck words with 25 opening and 25 closing parentheses whose prefix balance is never negative and never exceeds 8.", "task": "Use an exact finite-state DP and count all such words.", "constraints": common, "expected": bounded_dyck(25, 8)},
    ]


def extract_answer(result: dict[str, Any]) -> int | None:
    for field in (result.get("stdout"), result.get("result")):
        match = RESULT_RE.search(str(field or ""))
        if match:
            return int(match.group(1))
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--case",
        action="append",
        dest="case_ids",
        help="Run only the named case; repeat to select several cases.",
    )
    args = parser.parse_args()
    output_dir = args.output.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    benchmark_cases = cases()
    if args.case_ids:
        selected = set(args.case_ids)
        benchmark_cases = [
            case for case in benchmark_cases if case["id"] in selected
        ]
        missing = selected - {case["id"] for case in benchmark_cases}
        if missing:
            parser.error(f"unknown case(s): {', '.join(sorted(missing))}")
    api_events: list[dict[str, Any]] = []
    active_case = {"id": ""}

    def on_event(event_type: str, content: dict[str, Any]) -> None:
        event = {
            "case_id": active_case["id"],
            "event_type": event_type,
            "observed_at": time.time(),
            "content": content,
        }
        api_events.append(event)
        with (output_dir / "api.events.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")

    config = load_agent_config()
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=config.intern_timeout_seconds,
        max_retries=config.intern_max_retries,
        event_callback=on_event,
    )
    workflow = ComputeWorkflow(client=client, config=config)
    records: list[dict[str, Any]] = []
    benchmark_started = time.monotonic()

    for index, case in enumerate(benchmark_cases, start=1):
        active_case["id"] = case["id"]
        print(f"[{index}/{len(benchmark_cases)}] START {case['id']}", flush=True)
        event_start = len(api_events)
        started = time.monotonic()
        try:
            result = workflow.run(
                problem=case["problem"],
                task=case["task"],
                done_when=case["constraints"],
                known_context="This is an isolated algorithm benchmark with no prior claims.",
                round_number=index,
                remaining_seconds=300.0,
            )
            error = ""
        except Exception as exc:  # noqa: BLE001
            result = {}
            error = f"{type(exc).__name__}: {exc}"
        elapsed = round(time.monotonic() - started, 3)
        observed = extract_answer(result)
        requests = api_events[event_start:]
        finished_requests = [
            item for item in requests if item["event_type"] == "request_finished"
        ]
        failed_requests = [
            item for item in requests if item["event_type"] == "request_failed"
        ]
        sandbox_seconds = sum(
            float(item.get("elapsed_seconds") or 0.0)
            for item in result.get("events", [])
            if isinstance(item, dict) and item.get("event_type") == "compute_sandbox_executed"
        )
        record = {
            "index": index,
            "case_id": case["id"],
            "expected": case["expected"],
            "observed": observed,
            "correct": observed == case["expected"],
            "workflow_status": result.get("status", "exception" if error else ""),
            "elapsed_seconds": elapsed,
            "model_request_count": len(finished_requests),
            "failed_request_attempts": len(failed_requests),
            "model_request_seconds": round(
                sum(float(item["content"].get("elapsed_seconds") or 0.0) for item in finished_requests),
                3,
            ),
            "sandbox_seconds": round(sandbox_seconds, 3),
            "model_revision_count": int(result.get("model_revision_count") or 0),
            "code_repair_count": int(result.get("code_repair_count") or 0),
            "conversation_message_count": int(result.get("conversation_message_count") or 0),
            "rejection_reason": str(result.get("rejection_reason") or error),
            "validation_summary": str(result.get("validation_summary") or ""),
            "stdout": str(result.get("stdout") or ""),
            "modeling_result": str(result.get("modeling_result") or ""),
            "code": str(result.get("code") or ""),
            "workflow_events": list(result.get("events") or []),
        }
        records.append(record)
        with (output_dir / "results.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(
            f"[{index}/{len(benchmark_cases)}] END {case['id']} "
            f"status={record['workflow_status']} "
            f"correct={record['correct']} elapsed={elapsed}s requests={record['model_request_count']} "
            f"repairs={record['code_repair_count']} revisions={record['model_revision_count']}",
            flush=True,
        )

    elapsed_total = round(time.monotonic() - benchmark_started, 3)
    successful = [
        item
        for item in records
        if item["workflow_status"] in {"executed", "validated"}
    ]
    correct = [item for item in records if item["correct"]]
    stability_rate = len(successful) / len(records)
    correctness_rate = len(correct) / len(records)
    summary = {
        "case_count": len(records),
        "completed_count": len(successful),
        "correct_count": len(correct),
        "stability_rate": stability_rate,
        "correctness_rate": correctness_rate,
        "stability_gate_90": stability_rate >= 0.9,
        "correctness_gate_90": correctness_rate >= 0.9,
        "total_elapsed_seconds": elapsed_total,
        "mean_elapsed_seconds": round(sum(item["elapsed_seconds"] for item in records) / len(records), 3),
        "total_model_requests": sum(item["model_request_count"] for item in records),
        "total_failed_request_attempts": sum(item["failed_request_attempts"] for item in records),
        "total_code_repairs": sum(item["code_repair_count"] for item in records),
        "total_model_revisions": sum(item["model_revision_count"] for item in records),
        "cases": [
            {
                "case_id": item["case_id"],
                "status": item["workflow_status"],
                "correct": item["correct"],
                "elapsed_seconds": item["elapsed_seconds"],
                "requests": item["model_request_count"],
                "repairs": item["code_repair_count"],
                "revisions": item["model_revision_count"],
                "rejection_reason": item["rejection_reason"],
            }
            for item in records
        ],
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return 0 if stability_rate >= 0.9 and correctness_rate >= 0.9 else 1


if __name__ == "__main__":
    raise SystemExit(main())
