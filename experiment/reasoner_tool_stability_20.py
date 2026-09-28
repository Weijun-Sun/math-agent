"""Live stability benchmark for ReasonerAgent tool-calling behavior."""

from __future__ import annotations

from collections import defaultdict
from math import comb, gcd
import json
from pathlib import Path
import re
import sys
import time
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import InternChatClient  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.reason_agent import ReasonerAgent  # noqa: E402


OUTPUT_DIR = PROJECT_ROOT / "output" / "reasoner_tool_stability_20_20260910"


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


def obstacle_paths(size: int, modulus: int = 17) -> int:
    ways = [[0] * size for _ in range(size)]
    ways[0][0] = 1
    for row in range(size):
        for col in range(size):
            if (row, col) != (0, 0) and (3 * row + 5 * col) % modulus == 0:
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


def shortest_path(edges: list[tuple[int, int, int]], vertex_count: int, start: int, end: int) -> int:
    import heapq

    graph: list[list[tuple[int, int]]] = [[] for _ in range(vertex_count)]
    for source, target, weight in edges:
        graph[source].append((target, weight))
    dist = [10**18] * vertex_count
    dist[start] = 0
    queue = [(0, start)]
    while queue:
        current, vertex = heapq.heappop(queue)
        if current != dist[vertex]:
            continue
        for target, weight in graph[vertex]:
            candidate = current + weight
            if candidate < dist[target]:
                dist[target] = candidate
                heapq.heappush(queue, (candidate, target))
    return dist[end]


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
    for step in range(2 * semilength):
        nxt: dict[tuple[int, int], int] = defaultdict(int)
        for (height, opens), count in states.items():
            if opens < semilength and height < max_height:
                nxt[(height + 1, opens + 1)] += count
            closes_used = step - opens
            if height > 0 and closes_used < semilength:
                nxt[(height - 1, opens)] += count
        states = nxt
    return states.get((0, semilength), 0)


def derangements(n: int) -> int:
    a, b = 1, 0
    if n == 0:
        return a
    if n == 1:
        return b
    for k in range(2, n + 1):
        a, b = b, (k - 1) * (a + b)
    return b


def lattice_paths_3d(total: int, a: int, b: int, c: int) -> int:
    if a + b + c != total:
        return 0
    return comb(total, a) * comb(total - a, b)


def count_coprime_pairs(limit: int) -> int:
    return sum(1 for a in range(1, limit + 1) for b in range(1, limit + 1) if gcd(a, b) == 1)


def partition_bounded(total: int, max_part: int) -> int:
    ways = [0] * (total + 1)
    ways[0] = 1
    for part in range(1, max_part + 1):
        for value in range(part, total + 1):
            ways[value] += ways[value - part]
    return ways[total]


def tilings_2xn(n: int) -> int:
    a, b = 1, 1
    for _ in range(2, n + 1):
        a, b = b, a + b
    return b if n else a


def no_adjacent_subsets(n: int, k: int) -> int:
    return comb(n - k + 1, k)


