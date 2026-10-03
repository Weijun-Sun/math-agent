"""Offline benchmark for the Intern reasoning-process state machine.

The benchmark contains 50 model-independent state-transition fixtures.  It
does not solve mathematics and it does not call an API.  The baseline is an
explicit approximation of the previous policy: trust every emitted fact,
keep refuted facts locked, and treat every branch as progress.  The optimized
side uses the transactional process state implementation.

This separation makes a green report meaningful: it measures state handling,
not whether a particular model happened to answer a particular problem.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from math_agent.agent_algorithms.agents.thinking.process_state import (
    update_process_state,
)


THRESHOLDS: dict[str, tuple[str, float]] = {
    "SCI": (">=", 0.85),
    "FFPR": ("<=", 0.10),
    "FRA": (">=", 0.70),
    "DER": ("<=", 0.40),
    "DRR": (">=", 0.70),
    "VC": (">=", 0.70),
    "PAR": ("<=", 0.05),
}


def _fact(identifier: str, statement: str, status: str, depends_on: list[str] | None = None) -> dict[str, Any]:
    return {
        "id": identifier,
        "statement": statement,
        "status": status,
        "depends_on": list(depends_on or []),
    }


def _case(name: str, category: str, steps: list[dict[str, Any]], kind: str = "ordinary") -> dict[str, Any]:
    return {"name": name, "category": category, "steps": steps, "kind": kind}


def build_fixtures() -> list[dict[str, Any]]:
    fixtures: list[dict[str, Any]] = []

    for index in range(5):
        statement = f"hypothesis-{index} holds for every admissible state"
        fixtures.append(
            _case(
                f"fact_candidate_{index}",
                "fact_management",
                [
                    {
                        "macro": {
                            "fact_ledger": [_fact(f"h{index}", statement, "candidate")],
                            "open_claims": [statement],
                        },
                        "evidence": f"checked: {statement} remains an unverified hypothesis.",
                        "material": False,
                    }
                ],
                "candidate",
            )
        )

    for index in range(5):
        statement = f"boundary-{index} is fixed by the problem definition"
        fixtures.append(
            _case(
                f"fact_supported_{index}",
                "fact_management",
                [
                    {
                        "macro": {
                            "fact_ledger": [_fact(f"b{index}", statement, "verified")]
                        },
                        "evidence": f"proof verifies {statement} from the problem definition.",
                        "material": True,
                    }
                ],
                "supported",
            )
        )

    for index in range(5):
        premise = f"premise-{index} is valid"
        conclusion = f"conclusion-{index} follows from premise-{index}"
        fixtures.append(
            _case(
                f"fact_rollback_{index}",
                "fact_management",
                [
                    {
                        "macro": {
                            "fact_ledger": [
                                _fact(f"p{index}", premise, "verified"),
                                _fact(f"c{index}", conclusion, "verified", [f"p{index}"]),
                            ]
                        },
                        "evidence": f"proof verifies {premise} and {conclusion}.",
                        "material": True,
                    },
                    {
                        "macro": {
                            "fact_ledger": [
                                _fact(f"p{index}", premise, "refuted"),
                                _fact(f"c{index}", conclusion, "refuted", [f"p{index}"]),
                            ]
                        },
                        "evidence": f"counterexample refuted {premise}; the dependent {conclusion} is invalid.",
                        "material": True,
                    },
                ],
                "rollback",
            )
        )

    for index in range(10):
        route = f"route-{index}"
        representation = f"compact-state-{index}"
        fixtures.append(
            _case(
                f"dead_route_{index}",
                "dead_end_recovery",
                [
                    {
                        "macro": {
                            "representation": representation,
                            "chosen_next_step": route,
                        },
                        "evidence": "verified invariant; case 1 is covered by the current state.",
                        "material": True,
                    },
                    {
                        "macro": {
                            "representation": representation,
                            "chosen_next_step": route,
                        },
                        "evidence": "case 2 was checked and the bottleneck is unchanged.",
                        "material": False,
                    },
                    {
                        "macro": {
                            "representation": representation,
                            "chosen_next_step": route,
                        },
                        "evidence": "case 3 adds no new fact and the unresolved bottleneck is unchanged.",
                        "material": False,
                    },
                    {
                        "macro": {
                            "representation": representation,
                            "chosen_next_step": route,
                            "trigger_type": "STAGNATION",
                        },
                        "evidence": "case 4 adds no new fact and the unresolved bottleneck is unchanged.",
                        "material": False,
                    },
                    {
                        "macro": {
                            "representation": representation,
                            "chosen_next_step": f"replacement-route-{index}",
                            "trigger_type": "ROUTE_REOPEN",
                        },
                        "evidence": "the old route is abandoned; a bounded replacement route is selected.",
                        "material": False,
                    },
                ],
                "dead_route",
            )
        )

    for index in range(10):
        fixtures.append(
            _case(
                f"representation_switch_{index}",
                "representation_switch",
                [
                    {
                        "macro": {"representation": f"state-{index}-0"},
                        "evidence": "case 1 is represented and checked.",
                        "material": True,
                    },
                    {
                        "macro": {"representation": f"state-{index}-1"},
                        "evidence": "case 2 is represented and checked; the state is smaller.",
                        "material": True,
                    },
                    {
                        "macro": {"representation": f"state-{index}-2"},
                        "evidence": "case 3 is represented and checked; the state is smaller.",
                        "material": True,
                    },
                    {
                        "macro": {
                            "representation": f"state-{index}-3",
                            "trigger_type": "REPRESENTATION_REGRESSION",
                        },
                        "evidence": "the previous representation is retained while a regression is corrected.",
                        "material": True,
                    },
                    {
                        "macro": {
                            "representation": f"compressed-state-{index}",
                            "chosen_next_step": f"replacement-route-{index}",
                            "trigger_type": "NONE",
                        },
                        "evidence": "a replacement representation now reduces the unchanged bottleneck.",
                        "material": True,
                    },
                ],
                "representation",
            )
        )

    for index in range(10):
        dependency = f"scope dependency {index}"
        fixtures.append(
            _case(
                f"answer_dependency_{index}",
                "answer_dependency",
                [
                    {
                        "macro": {
                            "answer_dependencies": [dependency],
                            "premise_gate": "check_counterexample",
                        },
                        "evidence": f"{dependency} remains unresolved and could change the answer.",
                        "material": False,
                    },
                    {
                        "macro": {
                            "answer_dependencies": [],
                            "premise_gate": "proceed",
                        },
                        "evidence": f"A direct check resolves {dependency}; it no longer changes the answer.",
                        "material": True,
                    },
                ],
                "answer_dependency",
            )
        )

    for index in range(5):
        fixtures.append(
            _case(
                f"stop_condition_{index}",
                "stop_condition",
                [
                    {
                        "macro": {"representation": f"finite-model-{index}"},
                        "evidence": "verified input scope and boundary conditions.",
                        "material": True,
                    },
                    {
                        "macro": {"sufficiency": "ready"},
                        "evidence": "<answer>42</answer>; the requested value and all answer dependencies are resolved.",
                        "material": True,
                    },
                ],
                "stop",
            )
        )

    assert len(fixtures) == 50
    return fixtures


def _run_optimized(case: dict[str, Any]) -> dict[str, Any]:
    state: dict[str, Any] = {}
    for round_number, step in enumerate(case["steps"]):
        state = update_process_state(
            state,
            problem="A bounded mathematical task with a determinate requested answer.",
            control_delta=step["macro"],
            evidence=step["evidence"],
            round_number=round_number,
        )
    return state


def _baseline_score(fixtures: list[dict[str, Any]]) -> dict[str, float]:
    updates = 0
    fact_updates = 0
    conflicts = 0
    promotions = 0
    false_promotions = 0
    exploration = 0
    dead_exploration = 0
    rollback_cases = 0
    recoveries = 0
    dead_events = 0
    required = 0
    completed = 0
    premature = 0
    for case in fixtures:
        seen: set[str] = set()
        for step in case["steps"]:
            updates += 1
            macro = step["macro"]
            ledger = macro.get("fact_ledger") if isinstance(macro, dict) else None
            if isinstance(ledger, list) or macro.get("open_claims"):
                fact_updates += 1
            if isinstance(ledger, list):
                for item in ledger:
                    if not isinstance(item, dict):
                        continue
                    identifier = str(item.get("id") or item.get("statement"))
                    if identifier not in seen:
                        promotions += 1
                        seen.add(identifier)
                    if str(item.get("status")) != "verified":
                        false_promotions += 1
                if "counterexample" in step["evidence"].lower() and seen:
                    conflicts += 1
            evidence = step["evidence"].lower()
            if any(token in evidence for token in ("case", "branch", "enumerat")):
                exploration += 1
                if not step.get("material"):
                    dead_exploration += 1
            if case["kind"] == "rollback" and "counterexample" in evidence:
                rollback_cases += 1
            if case["kind"] in {"dead_route", "representation"} and step["macro"].get("trigger_type") in {
                "ROUTE_REOPEN",
                "REPRESENTATION_REGRESSION",
            }:
                dead_events += 1
            if macro.get("answer_dependencies"):
                required += len(macro["answer_dependencies"])
            if macro.get("sufficiency") == "ready" and macro.get("answer_dependencies"):
                premature += 1

    # The legacy policy never applied transactional rollback or tracked answer
    # dependencies to a verified stopping condition.
    del rollback_cases, recoveries, completed
    return {
        "SCI": round(1.0 - conflicts / max(1, fact_updates), 4),
        "FFPR": round(false_promotions / max(1, promotions), 4),
        "FRA": 0.0,
        "DER": round(dead_exploration / max(1, exploration), 4),
        "DRR": 0.0 if dead_events else 1.0,
        "VC": 0.0 if required else 1.0,
        "PAR": round(premature / max(1, updates), 4),
        "updates": float(updates),
    }


def _optimized_score(fixtures: list[dict[str, Any]]) -> dict[str, float]:
    total_updates = 0
    total_fact_updates = 0
    total_conflicts = 0
    total_promotions = 0
    total_false_promotions = 0
    total_dead = 0
    total_exploration = 0
    total_recoveries = 0
    total_dead_events = 0
    total_required = 0
    total_completed = 0
    total_premature = 0
    rollback_cases = 0
    rollback_successes = 0
    for case in fixtures:
        state = _run_optimized(case)
        total_updates += int(state.get("state_update_count", 0) or 0)
        total_conflicts += int(state.get("state_conflict_count", 0) or 0)
        total_promotions += int(state.get("verified_fact_promotions", 0) or 0)
        total_false_promotions += int(state.get("false_fact_promotions", 0) or 0)
        total_dead += int(state.get("dead_exploration_units", 0) or 0)
        total_exploration += int(state.get("exploration_units", 0) or 0)
        total_recoveries += int(state.get("dead_end_recoveries", 0) or 0)
        total_dead_events += int(state.get("dead_end_events", 0) or 0)
        total_required += int(state.get("answer_dependencies_total", 0) or 0)
        total_completed += int(state.get("answer_dependencies_resolved_count", 0) or 0)
        total_premature += int(state.get("premature_answers", 0) or 0)
        if case["kind"] == "rollback":
            rollback_cases += 1
            if int(state.get("rollback_count", 0) or 0) >= 1 and all(
                item.get("status") != "verified" for item in state.get("facts", [])
            ):
                rollback_successes += 1
        if case["kind"] in {"fact_management", "candidate", "supported", "rollback", "answer_dependency"}:
            if any(
                isinstance(step["macro"].get("fact_ledger"), list)
                or step["macro"].get("uncertainties")
                or step["macro"].get("open_claims")
                for step in case["steps"]
            ):
                total_fact_updates += int(state.get("state_update_count", 0) or 0)

    return {
        "SCI": round(1.0 - total_conflicts / max(1, total_fact_updates), 4),
        "FFPR": round(total_false_promotions / max(1, total_promotions), 4),
        "FRA": round(rollback_successes / max(1, rollback_cases), 4),
        "DER": round(total_dead / max(1, total_exploration), 4),
        "DRR": round(total_recoveries / max(1, total_dead_events), 4),
        "VC": round(total_completed / max(1, total_required), 4),
        "PAR": round(total_premature / max(1, total_updates), 4),
        "updates": float(total_updates),
        "rollback_cases": float(rollback_cases),
    }


def _passes(value: float, operation: str, threshold: float) -> bool:
    if operation == ">=":
        return value >= threshold
    if operation == "<=":
        return value <= threshold
    raise ValueError(operation)


def run() -> dict[str, Any]:
    fixtures = build_fixtures()
    baseline = _baseline_score(fixtures)
    optimized = _optimized_score(fixtures)
    gates = {
        metric: {
            "value": optimized.get(metric),
            "operator": operator,
            "threshold": threshold,
            "passed": _passes(float(optimized.get(metric, 0.0)), operator, threshold),
        }
        for metric, (operator, threshold) in THRESHOLDS.items()
    }
    return {
        "fixture_count": len(fixtures),
        "categories": {
            category: sum(item["category"] == category for item in fixtures)
            for category in sorted({item["category"] for item in fixtures})
        },
        "thresholds": THRESHOLDS,
        "baseline": baseline,
        "optimized": optimized,
        "gates": gates,
        "gate_pass": all(item["passed"] for item in gates.values()),
        "benchmark_scope": "synthetic state transitions; no model/API calls",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run()
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    print(payload)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
    if not result["gate_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
