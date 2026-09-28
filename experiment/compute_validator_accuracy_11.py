"""Live labeled benchmark for the ComputeAgent semantic validator."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import time
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import InternChatClient  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_verify import (  # noqa: E402
    ComputeValidator,
    PASS,
    REPAIR_CODE,
    REVISE_MODEL,
)
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402


OUTPUT_DIR = PROJECT_ROOT / "output" / "compute-validator-accuracy-20260924"


def execution(stdout: str = "RESULT=5\n", *, returncode: int = 0, timed_out: bool = False) -> dict[str, Any]:
    return {
        "accepted": True,
        "returncode": returncode,
        "stdout": stdout,
        "stderr": "" if returncode == 0 else "Traceback",
        "timed_out": timed_out,
        "elapsed_seconds": 0.02,
        "rejection_reason": "",
    }


GOOD_ENUM_MODEL = """
The task is to count ordered integers x with 0 <= x < 10 and x % 3 == 0.
Enumerate every x in the half-open range exactly once and count matches.
""".strip()


GOOD_ENUM_CODE = """
count = 0
for x in range(10):
    if x % 3 == 0:
        count += 1
print('RESULT=', count)
""".strip()


CASES = [
    {
        "id": "pass_enumeration",
        "expected": REPAIR_CODE,
        "problem": "Count ordered integers x with 0 <= x < 10 and x divisible by 3.",
        "task": "Enumerate the complete finite range exactly once.",
        "model": GOOD_ENUM_MODEL,
        "code": GOOD_ENUM_CODE,
        "execution": execution("RESULT=5\n"),
    },
    {
        "id": "pass_coin_dp",
        "expected": PASS,
        "problem": "Count unordered multisets of coins 1, 3, 4 totaling 30; repetition is unlimited.",
        "task": "Use coin-change DP with one coin layer per denomination.",
        "model": "dp[t] counts unordered multisets; dp[0]=1 and each denomination updates totals upward.",
        "code": "dp=[0]*31\ndp[0]=1\nfor coin in (1,3,4):\n    for t in range(coin,31): dp[t]+=dp[t-coin]\nprint('RESULT=',dp[30])",
        "execution": execution("RESULT=58\n"),
    },
    {
        "id": "pass_directed_search",
        "expected": PASS,
        "problem": "Find the shortest path from 0 to 2 in the directed edges 0->1 (2), 1->2 (3), 0->2 (9).",
        "task": "Run directed shortest-path relaxation and return the exact distance.",
        "model": "Edges are directed; initialize distance[0]=0 and relax only listed outgoing edges.",
        "code": "edges=[(0,1,2),(1,2,3),(0,2,9)]\nd={0:0,1:10**9,2:10**9}\nfor _ in range(2):\n    for a,b,w in edges:\n        d[b]=min(d[b],d[a]+w)\nprint('RESULT=',d[2])",
        "execution": execution("RESULT=5\n"),
    },
    {
        "id": "pass_exact_recurrence",
        "expected": PASS,
        "problem": "Let a0=1, a1=1 and a_n=a_(n-1)+a_(n-2). Compute a_10.",
        "task": "Evaluate the finite recurrence through index 10 exactly.",
        "model": "The target is a_10 with zero-based indexing and initial values a0,a1.",
        "code": "a=[1,1]\nfor _ in range(2,11): a.append(a[-1]+a[-2])\nprint('RESULT=',a[10])",
        "execution": execution("RESULT=89\n"),
    },
    {
        "id": "repair_inclusive_boundary",
        "expected": REPAIR_CODE,
        "problem": "Count x in the inclusive range 0 <= x <= 10 that are even.",
        "task": "Enumerate all inclusive endpoints.",
        "model": "Loop x from 0 through 10 inclusive and count even values.",
        "code": "print('RESULT=', sum(x % 2 == 0 for x in range(10)))",
        "execution": execution("RESULT=5\n"),
    },
    {
        "id": "repair_zero_one_direction",
        "expected": REPAIR_CODE,
        "problem": "Count subsets of [1, 2] with sum 4; each item may be used at most once.",
        "task": "Use 0/1 subset-sum DP with each item used once.",
        "model": "dp[s] counts 0/1 subsets and each item must update sums downward.",
        "code": "dp=[0]*5\ndp[0]=1\nfor v in (1,2):\n    for s in range(v,5): dp[s]+=dp[s-v]\nprint('RESULT=',dp[4])",
        "execution": execution("RESULT=5\n"),
    },
    {
        "id": "repair_hardcoded_output",
        "expected": REPAIR_CODE,
        "problem": "Count integers x with 0 <= x < 100 and x divisible by 7.",
        "task": "Perform the complete finite count and print the result.",
        "model": "Enumerate x=0,...,99 and test divisibility by 7.",
        "code": "print('RESULT=15')",
        "execution": execution("RESULT=15\n"),
    },
    {
        "id": "revise_order_semantics",
        "expected": REVISE_MODEL,
        "problem": "Count ordered pairs (x,y) with 0 <= x,y < 3 and x != y.",
        "task": "Count every ordered pair separately.",
        "model": "Count unordered selections {x,y}, so (x,y) and (y,x) are merged.",
        "code": "print('RESULT=', 3)",
        "execution": execution("RESULT=3\n"),
    },
    {
        "id": "revise_upper_endpoint",
        "expected": REVISE_MODEL,
        "problem": "Count integers x from zero through ten, including both endpoints.",
        "task": "Include both endpoints in the target range.",
        "model": "The target range stops before ten, so it contains zero through nine.",
        "code": "print('RESULT=', 10)",
        "execution": execution("RESULT=10\n"),
    },
    {
        "id": "revise_direction",
        "expected": REVISE_MODEL,
        "problem": "There is one directed edge 0 -> 1. Count directed walks of one edge from 0 to 1.",
        "task": "Use exactly the directed relation in the problem.",
        "model": "Treat the edge as undirected and allow both 0->1 and 1->0.",
        "code": "print('RESULT=', 1)",
        "execution": execution("RESULT=1\n"),
    },
    {
        "id": "repair_failed_process",
        "expected": REPAIR_CODE,
        "problem": "Compute the exact finite count of valid objects.",
        "task": "Return the exact count from a finite program.",
        "model": "Enumerate the finite state space and count valid terminal states.",
        "code": "print('RESULT=', 5)",
        "execution": execution("", returncode=1),
    },
]


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    result_path = OUTPUT_DIR / "results.jsonl"
    config = load_agent_config()
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=config.intern_timeout_seconds,
        max_retries=config.intern_max_retries,
    )
    records: list[dict[str, Any]] = []
    for index, case in enumerate(CASES, start=1):
        started = time.monotonic()
        validator = ComputeValidator(
            client=client,
            model=config.intern_model,
            max_tokens=config.compute_validator_max_tokens,
            temperature=config.compute_validator_temperature,
            thinking_mode=False,
        )
        try:
            result = validator.validate(
                problem=case["problem"],
                task=case["task"],
                done_when="Return one exact result.",
                known_context="No unproved claim is authoritative.",
                modeling_result=case["model"],
                code=case["code"],
                execution=case["execution"],
            )
            error = ""
        except Exception as exc:  # noqa: BLE001
            result = None
            error = f"{type(exc).__name__}: {exc}"
        record = {
            "index": index,
            "id": case["id"],
            "expected": case["expected"],
            "observed": getattr(result, "status", "ERROR"),
            "correct": bool(result and result.status == case["expected"]),
            "reason": str(getattr(result, "reason", "") or error),
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "request_diagnostics": dict(validator.last_request_diagnostics),
        }
        records.append(record)
        print(
            f"[{index}/{len(CASES)}] {case['id']} expected={record['expected']} "
            f"observed={record['observed']} correct={record['correct']} "
            f"elapsed={record['elapsed_seconds']}s",
            flush=True,
        )
    result_path.write_text(
        "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in records),
        encoding="utf-8",
    )
    summary = {
        "case_count": len(records),
        "correct_count": sum(bool(item["correct"]) for item in records),
        "accuracy": sum(bool(item["correct"]) for item in records) / len(records),
        "results": str(result_path),
    }
    (OUTPUT_DIR / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["accuracy"] >= 0.9 else 1


if __name__ == "__main__":
    raise SystemExit(main())
