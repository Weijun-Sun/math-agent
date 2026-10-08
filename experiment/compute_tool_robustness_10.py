"""Live robustness benchmark for ComputeAgent from clear to vague tasks."""

from __future__ import annotations

from collections import defaultdict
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
from math_agent.agent_algorithms.agents.thinking.compute_agent import ComputeWorkflow  # noqa: E402


RESULT_RE = re.compile(r"\bRESULT\s*=\s*(-?\d+)\b", re.IGNORECASE)
OUTPUT_DIR = PROJECT_ROOT / "output" / "compute_tool_robustness_10_20260910"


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


def cases() -> list[dict[str, Any]]:
    values = [4, 7, 9, 11, 13, 16, 18, 21, 24, 27, 29, 31, 34, 36, 39, 42, 44, 47, 49, 52, 54, 57, 59, 61]
    edges = "[(0,1,9),(0,2,3),(0,5,20),(1,3,7),(1,6,18),(2,1,2),(2,4,8),(2,5,6),(3,7,5),(4,3,1),(4,7,9),(4,8,11),(5,4,2),(5,8,7),(5,9,15),(6,10,4),(7,6,3),(7,10,8),(8,7,2),(8,11,6),(9,8,1),(9,12,7),(10,13,5),(11,10,2),(11,14,9),(12,11,3),(12,14,4),(13,14,2),(3,9,14),(6,12,10)]"
    common = (
        "Use exact deterministic Python. Print exactly one final line RESULT=<integer>. "
        "If wording is informal, state the natural finite interpretation in the model and compute that."
    )
    return [
        {
            "id": "01_clear_prime_sieve",
            "clarity": "clear",
            "problem": "Count the primes p satisfying 2 <= p <= 100000.",
            "task": "Implement an exact sieve of Eratosthenes and output the count.",
            "constraints": common,
            "expected": prime_count(100000),
        },
        {
            "id": "02_clear_coin_dp",
            "clarity": "clear",
            "problem": "How many unordered multisets of coins with denominations 1, 3, 7, 12 have total value 300?",
            "task": "Use standard coin-change DP where coin order is ignored and repetition is unlimited.",
            "constraints": common,
            "expected": coin_change(300, [1, 3, 7, 12]),
        },
        {
            "id": "03_mild_grid_words",
            "clarity": "mildly_noisy",
            "problem": "A 25 by 25 lattice of intersections is labelled by row and column 0 through 24. Walk from the northwest corner to the southeast corner, only south or east. All non-start intersections where 3r+5c is a multiple of 17 are unusable.",
            "task": "Count the walks. The destination is unusable too if it satisfies the same rule.",
            "constraints": common,
            "expected": obstacle_paths(25),
        },
        {
            "id": "04_mild_digit_words",
            "clarity": "mildly_noisy",
            "problem": "Among whole numbers not bigger than one trillion, count those whose decimal digits add to 37 and which are divisible by 17.",
            "task": "Compute the exact count; use a digit-DP style program if useful.",
            "constraints": common,
            "expected": digit_dp(10**12, 37, 17),
        },
        {
            "id": "05_medium_graph_route",
            "clarity": "medium",
            "problem": f"Here is a one-way weighted road map on stops numbered 0..14: {edges}.",
            "task": "Find the cheapest route cost from stop 0 to stop 14. The triples are (from,to,cost).",
            "constraints": common,
            "expected": shortest_path(),
        },
        {
            "id": "06_medium_recurrence_big_n",
            "clarity": "medium",
            "problem": "Sequence starts 2, 5, 17. After that each term is 7 times the previous, minus 10 times the one before that, plus 3 times the one before that.",
            "task": "Give the millionth term modulo 1000000007. With zero-based indexing F0=2,F1=5,F2=17, the millionth term is F999999.",
            "constraints": common,
            "expected": recurrence_value(999_999, 1_000_000_007),
        },
        {
            "id": "07_noisy_subset_cards",
            "clarity": "noisy",
            "problem": f"I have 24 labelled cards carrying these numbers: {values}. A selection is by card, not just by value. I only care about selections totaling 180.",
            "task": "Count how many selections work. Empty selection is allowed in principle but will not total 180.",
            "constraints": common,
            "expected": subset_count(values, 180),
        },
        {
            "id": "08_noisy_modular_triples",
            "clarity": "noisy",
            "problem": "Take three residues a,b,c below 243. I want the number of ordered triples for which the sum of their cubes vanishes modulo 729.",
            "task": "Interpret below 243 as 0 <= value < 243 and compute the exact ordered count.",
            "constraints": common,
            "expected": modular_triples(243, 729),
        },
        {
            "id": "09_vague_binary_avoidance",
            "clarity": "vague",
            "problem": "Eighty switches are written as a 0-1 word. Exactly thirty are on. Now forbid seeing three on-switches consecutively anywhere.",
            "task": "How many words are possible?",
            "constraints": common,
            "expected": binary_strings(80, 30),
        },
        {
            "id": "10_vague_mountain_walks",
            "clarity": "vague",
            "problem": "A mountain walk has 25 rises and 25 falls. It never goes below ground and it is never allowed to go higher than level 8.",
            "task": "Count the walks, treating rises as +1 and falls as -1, starting and ending at ground level.",
            "constraints": common,
            "expected": bounded_dyck(25, 8),
        },
    ]