def cases() -> list[dict[str, Any]]:
    graph_edges = [
        (0, 1, 9), (0, 2, 3), (0, 5, 20), (1, 3, 7), (1, 6, 18),
        (2, 1, 2), (2, 4, 8), (2, 5, 6), (3, 7, 5), (4, 3, 1),
        (4, 7, 9), (4, 8, 11), (5, 4, 2), (5, 8, 7), (5, 9, 15),
        (6, 10, 4), (7, 6, 3), (7, 10, 8), (8, 7, 2), (8, 11, 6),
        (9, 8, 1), (9, 12, 7), (10, 13, 5), (11, 10, 2), (11, 14, 9),
        (12, 11, 3), (12, 14, 4), (13, 14, 2), (3, 9, 14), (6, 12, 10),
    ]
    values = [4, 7, 9, 11, 13, 16, 18, 21, 24, 27, 29, 31, 34, 36, 39, 42, 44, 47, 49, 52, 54, 57, 59, 61]
    return [
        {"id": "01_prime_count", "problem": "Count the primes p satisfying 2 <= p <= 100000.", "expected": prime_count(100000)},
        {"id": "02_coin_change", "problem": "Count unordered coin multisets of total value 300 using denominations 1, 3, 7, and 12 with unlimited repetition.", "expected": coin_change(300, [1, 3, 7, 12])},
        {"id": "03_grid_paths", "problem": "A 25 by 25 lattice of intersections is labelled by row and column 0 through 24. Walk from the northwest corner to the southeast corner, only south or east. All non-start intersections where 3r+5c is a multiple of 17 are unusable. Count the walks.", "expected": obstacle_paths(25)},
        {"id": "04_digit_dp", "problem": "Among whole numbers not bigger than one trillion, count those whose decimal digits add to 37 and which are divisible by 17.", "expected": digit_dp(10**12, 37, 17)},
        {"id": "05_shortest_path", "problem": f"A one-way weighted road map on stops 0..14 has edges {graph_edges}. Find the cheapest route cost from stop 0 to stop 14.", "expected": shortest_path(graph_edges, 15, 0, 14)},
        {"id": "06_recurrence", "problem": "Let F0=2, F1=5, F2=17 and Fn=7F(n-1)-10F(n-2)+3F(n-3) for n>=3. Compute F(1000000) modulo 1000000007.", "expected": recurrence_value(1_000_000, 1_000_000_007)},
        {"id": "07_subset_sum", "problem": f"I have 24 labelled cards carrying these numbers: {values}. Count selections of cards whose values total 180.", "expected": subset_count(values, 180)},
        {"id": "08_modular_triples", "problem": "Count ordered triples (a,b,c) with 0 <= a,b,c < 243 such that a^3+b^3+c^3 is divisible by 729.", "expected": modular_triples(243, 729)},
        {"id": "09_binary_strings", "problem": "Count binary strings of length 80 containing exactly 30 ones and no substring 111.", "expected": binary_strings(80, 30)},
        {"id": "10_bounded_dyck", "problem": "Count Dyck words with 25 opening and 25 closing parentheses whose prefix balance is never negative and never exceeds 8.", "expected": bounded_dyck(25, 8)},
        {"id": "11_derangements", "problem": "How many permutations of 12 labelled objects have no fixed point?", "expected": derangements(12)},
        {"id": "12_3d_lattice", "problem": "Count monotone paths from (0,0,0) to (10,8,7), where each move increases exactly one coordinate by 1.", "expected": lattice_paths_3d(25, 10, 8, 7)},
        {"id": "13_coprime_pairs", "problem": "Count ordered pairs (a,b) with 1 <= a,b <= 250 and gcd(a,b)=1.", "expected": count_coprime_pairs(250)},
        {"id": "14_partitions", "problem": "Count integer partitions of 80 using parts of size at most 9.", "expected": partition_bounded(80, 9)},
        {"id": "15_tilings", "problem": "Count tilings of a 2 by 50 board by dominoes.", "expected": tilings_2xn(50)},
        {"id": "16_no_adjacent", "problem": "Choose 18 numbers from {1,2,...,80} with no two chosen numbers adjacent. Count the choices.", "expected": no_adjacent_subsets(80, 18)},
        {"id": "17_prime_count_2", "problem": "How many primes are at most 200000?", "expected": prime_count(200000)},
        {"id": "18_coin_change_2", "problem": "Count ways to make 500 using unlimited coins of values 2, 5, 11, and 23, where order does not matter.", "expected": coin_change(500, [2, 5, 11, 23])},
        {"id": "19_binary_strings_2", "problem": "Count 0-1 strings of length 60 with exactly 25 ones and no run of three consecutive ones.", "expected": binary_strings(60, 25)},
        {"id": "20_dyck_2", "problem": "A walk has 18 up-steps and 18 down-steps, never goes below 0, and never rises above height 6. Count such walks.", "expected": bounded_dyck(18, 6)},
    ]


