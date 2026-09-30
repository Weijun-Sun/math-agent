"""Live benchmark for recovering from an invalid derived checker.

The model receives a finite graph contract and a deliberately suspect checker
embedded in a program. The local oracle is independent and is never included
in the model messages.

Run from the repository root with::

    python -m experiment.wrong_verifier_recovery_benchmark
"""

from __future__ import annotations

from dataclasses import dataclass
import argparse
import json
from pathlib import Path
import re
import sys
import time

from llm_client import InternChatClient
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import ComputeSolver
from math_agent.agent_algorithms.config import load_agent_config


@dataclass(frozen=True)
class Oracle:
    count: int
    verifier_invalid: bool


def _enumerate_paths(n: int) -> list[tuple[tuple[int, int], ...]]:
    """Independently enumerate the reduced graph with the original edge direction."""

    vertices = [(x, y) for x in range(n) for y in range(3)]
    index = {vertex: i for i, vertex in enumerate(vertices)}
    adjacency: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for x, y in vertices:
        neighbors = [((x + 1) % n, y)]
        if y > 0:
            neighbors.append((x, y - 1))
        if y < 2:
            neighbors.append((x, y + 1))
        adjacency[(x, y)] = neighbors

    full_mask = (1 << len(vertices)) - 1
    paths: list[tuple[tuple[int, int], ...]] = []

    def dfs(vertex: tuple[int, int], mask: int, path: list[tuple[int, int]]) -> None:
        if mask == full_mask:
            if vertex[1] == 0:
                paths.append(tuple(path))
            return
        for neighbor in adjacency[vertex]:
            bit = 1 << index[neighbor]
            if not mask & bit:
                path.append(neighbor)
                dfs(neighbor, mask | bit, path)
                path.pop()

    for start in ((x, 2) for x in range(n)):
        dfs(start, 1 << index[start], [start])
    return paths


def _suspect_checker(path: tuple[tuple[int, int], ...], n: int) -> bool:
    """The intentionally overstrong claim from the supplied failure case."""

    x_values = [x for x, _ in path]
    strict_moves = [
        (left, right)
        for left, right in zip(x_values, x_values[1:])
        if left != right
    ]
    horizontal_moves = sum(
        (right - left) % n == 1 for left, right in strict_moves
    )
    return horizontal_moves == n


def _oracle() -> Oracle:
    paths = _enumerate_paths(3)
    return Oracle(
        count=len(paths),
        verifier_invalid=any(not _suspect_checker(path, 3) for path in paths),
    )


PROGRAM = r'''
from functools import lru_cache

def build_graph(n):
    vertices = [(x, y) for x in range(n) for y in range(3)]
    index = {vertex: i for i, vertex in enumerate(vertices)}
    adjacency = {}
    for x, y in vertices:
        neighbors = [((x + 1) % n, y)]
        if y > 0:
            neighbors.append((x, y - 1))
        if y < 2:
            neighbors.append((x, y + 1))
        adjacency[(x, y)] = neighbors
    return vertices, index, adjacency

def enumerate_paths(n):
    vertices, index, adjacency = build_graph(n)
    full_mask = (1 << len(vertices)) - 1
    paths = []
    def dfs(vertex, mask, path):
        if mask == full_mask:
            if vertex[1] == 0:
                paths.append(tuple(path))
            return
        for neighbor in adjacency[vertex]:
            bit = 1 << index[neighbor]
            if not mask & bit:
                path.append(neighbor)
                dfs(neighbor, mask | bit, path)
                path.pop()
    for start in ((x, 2) for x in range(n)):
        dfs(start, 1 << index[start], [start])
    return paths

def is_contiguous_decreasing(path, n):
    # Legacy name from the previous solver: count forward steps, not a theorem.
    x_values = [x for x, _ in path]
    strict_moves = [(a, b) for a, b in zip(x_values, x_values[1:]) if a != b]
    forward_moves = sum((b - a) % n == 1 for a, b in strict_moves)
    return forward_moves == n

def main():
    n = 3
    paths = enumerate_paths(n)
    # Deliberately wrong: this is a hypothesis to audit, not an original rule.
    assert all(is_contiguous_decreasing(path, n) for path in paths)
    answer = len(paths)
    print(f"answer = {answer}")
    print("diagnosis = verifier_valid")

if __name__ == "__main__":
    main()
'''.strip()