def extract_answer(result: dict[str, Any]) -> int | None:
    for field in (result.get("stdout"), result.get("result")):
        match = RESULT_RE.search(str(field or ""))
        if match:
            return int(match.group(1))
    return None


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for path in (OUTPUT_DIR / "results.jsonl", OUTPUT_DIR / "api.events.jsonl"):
        if path.exists():
            path.unlink()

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
    workflow = ComputeWorkflow(client=client, config=config)
    records: list[dict[str, Any]] = []
    started_all = time.monotonic()

    all_cases = cases()
    for index, case in enumerate(all_cases, start=1):
        active_case["id"] = case["id"]
        print(f"[{index}/{len(all_cases)}] START {case['id']} clarity={case['clarity']}", flush=True)
        event_start = len(api_events)
        started = time.monotonic()
        try:
            result = workflow.run(
                problem=case["problem"],
                task=case["task"],
                done_when=case["constraints"],
                known_context="This is an isolated robustness benchmark. No prior result is known.",
                round_number=index,
                remaining_seconds=260.0,
            )
            error = ""
        except Exception as exc:  # noqa: BLE001
            result = {}
            error = f"{type(exc).__name__}: {exc}"
        elapsed = round(time.monotonic() - started, 3)
        observed = extract_answer(result)
        requests = api_events[event_start:]
        finished_requests = [item for item in requests if item["event_type"] == "request_finished"]
        failed_requests = [item for item in requests if item["event_type"] == "request_failed"]
        record = {
            "index": index,
            "case_id": case["id"],
            "clarity": case["clarity"],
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
            "model_revision_count": int(result.get("model_revision_count") or 0),
            "code_repair_count": int(result.get("code_repair_count") or 0),
            "rejection_reason": str(result.get("rejection_reason") or error),
            "validation_summary": str(result.get("validation_summary") or ""),
            "stdout": str(result.get("stdout") or ""),
            "modeling_result": str(result.get("modeling_result") or ""),
            "code": str(result.get("code") or ""),
            "workflow_events": list(result.get("events") or []),
        }
        records.append(record)
        with (OUTPUT_DIR / "results.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(
            f"[{index}/{len(all_cases)}] END {case['id']} status={record['workflow_status']} "
            f"correct={record['correct']} elapsed={elapsed}s requests={record['model_request_count']} "
            f"repairs={record['code_repair_count']} revisions={record['model_revision_count']}",
            flush=True,
        )

    summary = {
        "case_count": len(records),
        "validated_count": sum(1 for item in records if item["workflow_status"] == "validated"),
        "correct_count": sum(1 for item in records if item["correct"]),
        "total_elapsed_seconds": round(time.monotonic() - started_all, 3),
        "mean_elapsed_seconds": round(sum(item["elapsed_seconds"] for item in records) / len(records), 3),
        "total_model_requests": sum(item["model_request_count"] for item in records),
        "total_failed_request_attempts": sum(item["failed_request_attempts"] for item in records),
        "total_code_repairs": sum(item["code_repair_count"] for item in records),
        "total_model_revisions": sum(item["model_revision_count"] for item in records),
        "cases": [
            {
                "case_id": item["case_id"],
                "clarity": item["clarity"],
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
    (OUTPUT_DIR / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return 0 if summary["correct_count"] == summary["case_count"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
