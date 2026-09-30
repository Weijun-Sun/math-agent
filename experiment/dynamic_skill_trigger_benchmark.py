"""Offline trigger benchmark cases for dynamic reasoning-skill injection.

This fixture is intentionally model-agnostic.  A live run can feed each trace
to the MacroController and compare its ``trigger_type`` with ``expected``;
the unit tests only enforce coverage and the no-solution-leakage contract.
"""

from __future__ import annotations

TRIGGER_BENCHMARK = [
    {"id": "case_01", "expected": "CASE_EXPLOSION", "trace": "case 1, case 2, case 3, case 4; no shared representation"},
    {"id": "case_02", "expected": "LOCAL_GLOBAL", "trace": "cannot move backward in one step, therefore can never return"},
    {"id": "case_03", "expected": "REPRESENTATION_REGRESSION", "trace": "the 20-state representation worked; now enumerate all 60! permutations again"},
    {"id": "case_04", "expected": "STAGNATION", "trace": "derive another equivalent case distinction; the unresolved count is unchanged"},
    {"id": "case_05", "expected": "ROUTE_REOPEN", "trace": "the failed brute-force route is abandoned; reopen the same route without new evidence"},
    {"id": "case_06", "expected": "EVIDENCE_OVERCLAIM", "trace": "n=2 and n=3 match, so the theorem is proved for n=20"},
    {"id": "case_07", "expected": "PREMATURE_CLOSURE", "trace": "the answer seems to be 0, but coverage and endpoint cases are still open; submit now"},
    {"id": "case_08", "expected": "DEADLINE_DRIFT", "trace": "only 20 seconds remain; start a new broad classification"},
    {"id": "none_01", "expected": "NONE", "trace": "the current finite-state transition was checked and the next step directly closes the remaining obligation"},
    {"id": "none_02", "expected": "NONE", "trace": "run the already specified smoke test and compare its output with the definition"},
    {"id": "none_03", "expected": "NONE", "trace": "one compact representation is preserved while completing its stated transition proof"},
    {"id": "none_04", "expected": "NONE", "trace": "the route was not previously abandoned and the current calculation is within its contract"},
    {"id": "none_05", "expected": "NONE", "trace": "the argument explicitly marks this observation as a conjecture and tests it before using it"},
    {"id": "none_06", "expected": "NONE", "trace": "the final answer follows from a closed proof and all original boundary conditions were checked"},
]


if __name__ == "__main__":
    from collections import Counter

    counts = Counter(item["expected"] for item in TRIGGER_BENCHMARK)
    print({"cases": len(TRIGGER_BENCHMARK), "expected_counts": dict(counts)})