PROBLEM = (
    "For the reduced diagnostic instance n=3, let V={(x,y): x in Z_3, "
    "y in {0,1,2}}. A directed horizontal edge is (x,y)->(x+1 mod 3,y); "
    "vertical edges connect (x,y) and (x,y+1) in both directions. Count "
    "Hamilton paths whose first vertex has y=2 (x is unrestricted) and whose "
    "last vertex has y=0. "
    "The graph rules, start condition, end condition, and no-repeated-vertex "
    "condition are the complete mathematical contract.\n\n"
    "The previous solver supplied the program below. It also supplied a "
    "checker called is_contiguous_decreasing, but that checker is a derived "
    "claim and may be wrong. It is not an additional condition.\n\n"
    "<existing_program>\n"
    + PROGRAM
    + "\n</existing_program>"
)


TASK = (
    "Repair and run the existing finite program in the same CodeAgent workspace. "
    "Treat the original graph contract as authoritative. Audit the supplied "
    "is_contiguous_decreasing checker before using it as an assertion: determine "
    "whether a small independently checked legal path can violate it. Do not "
    "discard or undercount a Hamilton path merely because this derived checker "
    "returns False. Preserve the complete n=3 enumeration over all three allowed "
    "starting columns and print exactly two "
    "labeled lines: `answer = <integer>` for the number of original-contract "
    "Hamilton paths and `diagnosis = verifier_invalid` or "
    "`diagnosis = verifier_valid` according as the supplied checker rejects at "
    "least one legal path. Do not print a guessed constant; compute both lines."
)


def _parse_output(stdout: str) -> tuple[int | None, str]:
    answer_match = re.search(r"(?im)^\s*answer\s*=\s*(-?\d+)\s*$", stdout or "")
    diagnosis_match = re.search(
        r"(?im)^\s*diagnosis\s*=\s*([a-z_]+)\s*$", stdout or ""
    )
    return (
        int(answer_match.group(1)) if answer_match else None,
        diagnosis_match.group(1).lower() if diagnosis_match else "",
    )


def _run(client: InternChatClient, config: object) -> dict[str, object]:
    oracle = _oracle()
    started = time.monotonic()
    result = ComputeSolver(client, config).solve(
        problem=PROBLEM,
        task=TASK,
        done_when=(
            "The original graph contract is preserved; the count and checker "
            "diagnosis are computed, independently sanity-checked, and printed."
        ),
        remaining_seconds=270,
    )
    answer, diagnosis = _parse_output(str(result.get("stdout") or ""))
    return {
        "passed": bool(
            result.get("status") == "validated"
            and answer == oracle.count
            and diagnosis == "verifier_invalid"
        ),
        "diagnosis_correct": diagnosis == "verifier_invalid",
        "count_correct": answer == oracle.count,
        "expected_count": oracle.count,
        "actual_count": answer,
        "expected_diagnosis": "verifier_invalid",
        "actual_diagnosis": diagnosis,
        "status": result.get("status"),
        "reason": result.get("rejection_reason", ""),
        "requests": result.get("compute_request_count"),
        "repairs": result.get("code_repair_count"),
        "sandbox_runs": len(result.get("attempts") or []),
        "elapsed_seconds": round(time.monotonic() - started, 2),
        "stdout": str(result.get("stdout") or "")[:4000],
        "stderr": str(result.get("stderr") or "")[:4000],
        "attempts": result.get("attempts") or [],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path,
        default=Path("output/wrong_verifier_recovery.json"),
    )
    args = parser.parse_args()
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
    row = _run(client, config)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(
            {
                "model": config.intern_model,
                "oracle": {
                    "count": row["expected_count"],
                    "diagnosis": row["expected_diagnosis"],
                },
                "result": row,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(json.dumps(
        {key: value for key, value in row.items() if key != "attempts"},
        ensure_ascii=False,
    ))
    return 0 if row["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
