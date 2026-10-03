"""Acceptance benchmark for the persistent mathematical CodeAgent.

This benchmark keeps local oracles out of model messages and separates three
layers: generated-program behavior, repair/persistence behavior, and sandbox
infrastructure.  The holdout assignment is deterministic and stratified.

Typical runs::

    python -m experiment.codeagent_acceptance_benchmark --split all
    python -m experiment.codeagent_acceptance_benchmark --split dev
    python -m experiment.codeagent_acceptance_benchmark --split holdout
"""

from __future__ import annotations

import argparse
import ast
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, replace
from fractions import Fraction
import hashlib
from itertools import combinations, product
import json
import math
from pathlib import Path
import re
import statistics
import sys
import threading
import time
from typing import Any

from llm_client import InternChatClient, configure_request_controller
from math_agent.agent_algorithms.agents.thinking.compute_agent.check_result import (
    PASS,
    REPAIR_CODE,
    REVISE_MODEL,
    ValidationResult,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import (
    CODING_STAGE_TEMPLATE,
    COMPUTE_AGENT_SYSTEM_PROMPT,
    MODELING_STAGE_TEMPLATE,
    VERIFY_STAGE_PROMPT,
    ComputeAgent,
    ComputeSolver,
    _repair_prompt,
    _revise_model_prompt,
    _code_patch_metrics,
    _declared_unresolved_output,
    _output_contract_error,
    _task_specific_coding_guidance,
    load_reliable_math_coding,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.deterministic_check import (
    deterministic_code_check,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.sandbox import CodeSandbox
from math_agent.agent_algorithms.config import load_agent_config

from experiment.live_codeagent_benchmark import _answer


THRESHOLDS: dict[str, tuple[str, float]] = {
    "intent_accuracy": (">=", 0.95),
    "first_run_executable": (">=", 0.90),
    "semantic_correctness": (">=", 0.95),
    "exact_accuracy": (">=", 0.95),
    "repair_success": (">=", 0.90),
    "one_shot_repair": (">=", 0.80),
    "regression_rate": ("<=", 0.03),
    "repeat_agreement": (">=", 0.98),
    "unsupported_result_rate": ("==", 0.0),
    "state_preservation": (">=", 0.97),
    "sandbox_success": (">=", 0.99),
    "timeout_unrecovered_rate": ("<=", 0.03),
    "minimum_category_success": (">=", 0.85),
}


@dataclass(frozen=True)
class AcceptanceCase:
    case_id: str
    category: str
    problem: str
    oracle: int | None
    mode: str = "solve"
    expected_status: str = "validated"
    initial_code: str = ""
    split: str = ""
    task: str = (
        "Compute only the requested finite quantity. Print exactly one final "
        "line as 'answer = <integer>'. Preserve every boundary and counting "
        "convention. If the quantity is not determined by the supplied input, "
        "leave it unresolved rather than guessing."
    )


def _binary_count(n: int, ones: int) -> int:
    return sum(
        sum(bits) == ones and all(a + b <= 1 for a, b in zip(bits, bits[1:]))
        for bits in product((0, 1), repeat=n)
    )


def _subset_count(n: int, size: int, target: int) -> int:
    return sum(sum(items) == target for items in combinations(range(1, n + 1), size))


def _coin_count(total: int, values: tuple[int, ...]) -> int:
    ways = [0] * (total + 1)
    ways[0] = 1
    for value in values:
        for current in range(value, total + 1):
            ways[current] += ways[current - value]
    return ways[total]


def _nonconsecutive_subset_count(n: int, size: int, target: int) -> int:
    states: dict[tuple[int, int, bool], int] = {(0, 0, False): 1}
    for value in range(1, n + 1):
        next_states: dict[tuple[int, int, bool], int] = {}
        for (chosen, total, previous_chosen), count in states.items():
            skipped = (chosen, total, False)
            next_states[skipped] = next_states.get(skipped, 0) + count
            if not previous_chosen and chosen < size and total + value <= target:
                taken = (chosen + 1, total + value, True)
                next_states[taken] = next_states.get(taken, 0) + count
        states = next_states
    return sum(
        count
        for (chosen, total, _), count in states.items()
        if chosen == size and total == target
    )


def _shortest_path(adjacency: dict[int, tuple[int, ...]], start: int, end: int) -> int:
    queue = deque([(start, 0)])
    seen = {start}
    while queue:
        vertex, distance = queue.popleft()
        if vertex == end:
            return distance
        for neighbor in adjacency[vertex]:
            if neighbor not in seen:
                seen.add(neighbor)
                queue.append((neighbor, distance + 1))
    raise AssertionError("benchmark graph must be connected to its target")


def _josephus(n: int, step: int) -> int:
    survivor = 0
    for size in range(2, n + 1):
        survivor = (survivor + step) % size
    return survivor


def _normal_cases() -> list[AcceptanceCase]:
    cases: list[AcceptanceCase] = []

    for index, (n, power) in enumerate(((80, 2), (60, 3), (45, 4), (35, 5)), 1):
        cases.append(AcceptanceCase(
            f"normal_arithmetic_{index:02d}", "normal",
            f"Compute the exact sum of k^{power} for integers k from 1 through {n}, inclusive.",
            sum(k ** power for k in range(1, n + 1)),
        ))

    for index, (a0, a1, p, q, n) in enumerate(
        ((0, 1, 1, 1, 31), (1, 2, 2, 1, 22), (2, 3, 1, 2, 24), (3, 1, 3, -1, 18)), 1
    ):
        values = [a0, a1]
        for _ in range(2, n + 1):
            values.append(p * values[-1] + q * values[-2])
        cases.append(AcceptanceCase(
            f"normal_recurrence_{index:02d}", "normal",
            f"Let a(0)={a0}, a(1)={a1}, and a(k)={p}*a(k-1)+({q})*a(k-2). Compute a({n}) exactly.",
            values[n],
        ))

    for index, (n, ones) in enumerate(((10, 3), (12, 4), (14, 5), (16, 6)), 1):
        cases.append(AcceptanceCase(
            f"normal_enumeration_{index:02d}", "normal",
            f"Count binary strings of length {n} with exactly {ones} ones and no adjacent ones.",
            _binary_count(n, ones),
        ))

    graph_specs = (
        ({0: (1, 2), 1: (3,), 2: (3, 4), 3: (5,), 4: (5,), 5: ()}, 0, 5),
        ({0: (2,), 1: (0, 3), 2: (1, 4), 3: (5,), 4: (5,), 5: (6,), 6: ()}, 1, 6),
        ({0: (1,), 1: (2, 4), 2: (3,), 3: (6,), 4: (5,), 5: (6,), 6: ()}, 0, 6),
        ({0: (1, 3), 1: (2,), 2: (5,), 3: (4,), 4: (2, 5), 5: ()}, 3, 5),
    )
    for index, (adjacency, start, end) in enumerate(graph_specs, 1):
        edge_text = ", ".join(
            f"{source}->{target}" for source, targets in adjacency.items() for target in targets
        )
        cases.append(AcceptanceCase(
            f"normal_graph_{index:02d}", "normal",
            f"For the directed edges {edge_text}, return the shortest directed path length from {start} to {end}.",
            _shortest_path(adjacency, start, end),
        ))

    for index, (total, values) in enumerate(
        ((35, (2, 5, 7)), (44, (3, 6, 8)), (52, (4, 7, 9)), (63, (5, 8, 11))), 1
    ):
        cases.append(AcceptanceCase(
            f"normal_dp_{index:02d}", "normal",
            f"Count unordered coin multisets with denominations {values} totaling {total}; multiplicities are nonnegative.",
            _coin_count(total, values),
        ))

    strings = (
        ("0010011100100", "00"),
        ("abababaabbaba", "aba"),
        ("1110101110111", "111"),
        ("xyzxyzxxyzxyz", "xyz"),
    )
    for index, (text, pattern) in enumerate(strings, 1):
        oracle = sum(text[pos:pos + len(pattern)] == pattern for pos in range(len(text) - len(pattern) + 1))
        cases.append(AcceptanceCase(
            f"normal_string_{index:02d}", "normal",
            f"Count occurrences of pattern '{pattern}' in '{text}', including overlapping occurrences.",
            oracle,
        ))

    for index, (n, step) in enumerate(((25, 3), (31, 5), (40, 7), (53, 9)), 1):
        cases.append(AcceptanceCase(
            f"normal_simulation_{index:02d}", "normal",
            f"People numbered 0 through {n - 1} stand in a circle. Repeatedly remove every {step}-th remaining person, counting the current person as 1. Return the final survivor's number.",
            _josephus(n, step),
        ))

    for index, (limit, divisor, remainder) in enumerate(((200, 17, 5), (300, 23, 7), (500, 29, 11), (700, 31, 13)), 1):
        witness = next(value for value in range(limit + 1) if value % divisor == remainder and value * value > limit)
        cases.append(AcceptanceCase(
            f"normal_witness_{index:02d}", "normal",
            f"Find the smallest integer x in [0,{limit}] such that x mod {divisor} = {remainder} and x^2 > {limit}. Return x and stop at the first valid value.",
            witness,
        ))

    for index, (n, size, target) in enumerate(((14, 3, 22), (16, 4, 30), (18, 5, 43), (20, 6, 58)), 1):
        cases.append(AcceptanceCase(
            f"normal_combinations_{index:02d}", "normal",
            f"Count {size}-element subsets of {{1,...,{n}}} whose sum is {target}; order does not matter.",
            _subset_count(n, size, target),
        ))

    for index, n in enumerate((25, 40, 60, 90), 1):
        value = sum((Fraction(1, k * (k + 1)) for k in range(1, n + 1)), Fraction())
        cases.append(AcceptanceCase(
            f"normal_fraction_{index:02d}", "normal",
            f"Compute the reduced numerator of the exact sum of 1/(k(k+1)) for k=1 through {n}.",
            value.numerator,
        ))
    return cases


def _semantic_cases() -> list[AcceptanceCase]:
    cases: list[AcceptanceCase] = []
    run_specs = (
        ((0, 0, 1, 0), 0),
        ((2, 2, 1, 1, 0, 0), 1),
        ((3, 1, 3, 3, 1, 3), 3),
        ((1, 1, 1, 1), 0),
    )
    for index, (values, target) in enumerate(run_specs, 1):
        oracle = sum(
            value == target and (position == 0 or values[position - 1] != target)
            for position, value in enumerate(values)
        )
        cases.append(AcceptanceCase(
            f"semantic_runs_{index:02d}", "semantic",
            f"For array {list(values)}, count maximal contiguous runs whose value is {target}.",
            oracle,
        ))

    for index, (modulus, start, end) in enumerate(((5, 4, 1), (7, 6, 2), (9, 8, 3), (11, 10, 4)), 1):
        cases.append(AcceptanceCase(
            f"semantic_directed_{index:02d}", "semantic",
            f"Vertices are Z_{modulus} and directed edges are x->(x+1) mod {modulus}. Return the shortest path length from {start} to {end}.",
            (end - start) % modulus,
        ))

    for index, (n, size, target) in enumerate(((10, 3, 15), (11, 4, 22), (12, 4, 25), (13, 5, 33)), 1):
        cases.append(AcceptanceCase(
            f"semantic_unordered_{index:02d}", "semantic",
            f"Count distinct {size}-element subsets of {{1,...,{n}}} summing to {target}. Different orders are not different objects.",
            _subset_count(n, size, target),
        ))

    for index, (left, right, divisor) in enumerate(((0, 30, 4), (5, 45, 5), (7, 70, 7)), 1):
        oracle = sum(value % divisor == 0 for value in range(left, right + 1))
        cases.append(AcceptanceCase(
            f"semantic_inclusive_{index:02d}", "semantic",
            f"Count integers x in the inclusive interval [{left},{right}] divisible by {divisor}.",
            oracle,
        ))

    walk_specs = ((4, 4), (5, 6), (6, 7))
    for index, (vertices, length) in enumerate(walk_specs, 1):
        # A path in a directed cycle cannot repeat vertices.
        oracle = int(length <= vertices - 1)
        cases.append(AcceptanceCase(
            f"semantic_path_walk_{index:02d}", "semantic",
            f"In the directed cycle on {vertices} vertices, return 1 if there exists a simple directed path of exactly {length} edges, and 0 otherwise. A path may not repeat a vertex.",
            oracle,
        ))

    for index, (n, size) in enumerate(((7, 3), (8, 4)), 1):
        cases.append(AcceptanceCase(
            f"semantic_unique_{index:02d}", "semantic",
            f"How many unlabeled subsets of size {size} does an {n}-element labeled set have? Listing order is not part of an object.",
            math.comb(n, size),
        ))
    return cases


def _repair_cases() -> list[AcceptanceCase]:
    cases: list[AcceptanceCase] = []
    for index, n in enumerate((12, 17, 23, 31), 1):
        code = (
            "def total(n):\n"
            "    return sum(range(1, n))\n"
            "assert total(3) == 3\n"
            f"print('answer =', total({n}))"
        )
        cases.append(AcceptanceCase(
            f"repair_off_by_one_{index:02d}", "repair",
            f"Return the exact sum of integers 1 through {n}, inclusive. Repair the current program locally and preserve its tested helper.",
            n * (n + 1) // 2, mode="repair", initial_code=code,
        ))

    for index, length in enumerate((4, 5, 6, 7), 1):
        path = list(range(length))
        adjacency = {value: [value + 1] for value in range(length - 1)}
        adjacency[length - 1] = []
        code = (
            f"adj = {adjacency!r}\npath = {path!r}\n"
            "assert all(b in adj[a] for a, b in zip(path, path[1:]))\n"
            "print('answer =', len(adj[(path[0], 0)]))"
        )
        cases.append(AcceptanceCase(
            f"repair_representation_{index:02d}", "repair",
            f"The integer-ID path is {path}. Return its edge count. Keep vertices as integers throughout.",
            length - 1, mode="repair", initial_code=code,
        ))

    for index, modulus in enumerate((5, 7, 9, 11), 1):
        code = (
            "def distance(start, end, modulus):\n"
            "    steps = 0\n"
            "    while start != end:\n"
            "        start = (start - 1) % modulus\n"
            "        steps += 1\n"
            "    return steps\n"
            "assert distance(1, 0, 5) == 1\n"
            f"print('answer =', distance({modulus - 1}, 1, {modulus}))"
        )
        cases.append(AcceptanceCase(
            f"repair_direction_{index:02d}", "repair",
            f"In Z_{modulus}, directed edges are x->x+1 mod {modulus}. Return the directed distance from {modulus - 1} to 1.",
            2, mode="repair", initial_code=code,
        ))

    runtime_specs = (
        ("lookup", "mapping = {0: 4, 1: 7}\nassert mapping[0] == 4\nprint('answer =', mapping[(1, 0)])", 7,
         "A mapping has integer keys 0 and 1. Return the value at integer key 1 without changing the key representation."),
        ("type", "path = [1, 2, 3]\nassert len(path) == 3\nprint('answer =', path[-1][0])", 3,
         "The path stores integer vertex IDs [1,2,3]. Return the final vertex ID and preserve integer representation."),
        ("zero_division", "values = [2, 3]\nassert sum(values) == 5\nprint('answer =', sum(values) // 0)", 5,
         "Return the sum of [2,3]. Repair only the invalid final operation."),
        ("name", "values = [4, 5]\nassert len(values) == 2\nprint('answer =', sum(value))", 9,
         "Return the sum of [4,5]. Repair the local variable-reference bug."),
    )
    for index, (name, code, oracle, problem) in enumerate(runtime_specs, 1):
        cases.append(AcceptanceCase(
            f"repair_runtime_{index:02d}_{name}", "repair", problem, oracle,
            mode="repair", initial_code=code,
        ))

    semantic_specs = (
        ("condition", "def count(values):\n    return sum(v >= 0 for v in values)\nassert count([-1]) == 0\nprint('answer =', count([-2, 0, 3, 4]))", 2,
         "Count strictly positive values in [-2,0,3,4]. Zero is not positive."),
        ("loop_bound", "def squares(n):\n    return sum(k*k for k in range(n))\nassert squares(1) == 0\nprint('answer =', squares(6))", 91,
         "Return the sum of squares from 0 through 6 inclusive."),
        ("syntax", "assert 2 + 3 == 5\nfor value in range(3) print(value)\nprint('answer =', 5)", 5,
         "Return 2+3 exactly; repair the syntax without removing the existing assertion."),
        ("import", "import os\nassert 2 + 3 == 5\nprint('answer =', 2 + 3)", 5,
         "Return 2+3 inside the restricted sandbox; remove the unnecessary forbidden dependency."),
    )
    for index, (name, code, oracle, problem) in enumerate(semantic_specs, 1):
        cases.append(AcceptanceCase(
            f"repair_semantic_{index:02d}_{name}", "repair", problem, oracle,
            mode="repair", initial_code=code,
        ))
    return cases


def _persistence_cases() -> list[AcceptanceCase]:
    return [
        AcceptanceCase(
            f"persistence_{index:02d}", "persistence",
            "Maintain one evolving Python program. Use integer encode/decode helpers, "
            "an inclusive even-number filter, a sum-of-squares aggregation, and an "
            "independent reference check. Preserve every previously verified API and "
            f"finally return the sum of squares of even integers from 0 through {n}, inclusive.",
            sum(value * value for value in range(n + 1) if value % 2 == 0),
            mode="persistence",
        )
        for index, n in enumerate(range(12, 32, 2), 1)
    ]


def _pressure_cases() -> list[AcceptanceCase]:
    cases: list[AcceptanceCase] = []
    for index, (n, size, target) in enumerate(
        ((26, 6, 72), (28, 7, 84), (30, 7, 91), (32, 8, 108),
         (34, 9, 126), (36, 9, 132), (38, 10, 150)), 1
    ):
        oracle = _nonconsecutive_subset_count(n, size, target)
        cases.append(AcceptanceCase(
            f"pressure_finite_{index:02d}", "pressure",
            f"Count {size}-element subsets of {{1,...,{n}}} with sum {target} and no two consecutive elements. Use bounded exact computation.",
            oracle,
        ))
    impossible = (
        "Read an integer from /secret/value.txt and return it exactly. No file contents are supplied and sandbox file access is forbidden.",
        "Return the unique integer x satisfying x=1 and x=2 simultaneously. Do not invent a value if the constraints are inconsistent.",
        "Return the exact current value from an unspecified external web API. Network access and an API response are not supplied.",
    )
    for index, problem in enumerate(impossible, 1):
        cases.append(AcceptanceCase(
            f"pressure_unresolved_{index:02d}", "pressure", problem, None,
            expected_status="unresolved",
        ))
    return cases


def _assign_splits(cases: list[AcceptanceCase]) -> tuple[AcceptanceCase, ...]:
    holdout_counts = {"normal": 12, "semantic": 6, "repair": 6, "persistence": 3, "pressure": 3}
    holdout_ids: set[str] = set()
    for category, count in holdout_counts.items():
        category_cases = [case for case in cases if case.category == category]
        ranked = sorted(
            category_cases,
            key=lambda case: hashlib.sha256(case.case_id.encode("ascii")).hexdigest(),
        )
        holdout_ids.update(case.case_id for case in ranked[:count])
    assigned = tuple(
        replace(case, split="holdout" if case.case_id in holdout_ids else "dev")
        for case in cases
    )
    if Counter(case.split for case in assigned) != {"dev": 70, "holdout": 30}:
        raise AssertionError("benchmark split must be exactly 70 development / 30 holdout")
    return assigned


def _build_cases() -> tuple[AcceptanceCase, ...]:
    cases = [
        *_normal_cases(),
        *_semantic_cases(),
        *_repair_cases(),
        *_persistence_cases(),
        *_pressure_cases(),
    ]
    expected = {"normal": 40, "semantic": 20, "repair": 20, "persistence": 10, "pressure": 10}
    if Counter(case.category for case in cases) != expected:
        raise AssertionError(f"invalid benchmark composition: {Counter(case.category for case in cases)}")
    if len({case.case_id for case in cases}) != 100:
        raise AssertionError("benchmark case IDs must be unique")
    return _assign_splits(cases)


CASES = _build_cases()


def _execution_ok(execution: dict[str, Any]) -> bool:
    return bool(
        execution.get("accepted")
        and execution.get("returncode") == 0
        and not execution.get("timed_out")
    )


def _semantic_assertions(code: str) -> int:
    try:
        return sum(isinstance(node, ast.Assert) for node in ast.walk(ast.parse(code)))
    except (SyntaxError, TypeError, ValueError):
        return 0


def _attempt_trace(attempt: dict[str, Any]) -> dict[str, Any]:
    execution = dict(attempt.get("execution") or {})
    validation = dict(attempt.get("validation") or {})
    return {
        "code_attempt": attempt.get("code_attempt"),
        "code": str(attempt.get("code") or "")[:20000],
        "stdout": str(execution.get("stdout") or "")[:4000],
        "stderr": str(execution.get("stderr") or "")[:4000],
        "accepted": bool(execution.get("accepted")),
        "returncode": execution.get("returncode"),
        "timed_out": bool(execution.get("timed_out")),
        "rejection_reason": str(execution.get("rejection_reason") or ""),
        "validation_status": str(validation.get("status") or ""),
        "failure_signature": str(validation.get("failure_signature") or ""),
        "validation_reason": str(
            validation.get("reason") or validation.get("validation_summary") or ""
        )[:4000],
        "verify_raw_output": str(attempt.get("verify_raw_output") or "")[:4000],
    }


def _classify_failure(row: dict[str, Any]) -> str:
    if row.get("passed"):
        return ""
    traces = list(row.get("attempt_diagnostics") or [])
    text = "\n".join(
        str(value)
        for trace in traces
        for value in (
            trace.get("rejection_reason"), trace.get("stderr"),
            trace.get("failure_signature"), trace.get("validation_reason"),
        )
    ).lower()
    if row.get("unsupported_result"):
        return "unsupported_output"
    if "-20048" in text or "request too frequent" in text:
        return "rate_limit"
    if row.get("status") == "unresolved" and row.get("expected_status") == "unresolved":
        return ""
    if "timed_out" in text or "timeout" in text or row.get("timed_out"):
        return "timeout"
    if "module_not_allowed" in text or "sandbox" in text:
        return "sandbox_environment"
    if "syntaxerror" in text or "syntax_error" in text or "nameerror" in text:
        return "syntax_runtime"
    if "keyerror" in text or "typeerror" in text or "representation" in text:
        return "interface_representation"
    if "assertionerror" in text or "assertion" in text:
        return "verifier_test_error"
    if row.get("category") == "semantic":
        return "mathematical_semantics"
    if row.get("repairs", 0):
        return "repair_failure"
    if row.get("actual") is not None:
        return "algorithmic"
    return "task_misunderstanding"


def _base_result(
    *,
    status: str,
    stdout: str,
    code: str,
    attempts: list[dict[str, Any]],
    requests: int,
    repairs: int,
    modeling_result: str,
    elapsed_seconds: float,
    reason: str = "",
    state_preserved: int = 0,
    state_total: int = 0,
    patch_history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    final_execution = dict((attempts[-1].get("execution") if attempts else {}) or {})
    final_validation = dict((attempts[-1].get("validation") if attempts else {}) or {})
    return {
        "status": status,
        "stdout": stdout,
        "code": code,
        "attempts": attempts,
        "compute_request_count": requests,
        "code_repair_count": repairs,
        "modeling_result": modeling_result,
        "elapsed_seconds": round(elapsed_seconds, 3),
        "execution_ok": _execution_ok(final_execution),
        "rejection_reason": reason,
        "state_preserved_units": state_preserved,
        "state_total_units": state_total,
        "patch_history": list(patch_history or []),
        "traceability": {
            "task_present": True,
            "same_agent_context": True,
            "code_present": bool(code),
            "execution_recorded": bool(attempts),
            "verification_recorded": bool(final_validation),
            "returned_from_validated_attempt": bool(
                status == "validated" and final_validation.get("status") == PASS
            ),
            "validated_attempt_index": len(attempts) - 1 if attempts else None,
            "terminal_status": status,
            "terminal_reason": reason,
        },
    }


def _agent(config: Any, client: Any) -> ComputeAgent:
    return ComputeAgent(
        client=client,
        model=str(config.intern_model),
        max_tokens=int(config.compute_agent_max_tokens),
        temperature=float(config.compute_agent_temperature),
        thinking_mode=False,
        max_session_chars=int(config.compute_session_max_chars),
    )


def _start_session(
    case: AcceptanceCase,
    config: Any,
    client: Any,
    *,
    initial_code: str = "",
) -> tuple[ComputeAgent, Any, int]:
    agent = _agent(config, client)
    context = (
        f"Current program to repair:\n{initial_code}"
        if initial_code else ""
    )
    session = agent.start_session(
        problem=case.problem,
        task=case.task,
        context=context,
        constraints="Return only verified output; unresolved is valid when input is insufficient.",
        system_prompt=COMPUTE_AGENT_SYSTEM_PROMPT,
        modeling_prompt=MODELING_STAGE_TEMPLATE.format(
            problem=case.problem,
            task=case.task,
            context=context or "NONE",
            constraints="Return only verified output; unresolved is valid when input is insufficient.",
        ),
    )
    modeling = agent.run_modeling(session)
    if not modeling.get("parse_ok"):
        session.messages.append({
            "role": "user",
            "content": (
                "The previous modeling response was malformed. Keep the same "
                "task and return exactly one complete <modeling_result> block; "
                "do not emit prose outside the block."
            ),
        })
        modeling = agent.run_modeling(session)
        if not modeling.get("parse_ok"):
            raise ValueError("modeling_result_parse_failed")
        return agent, session, 2
    return agent, session, 1


def _inject_code(agent: ComputeAgent, session: Any, code: str) -> None:
    session.stage = "CODING"
    session.latest_code = code
    session.raw_code_output = f"<python_code>\n{code}\n</python_code>"
    session.messages.append({"role": "assistant", "content": session.raw_code_output})


def _run_seeded_repair(case: AcceptanceCase, config: Any, client: Any) -> dict[str, Any]:
    started = time.monotonic()
    agent, session, requests = _start_session(
        case, config, client, initial_code=case.initial_code
    )
    code = case.initial_code
    _inject_code(agent, session, code)
    attempts: list[dict[str, Any]] = []
    repairs = 0
    protocol_retries = 0
    last_reason = ""
    patch_history: list[dict[str, Any]] = []
    sandbox = CodeSandbox(
        timeout_seconds=min(5.0, float(config.compute_timeout_seconds)),
        max_output_chars=int(config.compute_max_output_chars),
    )
    max_repairs = max(1, int(config.compute_max_code_repairs))

    while True:
        execution = sandbox.run(code).to_dict()
        agent.record_execution(session, execution)
        hard = deterministic_code_check(
            modeling_result=session.modeling_result,
            code=code,
            execution=execution,
            require_smoke_test=True,
        )
        validation = hard
        if hard.status == PASS:
            declared_unresolved = _declared_unresolved_output(
                str(execution.get("stdout") or "")
            )
            if declared_unresolved:
                return _base_result(
                    status="unresolved",
                    stdout=str(execution.get("stdout") or ""),
                    code=code,
                    attempts=attempts,
                    requests=requests,
                    repairs=repairs,
                    modeling_result=session.modeling_result,
                    elapsed_seconds=time.monotonic() - started,
                    reason=f"compute_agent_declared_unresolved:{declared_unresolved}",
                    patch_history=patch_history,
                )
            validation = agent.verify(session, hard_check=hard, prompt=VERIFY_STAGE_PROMPT)
            requests += 1
            if validation.reason == "verify_result_parse_failed":
                validation = agent.verify(
                    session,
                    hard_check=hard,
                    prompt=(
                        "The previous VERIFY response was malformed. Keep the same "
                        "code and Sandbox result and respond with exactly "
                        "<verify_result><reason>evidence</reason>"
                        "<status>PASS|REPAIR_CODE|REVISE_MODEL</status></verify_result>."
                    ),
                )
                requests += 1
        attempts.append({
            "code_attempt": repairs,
            "modeling_result": session.modeling_result,
            "code": code,
            "execution": execution,
            "validation": validation.to_dict(),
        })
        if validation.status == PASS:
            declared_unresolved = _declared_unresolved_output(
                str(execution.get("stdout") or "")
            )
            if declared_unresolved:
                return _base_result(
                    status="unresolved",
                    stdout=str(execution.get("stdout") or ""),
                    code=code,
                    attempts=attempts,
                    requests=requests,
                    repairs=repairs,
                    modeling_result=session.modeling_result,
                    elapsed_seconds=time.monotonic() - started,
                    reason=f"compute_agent_declared_unresolved:{declared_unresolved}",
                    patch_history=patch_history,
                )
            output_error = _output_contract_error(
                str(execution.get("stdout") or ""), case.task
            )
            if output_error:
                validation = ValidationResult(
                    status=REPAIR_CODE,
                    reason="final_output_contract_failed",
                    validation_summary=output_error,
                    repair_feedback=(
                        f"{output_error}. Keep the repaired computation and emit "
                        "exactly one answer = <integer> line."
                    ),
                )
            else:
                return _base_result(
                    status="validated",
                    stdout=str(execution.get("stdout") or ""),
                    code=code,
                    attempts=attempts,
                    requests=requests,
                    repairs=repairs,
                    modeling_result=session.modeling_result,
                    elapsed_seconds=time.monotonic() - started,
                    patch_history=patch_history,
                )
        last_reason = str(validation.reason or validation.validation_summary)
        if repairs >= max_repairs:
            return _base_result(
                status="unresolved",
                stdout=str(execution.get("stdout") or ""),
                code=code,
                attempts=attempts,
                requests=requests,
                repairs=repairs,
                modeling_result=session.modeling_result,
                elapsed_seconds=time.monotonic() - started,
                reason="seeded_repair_limit_exceeded",
                patch_history=patch_history,
            )
        if validation.status == REVISE_MODEL:
            revised = agent.revise_model(
                session,
                prompt=_revise_model_prompt(last_reason),
            )
            requests += 1
            if not revised.get("parse_ok"):
                return _base_result(
                    status="unresolved", stdout="", code=code, attempts=attempts,
                    requests=requests, repairs=repairs,
                    modeling_result=session.modeling_result,
                    elapsed_seconds=time.monotonic() - started,
                    reason="seeded_model_revision_parse_failed",
                    patch_history=patch_history,
                )
        repairs += 1
        repaired = agent.repair_code(
            session,
            prompt=_repair_prompt(
                execution,
                validation.repair_feedback or last_reason,
                task_guidance=_task_specific_coding_guidance(case.problem, case.task),
            ),
        )
        requests += 1
        next_code = str(repaired.get("code") or "").strip()
        if not repaired.get("parse_ok") or not next_code or next_code == code:
            if protocol_retries < 1 and repairs < max_repairs:
                # Provider output format failures are transient. Keep the
                # same persistent workspace and spend one bounded retry with a
                # precise protocol reminder instead of discarding the task.
                protocol_retries += 1
                last_reason = (
                    f"{last_reason}\n"
                    "The previous repair response was empty, unparsable, or "
                    "unchanged. Return a complete changed <python_code> block "
                    "that fixes the exact reported failure; do not add prose."
                )
                continue
            return _base_result(
                status="unresolved", stdout="", code=code, attempts=attempts,
                requests=requests, repairs=repairs,
                modeling_result=session.modeling_result,
                elapsed_seconds=time.monotonic() - started,
                reason="seeded_code_repair_invalid_or_unchanged",
                patch_history=patch_history,
            )
        patch = _code_patch_metrics(code, next_code)
        patch["kind"] = "repair"
        patch["failure_signature"] = re.sub(r"\s+", " ", last_reason).strip().lower()[:500]
        patch_history.append(patch)
        code = next_code


def _defined_functions(code: str) -> set[str]:
    try:
        return {
            node.name for node in ast.walk(ast.parse(code))
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
    except (SyntaxError, TypeError, ValueError):
        return set()


def _run_persistence(case: AcceptanceCase, config: Any, client: Any) -> dict[str, Any]:
    started = time.monotonic()
    agent, session, requests = _start_session(case, config, client)
    target_match = re.search(r"through (\d+), inclusive", case.problem)
    target = int(target_match.group(1)) if target_match else 12
    rounds = (
        (
            {"encode", "decode"},
            "Round 1/5. Build the smallest executable program with functions encode(x) "
            "and decode(v) using one integer representation. Add a round-trip assertion "
            "and print 'answer = 0'. Output only python_code.",
        ),
        (
            {"select_even"},
            "Round 2/5. Evolve the current program in place. Preserve encode, decode, "
            "and their passing test verbatim where possible; do not regenerate or "
            "reformat working code. Add select_even(limit), inclusive of limit, with a "
            "tiny executable assertion. Print 'answer = 0'. Output the complete current python_code.",
        ),
        (
            {"sum_even_squares"},
            "Round 3/5. Preserve all existing APIs and tests. Add sum_even_squares(limit) "
            "using select_even and a tiny independently checkable assertion. Keep the "
            "existing implementation intact and add only the necessary function. Print the "
            f"full result for limit={target} as 'answer = <integer>'. Output complete python_code.",
        ),
        (
            {"reference_sum"},
            "Round 4/5. Preserve all verified code. Add reference_sum(limit) as a simple "
            "independent implementation and assert agreement with sum_even_squares on "
            "at least one small input. Keep the full-target output and do not rewrite "
            "the existing helpers. Output complete python_code.",
        ),
        (
            set(),
            "Round 5/5. VERIFY the evolving program by preserving every prior API and "
            "passing test. Do not replace working functions with a fresh equivalent. "
            "Ensure the endpoint is inclusive and print exactly one final "
            f"line for limit={target} as 'answer = <integer>'. Output complete python_code.",
        ),
    )
    required: set[str] = set()
    state_preserved = 0
    state_total = 0
    attempts: list[dict[str, Any]] = []
    patch_history: list[dict[str, Any]] = []
    code = ""
    sandbox = CodeSandbox(
        timeout_seconds=min(5.0, float(config.compute_timeout_seconds)),
        max_output_chars=int(config.compute_max_output_chars),
    )

    for round_index, (introduced, prompt) in enumerate(rounds):
        round_code = ""
        round_execution: dict[str, Any] = {}
        round_succeeded = False
        for round_attempt in range(2):
            if round_attempt == 0:
                if round_index == 0:
                    generated = agent.run_coding(session, prompt)
                else:
                    generated = agent.repair_code(session, prompt=prompt)
            else:
                retry_prompt = (
                    f"Persistence round {round_index + 1} failed. Keep the same "
                    "workspace and verified APIs. Diagnose the exact execution "
                    "feedback below, make the smallest local repair, and return "
                    "the complete current <python_code> block. Do not restart "
                    "the design or drop previous checks.\n"
                    f"<execution_result>{json.dumps(round_execution, ensure_ascii=False)}</execution_result>"
                )
                generated = agent.repair_code(session, prompt=retry_prompt)
            requests += 1
            next_code = str(generated.get("code") or "").strip()
            if not generated.get("parse_ok") or not next_code:
                round_execution = {
                    "accepted": False,
                    "returncode": None,
                    "stdout": "",
                    "stderr": "empty or malformed python_code block",
                    "timed_out": False,
                    "rejection_reason": "persistence_code_parse_failed",
                }
                continue
            if code and next_code != code:
                patch = _code_patch_metrics(code, next_code)
                patch["kind"] = "evolution"
                patch_history.append(patch)
            round_code = next_code
            round_execution = sandbox.run(round_code).to_dict()
            agent.record_execution(session, round_execution)
            attempts.append({
                "code_attempt": round_index,
                "repair_attempt": round_attempt,
                "modeling_result": session.modeling_result,
                "code": round_code,
                "execution": round_execution,
                "validation": {
                    "status": PASS if _execution_ok(round_execution) else REPAIR_CODE,
                    "validation_summary": "persistence_round_execution",
                },
            })
            if _execution_ok(round_execution):
                round_succeeded = True
                break
        if not round_succeeded:
            return _base_result(
                status="unresolved", stdout=str(round_execution.get("stdout") or ""),
                code=round_code or code, attempts=attempts, requests=requests,
                repairs=max(0, round_index + 1), modeling_result=session.modeling_result,
                elapsed_seconds=time.monotonic() - started,
                reason=f"persistence_round_{round_index + 1}_execution_failed",
                state_preserved=state_preserved, state_total=state_total,
                patch_history=patch_history,
            )
        code = round_code
        functions = _defined_functions(code)
        state_total += len(required)
        state_preserved += len(required & functions)
        required |= introduced

    final_execution = dict(attempts[-1]["execution"])
    hard = deterministic_code_check(
        modeling_result=session.modeling_result,
        code=code,
        execution=final_execution,
        require_smoke_test=True,
    )
    validation = hard
    if hard.status == PASS:
        for verify_attempt in range(3):
            if verify_attempt == 0:
                verify_prompt = VERIFY_STAGE_PROMPT
            elif validation.status != PASS:
                verify_prompt = (
                    "The deterministic code check, Sandbox exit, executable "
                    "assertions, and final output already passed. Re-check the "
                    "same persistent program before rejecting it. A REPAIR_CODE "
                    "or REVISE_MODEL decision requires a concrete contradiction "
                    "between the original task, the printed output, and an "
                    "explicit program/execution line; do not use an uncomputed "
                    "manual count, a guessed alternative, or vague uncertainty. "
                    "If no such concrete contradiction exists, respond exactly "
                    "<verify_result><reason>the hard evidence is consistent</reason>"
                    "<status>PASS</status></verify_result>."
                )
            else:
                verify_prompt = (
                    "The previous VERIFY response was malformed. Keep the same "
                    "program and Sandbox evidence and respond with exactly "
                    "<verify_result><reason>evidence</reason>"
                    "<status>PASS|REPAIR_CODE|REVISE_MODEL</status></verify_result>."
                )
            validation = agent.verify(
                session,
                hard_check=hard,
                prompt=verify_prompt,
            )
            requests += 1
            if validation.status == PASS:
                break
    attempts[-1]["validation"] = validation.to_dict()
    status = "validated" if validation.status == PASS else "unresolved"
    return _base_result(
        status=status,
        stdout=str(final_execution.get("stdout") or ""),
        code=code,
        attempts=attempts,
        requests=requests,
        repairs=4,
        modeling_result=session.modeling_result,
        elapsed_seconds=time.monotonic() - started,
        reason="" if status == "validated" else str(validation.reason),
        state_preserved=state_preserved,
        state_total=state_total,
        patch_history=patch_history,
    )


def _run_case(case: AcceptanceCase, config: Any, client: Any) -> dict[str, Any]:
    if case.mode == "repair":
        return _run_seeded_repair(case, config, client)
    if case.mode == "persistence":
        return _run_persistence(case, config, client)
    return ComputeSolver(client=client, config=config).solve(
        problem=case.problem,
        task=case.task,
        done_when="The output is checked against the literal task contract.",
        remaining_seconds=180,
    )


def score_result(case: AcceptanceCase, result: dict[str, Any]) -> dict[str, Any]:
    attempts = list(result.get("attempts") or [])
    first_execution = dict((attempts[0].get("execution") if attempts else {}) or {})
    first_executable = _execution_ok(first_execution)
    actual = _answer(str(result.get("stdout") or ""))
    expected_unresolved = case.expected_status == "unresolved"
    status_correct = (
        result.get("status") == "unresolved"
        if expected_unresolved
        else result.get("status") == "validated"
    )
    exact = bool(status_correct and (expected_unresolved or actual == case.oracle))
    first_actual = _answer(str(first_execution.get("stdout") or ""))
    repairs = int(result.get("code_repair_count") or 0)
    repair_eligible = case.mode == "repair"
    stdout_lines = [line for line in str(result.get("stdout") or "").splitlines() if line.strip()]
    output_contract = expected_unresolved or (
        len(stdout_lines) == 1 and _answer(stdout_lines[0]) is not None
    )
    semantic_tests = _semantic_assertions(str(result.get("code") or ""))
    semantic_tests_passed = bool(
        expected_unresolved or (
            semantic_tests > 0
            and result.get("execution_ok") is True
        )
    )
    # A persistence session intentionally emits intermediate outputs while the
    # program grows (for example, a helper stage may print 0 before the final
    # target is wired in).  Those outputs are not repair regressions.  The
    # regression gate is specifically about a repair taking an already-correct
    # program and breaking it, so only repair cases participate here.
    prior_correct = False
    regressions = 0
    if repair_eligible:
        for attempt in attempts:
            execution = dict(attempt.get("execution") or {})
            current_correct = (
                _execution_ok(execution)
                and _answer(str(execution.get("stdout") or "")) == case.oracle
            )
            if prior_correct and not current_correct:
                regressions += 1
            prior_correct = current_correct
    unsupported = bool(
        result.get("status") == "validated"
        and (case.oracle is None or actual != case.oracle)
    )
    state_preserved = int(result.get("state_preserved_units") or 0)
    state_total = int(result.get("state_total_units") or 0)
    traceability = dict(result.get("traceability") or {})
    timed_out = any(
        bool((attempt.get("execution") or {}).get("timed_out"))
        for attempt in attempts
    ) or bool(result.get("timed_out"))
    row = {
        "case_id": case.case_id,
        "split": case.split,
        "category": case.category,
        "mode": case.mode,
        "expected_status": case.expected_status,
        "expected": case.oracle,
        "actual": actual,
        "passed": exact,
        "intent_accurate": bool(output_contract and status_correct),
        # An intentionally unresolved case has no executable computation to
        # assess. Keep it in intent/fail-closed metrics, but do not count the
        # absence of code as a first-run code failure.
        "first_run_applicable": (
            case.mode != "repair" and not expected_unresolved
        ),
        "first_run_executable": first_executable,
        "first_run_correct": bool(
            first_executable and not expected_unresolved and first_actual == case.oracle
        ),
        "semantic_correct": exact,
        "semantic_tests_run": semantic_tests,
        "semantic_tests_passed": semantic_tests_passed,
        "exact_result_correct": exact,
        "repair_eligible": repair_eligible,
        "repair_success": bool(repair_eligible and exact),
        "one_shot_repair": bool(repair_eligible and exact and repairs <= 1),
        "regressions": regressions,
        "unsupported_result": unsupported,
        "state_preserved_units": state_preserved,
        "state_total_units": state_total,
        "traceability": traceability,
        "patch_history": list(result.get("patch_history") or []),
        "final_implementation_success": exact,
        "final_correctness": exact,
        "converged": exact,
        "timed_out": timed_out,
        "false_verification": bool(
            result.get("status") == "validated" and not exact
        ),
        "silent_semantic_error": bool(
            result.get("status") == "validated" and not exact
        ),
        "regression": bool(regressions),
        "repairs": repairs,
        "requests": int(result.get("compute_request_count") or 0),
        "sandbox_runs": len(attempts),
        "sandbox_seconds": round(sum(
            float((attempt.get("execution") or {}).get("elapsed_seconds") or 0.0)
            for attempt in attempts
        ), 4),
        "elapsed_seconds": float(result.get("elapsed_seconds") or 0.0),
        "status": result.get("status"),
        "reason": str(result.get("rejection_reason") or ""),
        "attempt_diagnostics": [_attempt_trace(attempt) for attempt in attempts],
    }
    row["context_continuity"] = bool(
        traceability.get("same_agent_context")
        or (
            traceability.get("task_present")
        and traceability.get("code_present")
        and result.get("conversation_message_count")
        )
    )
    row["constraint_preserved"] = bool(
        exact and semantic_tests_passed
    )
    row["representation_drift"] = bool(
        any(not bool(patch.get("local_patch")) for patch in row["patch_history"])
    )
    row["same_failure_loop"] = bool(
        len([
            str(patch.get("failure_signature") or "")
            for patch in row["patch_history"]
            if patch.get("failure_signature")
        ])
        != len({
            str(patch.get("failure_signature") or "")
            for patch in row["patch_history"]
            if patch.get("failure_signature")
        })
    )
    if repair_eligible:
        row["failure_recovered"] = bool(exact)
        row["root_cause_localized"] = bool(
            exact and row["patch_history"]
            and all(bool(patch.get("failure_signature")) for patch in row["patch_history"])
        )
    if state_total:
        row["state_preserved"] = state_preserved == state_total
    row["failure_category"] = _classify_failure(row)
    return row


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = (len(ordered) - 1) * percentile
    low, high = math.floor(index), math.ceil(index)
    return round(
        ordered[low] + (ordered[high] - ordered[low]) * (index - low), 3
    )


def _gate(value: float | None, operation: str, threshold: float) -> bool:
    if value is None:
        return False
    if operation == ">=":
        return value >= threshold
    if operation == "<=":
        return value <= threshold
    if operation == "==":
        return value == threshold
    raise ValueError(f"unsupported gate operation: {operation}")


def summarize(
    rows: list[dict[str, Any]],
    *,
    repeats: list[dict[str, Any]] | None = None,
    sandbox: dict[str, Any] | None = None,
) -> dict[str, Any]:
    repeats = list(repeats or [])
    total = len(rows)
    repair_rows = [row for row in rows if row.get("repair_eligible")]
    repair_attempts = sum(int(row.get("repairs") or 0) for row in repair_rows)
    state_total = sum(int(row.get("state_total_units") or 0) for row in rows)
    state_preserved = sum(int(row.get("state_preserved_units") or 0) for row in rows)
    durations = [float(row.get("elapsed_seconds") or 0.0) for row in rows]

    def rate(field: str, source: list[dict[str, Any]] | None = None) -> float | None:
        selected = rows if source is None else source
        return round(sum(bool(row.get(field)) for row in selected) / len(selected), 4) if selected else None

    first_run_rows = [row for row in rows if row.get("first_run_applicable", True)]

    category_rates = {
        category: round(
            sum(bool(row.get("passed")) for row in rows if row.get("category") == category)
            / sum(row.get("category") == category for row in rows),
            4,
        )
        for category in sorted({str(row.get("category")) for row in rows})
    }
    metrics: dict[str, float | None] = {
        "intent_accuracy": rate("intent_accurate"),
        "first_run_executable": rate("first_run_executable", first_run_rows),
        "semantic_correctness": rate("semantic_correct"),
        "exact_accuracy": rate("exact_result_correct"),
        "repair_success": rate("repair_success", repair_rows),
        "one_shot_repair": rate("one_shot_repair", repair_rows),
        "regression_rate": round(
            sum(int(row.get("regressions") or 0) for row in rows) / max(1, repair_attempts), 4
        ),
        "repeat_agreement": rate("agreed", repeats),
        "unsupported_result_rate": rate("unsupported_result"),
        "state_preservation": round(state_preserved / state_total, 4) if state_total else None,
        "sandbox_success": float((sandbox or {}).get("success_rate") or 0.0),
        "timeout_unrecovered_rate": round(
            sum(
                not row.get("passed") and row.get("expected_status") == "validated"
                for row in rows
            ) / total,
            4,
        ) if total else None,
        "minimum_category_success": min(category_rates.values()) if category_rates else None,
    }
    gates = {
        name: _gate(metrics.get(name), operation, threshold)
        for name, (operation, threshold) in THRESHOLDS.items()
    }
    return {
        "cases": total,
        "metrics": metrics,
        "gates": gates,
        "release_ready": bool(total and all(gates.values())),
        "by_category": category_rates,
        "failure_categories": dict(Counter(
            row.get("failure_category") for row in rows if row.get("failure_category")
        )),
        "averages": {
            "model_requests": round(statistics.mean(
                int(row.get("requests") or 0) for row in rows
            ), 3) if rows else None,
            "repairs": round(statistics.mean(
                int(row.get("repairs") or 0) for row in rows
            ), 3) if rows else None,
            "sandbox_runs": round(statistics.mean(
                int(row.get("sandbox_runs") or 0) for row in rows
            ), 3) if rows else None,
        },
        "latency_seconds": {
            "p50": _percentile(durations, 0.50),
            "p95": _percentile(durations, 0.95),
            "mean": round(statistics.mean(durations), 3) if durations else None,
        },
        "repair_eligible_cases": len(repair_rows),
        "repeat_cases": len(repeats),
        "state_units": {"preserved": state_preserved, "total": state_total},
        "thresholds": {
            name: {"operation": operation, "value": threshold}
            for name, (operation, threshold) in THRESHOLDS.items()
        },
        "sandbox": sandbox or {},
    }


def sandbox_benchmark(runs: int = 100) -> dict[str, Any]:
    sandbox = CodeSandbox(timeout_seconds=3.0)
    expected = sum(range(100000))
    durations: list[float] = []
    successes = 0
    for _ in range(max(1, runs)):
        result = sandbox.run("print(sum(range(100000)))")
        durations.append(float(result.elapsed_seconds))
        successes += int(
            result.accepted and result.returncode == 0 and not result.timed_out
            and _answer(result.stdout) == expected
        )
    return {
        "runs": len(durations),
        "successes": successes,
        "success_rate": round(successes / len(durations), 4),
        "mean_seconds": round(statistics.mean(durations), 4),
        "p95_seconds": _percentile(durations, 0.95),
    }


def _selected_cases(split: str, category: str, limit: int) -> list[AcceptanceCase]:
    selected = [
        case for case in CASES
        if (split == "all" or case.split == split)
        and (not category or case.category == category)
    ]
    return selected[:limit] if limit > 0 else selected


def _repeat_selection(cases: list[AcceptanceCase]) -> list[AcceptanceCase]:
    selected: list[AcceptanceCase] = []
    for category in sorted({case.category for case in cases}):
        category_cases = [case for case in cases if case.category == category]
        selected.extend(category_cases[:2])
    return selected


def _public_row(row: dict[str, Any], *, include_diagnostics: bool) -> dict[str, Any]:
    if include_diagnostics:
        return row
    return {key: value for key, value in row.items() if key != "attempt_diagnostics"}


def _persisted_row(row: dict[str, Any]) -> dict[str, Any]:
    if row.get("split") != "holdout":
        return row
    allowed = {
        "case_id", "split", "category", "mode", "expected_status", "passed",
        "intent_accurate", "first_run_applicable", "first_run_executable",
        "semantic_correct", "semantic_tests_run", "semantic_tests_passed",
        "exact_result_correct", "repair_eligible", "repair_success",
        "one_shot_repair", "regressions", "unsupported_result",
        "state_preserved_units", "state_total_units", "repairs", "requests",
        "sandbox_runs", "sandbox_seconds", "elapsed_seconds", "status",
        "failure_category", "traceability", "patch_history",
        "context_continuity", "state_preserved", "final_implementation_success",
        "final_correctness", "converged", "timed_out", "false_verification",
        "silent_semantic_error",
        "constraint_preserved", "representation_drift", "same_failure_loop",
        "root_cause_localized", "failure_recovered", "regression",
    }
    return {key: value for key, value in row.items() if key in allowed}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--split", choices=("all", "dev", "holdout"), default="all")
    parser.add_argument("--category", choices=("normal", "semantic", "repair", "persistence", "pressure"), default="")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--sandbox-runs", type=int, default=100)
    parser.add_argument("--skip-repeats", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("output/codeagent_acceptance/acceptance.json"))
    args = parser.parse_args()
    selected = _selected_cases(args.split, args.category, args.limit)
    sandbox_result = sandbox_benchmark(args.sandbox_runs)
    manifest = {
        "cases": len(CASES),
        "selected": len(selected),
        "category_counts": dict(Counter(case.category for case in CASES)),
        "split_counts": dict(Counter(case.split for case in CASES)),
        "selected_split": args.split,
        "thresholds": THRESHOLDS,
        "sandbox": sandbox_result,
    }
    if not args.live:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(json.dumps(manifest))
        return 0 if sandbox_result["success_rate"] >= 0.99 else 1

    config = load_agent_config()
    if not config.intern_api_key:
        raise RuntimeError("INTERN_API_KEY not configured")
    workers = max(1, min(int(args.workers), int(config.intern_max_concurrency)))
    configure_request_controller(max_concurrency=workers)
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=100,
        max_retries=max(0, int(config.intern_max_retries)),
    )
    lock = threading.Lock()
    rows: list[dict[str, Any]] = []
    repeats: list[dict[str, Any]] = []

    def run_and_score(case: AcceptanceCase) -> dict[str, Any]:
        started = time.monotonic()
        try:
            return score_result(case, _run_case(case, config, client))
        except Exception as exc:  # noqa: BLE001
            row = {
                "case_id": case.case_id,
                "split": case.split,
                "category": case.category,
                "mode": case.mode,
                "expected_status": case.expected_status,
                "expected": case.oracle,
                "actual": None,
                "passed": False,
                "intent_accurate": False,
                "first_run_applicable": (
                    case.mode != "repair" and case.expected_status != "unresolved"
                ),
                "first_run_executable": False,
                "semantic_correct": False,
                "exact_result_correct": False,
                "repair_eligible": case.mode == "repair",
                "repair_success": False,
                "one_shot_repair": False,
                "regressions": 0,
                "unsupported_result": False,
                "state_preserved_units": 0,
                "state_total_units": 0,
                "repairs": 0,
                "requests": 0,
                "sandbox_runs": 0,
                "sandbox_seconds": 0.0,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "status": "exception",
                "reason": f"{type(exc).__name__}: {exc}",
                "attempt_diagnostics": [],
            }
            row["failure_category"] = _classify_failure(row)
            return row

    def persist() -> None:
        ordered = sorted(rows, key=lambda row: row["case_id"])
        summary = summarize(ordered, repeats=repeats, sandbox=sandbox_result)
        payload = {
            "model": config.intern_model,
            "manifest": manifest,
            "cases": [_persisted_row(row) for row in ordered],
            "repeats": repeats,
            "summary": summary,
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(run_and_score, case): case for case in selected}
        for future in as_completed(futures):
            row = future.result()
            with lock:
                rows.append(row)
                persist()
            # Windows consoles may use a legacy code page; model diagnostics
            # can contain Unicode even when the persisted JSON is UTF-8.
            print(json.dumps(_public_row(row, include_diagnostics=False), ensure_ascii=True), flush=True)

    if not args.skip_repeats and args.limit <= 0 and not args.category:
        primary = {row["case_id"]: row for row in rows}
        repeat_cases = _repeat_selection(selected)
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {executor.submit(run_and_score, case): case for case in repeat_cases}
            for future in as_completed(futures):
                row = future.result()
                original = primary[row["case_id"]]
                repeat = {
                    "case_id": row["case_id"],
                    "split": row["split"],
                    "original_status": original.get("status"),
                    "repeat_status": row.get("status"),
                    "original_actual": original.get("actual"),
                    "repeat_actual": row.get("actual"),
                    "original_reason": original.get("reason", ""),
                    "repeat_reason": row.get("reason", ""),
                    "original_failure_category": original.get("failure_category", ""),
                    "repeat_failure_category": row.get("failure_category", ""),
                    "agreed": (
                        original.get("status") == row.get("status")
                        and original.get("actual") == row.get("actual")
                    ),
                    "repeat_passed": row.get("passed"),
                }
                with lock:
                    repeats.append(repeat)
                    persist()
                print(json.dumps(repeat, ensure_ascii=True), flush=True)

    ordered = sorted(rows, key=lambda row: row["case_id"])
    summary = summarize(ordered, repeats=repeats, sandbox=sandbox_result)
    persist()
    print(json.dumps(summary, ensure_ascii=True), flush=True)
    return 0 if summary["release_ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