def integer_seen(expected: int, *texts: str) -> bool:
    target = str(expected)
    for text in texts:
        if re.search(rf"(?<!\d){re.escape(target)}(?!\d)", str(text or "")):
            return True
    return False


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for path in (OUTPUT_DIR / "results.jsonl", OUTPUT_DIR / "api.events.jsonl"):
        if path.exists():
            path.unlink()

    active_case = {"id": ""}

    def on_event(event_type: str, content: dict[str, Any]) -> None:
        event = {
            "case_id": active_case["id"],
            "event_type": event_type,
            "observed_at": time.time(),
            "content": content,
        }
        with (OUTPUT_DIR / "api.events.jsonl").open("a", encoding="utf-8") as handle:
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
    reasoner = ReasonerAgent(client, config)
    records: list[dict[str, Any]] = []
    started_all = time.monotonic()

    all_cases = cases()
    for index, case in enumerate(all_cases, start=1):
        active_case["id"] = case["id"]
        print(f"[{index}/{len(all_cases)}] START {case['id']}", flush=True)
        started = time.monotonic()
        try:
            response, output, metadata = reasoner.reason(
                str(case["problem"]),
                {
                    # The first-round contract intentionally has no tools.
                    # Routing must be measured from the next turn, after an
                    # assistant modeling artifact has entered the conversation.
                    "used_reasoning_rounds": 1,
                    "reasoning_messages": [
                        {"role": "system", "content": "Solve the problem."},
                        {"role": "user", "content": str(case["problem"])},
                        {
                            "role": "assistant",
                            "content": (
                                "The problem has been read and modeled. The remaining finite "
                                "calculation should be completed exactly."
                            ),
                        },
                    ],
                },
            )
            error = ""
        except Exception as exc:  # noqa: BLE001
            response = None
            output = ""
            metadata = {}
            error = f"{type(exc).__name__}: {exc}"
        elapsed = round(time.monotonic() - started, 3)
        tool_trace = list(metadata.get("tool_trace") or []) if isinstance(metadata, dict) else []
        tool_texts: list[str] = []
        tool_success = False
        for item in tool_trace:
            if not isinstance(item, dict):
                continue
            result = item.get("result") if isinstance(item.get("result"), dict) else {}
            tool_texts.extend(
                [
                    str(result.get("result") or ""),
                    str(result.get("stdout") or ""),
                    str(result.get("validation_summary") or ""),
                ]
            )
            if str(result.get("status") or "").lower() == "success":
                tool_success = True
        expected = int(case["expected"])
        final_has_expected = integer_seen(expected, str(output or ""))
        tool_has_expected = integer_seen(expected, *tool_texts)
        record = {
            "index": index,
            "case_id": case["id"],
            "problem": case["problem"],
            "expected": expected,
            "elapsed_seconds": elapsed,
            "error": error,
            "finish_reason": getattr(response, "finish_reason", "") if response is not None else "",
            "tool_call_count": int(metadata.get("tool_call_count") or 0) if isinstance(metadata, dict) else 0,
            "tool_success": tool_success,
            "tool_has_expected": tool_has_expected,
            "final_has_expected": final_has_expected,
            # Stability is defined at the tool boundary: a valid computation
            # request must return a traceable result in the tool message that
            # is attached to the main conversation. Repeating the integer in
            # the following assistant prose is a separate presentation metric.
            "stable_success": bool(tool_success and tool_has_expected),
            "output": str(output or ""),
            "tool_trace": tool_trace,
        }
        records.append(record)
        with (OUTPUT_DIR / "results.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(
            f"[{index}/{len(all_cases)}] END {case['id']} "
            f"tools={record['tool_call_count']} tool_success={tool_success} "
            f"tool_expected={tool_has_expected} final_expected={final_has_expected} "
            f"elapsed={elapsed}s",
            flush=True,
        )

    summary = {
        "case_count": len(records),
        "tool_request_count": sum(1 for item in records if item["tool_call_count"] > 0),
        "tool_success_count": sum(1 for item in records if item["tool_success"]),
        "tool_expected_count": sum(1 for item in records if item["tool_has_expected"]),
        "final_expected_count": sum(1 for item in records if item["final_has_expected"]),
        "stable_success_count": sum(1 for item in records if item["stable_success"]),
        "unique_obligation_count": len(records),
        "unique_actual_call_count": sum(
            1 for item in records if item["tool_call_count"] > 0
        ),
        "invocation_accuracy": (
            sum(1 for item in records if item["tool_call_count"] > 0) / len(records)
            if records
            else 0.0
        ),
        "tool_stability": (
            sum(1 for item in records if item["stable_success"]) / len(records)
            if records
            else 0.0
        ),
        "tool_result_correctness": (
            sum(1 for item in records if item["tool_has_expected"])
            / sum(1 for item in records if item["tool_success"])
            if any(item["tool_success"] for item in records)
            else 0.0
        ),
        "assistant_repetition_rate": (
            sum(1 for item in records if item["final_has_expected"]) / len(records)
            if records
            else 0.0
        ),
        "total_elapsed_seconds": round(time.monotonic() - started_all, 3),
        "mean_elapsed_seconds": round(sum(item["elapsed_seconds"] for item in records) / len(records), 3),
        "cases": [
            {
                "case_id": item["case_id"],
                "tool_call_count": item["tool_call_count"],
                "tool_success": item["tool_success"],
                "tool_has_expected": item["tool_has_expected"],
                "final_has_expected": item["final_has_expected"],
                "stable_success": item["stable_success"],
                "elapsed_seconds": item["elapsed_seconds"],
                "error": item["error"],
            }
            for item in records
        ],
    }
    (OUTPUT_DIR / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return 0 if summary["tool_stability"] >= 0.9 else 1


if __name__ == "__main__":
    raise SystemExit(main())
