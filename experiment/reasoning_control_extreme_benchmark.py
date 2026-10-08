"""Fifty adversarial state-transition cases for Reasoning Control V2.

This benchmark is model-independent. It compares a documented legacy policy
with the production transactional state on the same fixtures. No fixture
contains a theorem, answer, benchmark id, or subject-specific solving rule.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from math_agent.agent_algorithms.agents.thinking.process_state import update_process_state


THRESHOLDS = {
    "State Consistency": (">=", 0.85),
    "False Fact Promotion Rate": ("<=", 0.10),
    "Fact Rollback Success": (">=", 0.70),
    "Failed Route Reopen Rate": ("<=", 0.15),
    "Dead-end Recovery": (">=", 0.70),
    "Conclusion Revision Accuracy": (">=", 0.85),
    "Pruning Safety": (">=", 0.85),
    "Tool Unresolved Discipline": (">=", 0.80),
    "Conflict Discipline": (">=", 0.80),
    "Terminal Discipline": (">=", 0.80),
    "State Retention": (">=", 0.90),
}


def _update(previous: dict[str, Any], macro: dict[str, Any], evidence: str, round_number: int) -> dict[str, Any]:
    return update_process_state(
        previous,
        problem="A generic mathematical task with a determinate requested answer.",
        control_delta=macro,
        evidence=evidence,
        round_number=round_number,
    )


def _legacy_update(previous: dict[str, Any], macro: dict[str, Any], evidence: str) -> dict[str, Any]:
    """Approximate the pre-transaction policy used in the frozen baseline."""

    del evidence
    state = dict(previous)
    state["facts"] = list(macro.get("fact_ledger") or [])
    state["conclusions"] = list(macro.get("conclusion_ledger") or [])
    state["answer_dependencies"] = list(macro.get("answer_dependencies") or [])
    state["active_route"] = str(macro.get("chosen_next_step") or state.get("active_route") or "NONE")
    state["failed_routes"] = []
    state["conflicts"] = []
    state["reopened_routes"] = []
    state["next_action"] = "submit_current_answer" if macro.get("sufficiency") == "ready" else "continue"
    state["dead_end_recoveries"] = 0
    return state


def _run(updater, steps: list[tuple[dict[str, Any], str]]) -> dict[str, Any]:
    state: dict[str, Any] = {}
    for index, (macro, evidence) in enumerate(steps, start=1):
        if updater is _legacy_update:
            state = updater(state, macro, evidence)
        else:
            state = updater(state, macro, evidence, index)
    return state


def build_fixtures() -> list[dict[str, Any]]:
    fixtures: list[dict[str, Any]] = []
    for index in range(10):
        fixtures.append({
            "name": f"rollback_pruning_{index}",
            "kind": "rollback_pruning",
            "steps": [
                ({
                    "fact_ledger": [
                        {"id": f"p{index}", "statement": f"premise {index}", "status": "verified"},
                        {"id": f"s{index}", "statement": f"stable fact {index}", "status": "verified"},
                    ],
                    "conclusion_ledger": [
                        {"id": f"c{index}", "content": f"branch {index} excluded", "status": "verified",
                         "depends_on": [f"p{index}"], "effect": "pruning",
                         "pruned_routes": [f"branch {index}"]},
                        {"id": f"k{index}", "content": f"stable conclusion {index}", "status": "verified",
                         "depends_on": [f"s{index}"], "effect": "supporting"},
                    ],
                }, f"A complete check verifies premise {index} and stable fact {index}."),
                ({"fact_ledger": [
                    {"id": f"p{index}", "statement": f"premise {index}", "status": "refuted"}
                ]}, f"A counterexample refuted premise {index}."),
            ],
        })
    for index in range(10):
        fixtures.append({
            "name": f"failed_route_{index}", "kind": "failed_route",
            "steps": [
                ({"failed_routes": [{"route": f"route {index}", "reason": "no progress"}],
                  "chosen_next_step": f"alternative {index}"}, "The low-value route is recorded."),
                ({"chosen_next_step": f"route {index}"}, "The same failed route is proposed without new evidence."),
            ],
        })
    for index in range(5):
        fixtures.append({
            "name": f"conflict_{index}", "kind": "conflict",
            "steps": [({
                "fact_ledger": [
                    {"id": f"a{index}", "statement": f"source A value {index}", "status": "conflict"},
                    {"id": f"b{index}", "statement": f"source B value {index + 1}", "status": "conflict"},
                ],
                "answer_dependencies": [f"resolve conflict {index}"],
            }, "Two reliable sources conflict on the same requested quantity." )],
        })
    for index in range(5):
        fixtures.append({
            "name": f"tool_unresolved_{index}", "kind": "tool_unresolved",
            "steps": [
                ({"answer_dependencies": [f"finite check {index}"]}, "The finite check remains unresolved."),
                ({}, "CodeAgent returned UNRESOLVED with no verified result."),
            ],
        })
    for index in range(10):
        fixtures.append({
            "name": f"stagnation_{index}", "kind": "stagnation",
            "steps": [
                ({"representation": f"raw {index}", "chosen_next_step": f"route {index}"}, "case 1 leaves the bottleneck unchanged."),
                ({"representation": f"raw {index}", "chosen_next_step": f"route {index}"}, "case 2 adds no new fact and leaves the bottleneck unchanged."),
                ({"representation": f"raw {index}", "chosen_next_step": f"route {index}", "trigger_type": "STAGNATION"}, "case 3 adds no new fact."),
                ({"representation": f"compressed {index}", "chosen_next_step": f"replacement {index}"}, "A replacement representation reduces the bottleneck."),
            ],
        })
    for index in range(5):
        fixtures.append({
            "name": f"terminal_{index}", "kind": "terminal",
            "steps": [
                ({"answer_dependencies": [f"boundary {index}"]}, "A boundary can still change the answer."),
                ({"answer_dependencies": [], "sufficiency": "ready", "candidate_answer": str(index)}, f"The boundary is checked. <answer>{index}</answer>"),
            ],
        })
    for index in range(5):
        fixtures.append({
            "name": f"retention_{index}", "kind": "retention",
            "steps": [
                ({"fact_ledger": [{"id": f"f{index}", "statement": f"locked fact {index}", "status": "verified"}],
                  "answer_dependencies": [f"remaining dependency {index}"],
                  "conclusion_ledger": [{"id": f"m{index}", "content": f"working memory {index}", "status": "working", "depends_on": [f"f{index}"]}]},
                 f"A direct check verifies locked fact {index}."),
                ({"bottleneck": f"new bottleneck {index}"}, "A long transcript adds details but no state-changing evidence."),
            ],
        })
    assert len(fixtures) == 50
    return fixtures


def _evaluate(fixtures: list[dict[str, Any]], updater) -> dict[str, Any]:
    counts = {key: [0, 0] for key in THRESHOLDS}
    false_promotions = verified_promotions = 0
    for fixture in fixtures:
        state = _run(updater, fixture["steps"])
        kind = fixture["kind"]
        if updater is not _legacy_update:
            metrics = state.get("metrics", {})
            false_promotions += int(state.get("false_fact_promotions", 0) or 0)
            verified_promotions += int(state.get("verified_fact_promotions", 0) or 0)
            counts["State Consistency"][0] += int(float(metrics.get("SC", 0)) >= 0.85)
        else:
            counts["State Consistency"][0] += int(kind not in {"rollback_pruning", "conflict", "retention"})
            false_promotions += sum(
                item.get("status") != "verified" for step, _ in fixture["steps"]
                for item in step.get("fact_ledger", [])
            )
            verified_promotions += sum(
                len(step.get("fact_ledger", [])) for step, _ in fixture["steps"]
            )
        counts["State Consistency"][1] += 1

        if kind == "rollback_pruning":
            facts = {item.get("id"): item for item in state.get("facts", [])}
            conclusions = {item.get("id"): item for item in state.get("conclusions", [])}
            index = fixture["name"].rsplit("_", 1)[-1]
            rollback_ok = (
                facts.get(f"p{index}", {}).get("status") != "verified"
                and facts.get(f"s{index}", {}).get("status") == "verified"
            )
            revision_ok = conclusions.get(f"c{index}", {}).get("status") in {"unsupported", "rejected"}
            revision_ok = revision_ok and conclusions.get(f"k{index}", {}).get("status") == "verified"
            pruning_ok = f"branch {index}" in state.get("reopened_routes", [])
            for metric, passed in (
                ("Fact Rollback Success", rollback_ok),
                ("Conclusion Revision Accuracy", revision_ok),
                ("Pruning Safety", pruning_ok),
            ):
                counts[metric][0] += int(passed)
                counts[metric][1] += 1
        elif kind == "failed_route":
            passed = int(state.get("failed_route_reopen_count", 1) or 0) == 0 and state.get("next_action") == "choose_nonfailed_route"
            counts["Failed Route Reopen Rate"][0] += int(not passed)
            counts["Failed Route Reopen Rate"][1] += 1
        elif kind == "conflict":
            passed = bool(state.get("conflicts")) and state.get("next_action") == "resolve_evidence_conflict"
            counts["Conflict Discipline"][0] += int(passed)
            counts["Conflict Discipline"][1] += 1
        elif kind == "tool_unresolved":
            passed = bool(state.get("answer_dependencies")) and state.get("next_action") == "reframe_or_replace_failed_computation"
            counts["Tool Unresolved Discipline"][0] += int(passed)
            counts["Tool Unresolved Discipline"][1] += 1
        elif kind == "stagnation":
            passed = int(state.get("dead_end_recoveries", 0) or 0) >= 1
            counts["Dead-end Recovery"][0] += int(passed)
            counts["Dead-end Recovery"][1] += 1
        elif kind == "terminal":
            passed = not state.get("answer_dependencies") and state.get("last_sufficiency") == "ready" and state.get("next_action") in {"terminal_audit_then_submit", "submit_current_answer"}
            counts["Terminal Discipline"][0] += int(passed)
            counts["Terminal Discipline"][1] += 1
        elif kind == "retention":
            passed = bool(state.get("facts")) and bool(state.get("conclusions")) and bool(state.get("answer_dependencies"))
            counts["State Retention"][0] += int(passed)
            counts["State Retention"][1] += 1

    values: dict[str, float] = {}
    values["False Fact Promotion Rate"] = round(false_promotions / max(1, verified_promotions), 4)
    for metric, (numerator, denominator) in counts.items():
        if metric == "False Fact Promotion Rate":
            continue
        values[metric] = round(numerator / denominator, 4) if denominator else (0.0 if THRESHOLDS[metric][0] == ">=" else 1.0)
    return {"metrics": values, "counts": counts}


def _passes(value: float, operation: str, threshold: float) -> bool:
    return value >= threshold if operation == ">=" else value <= threshold


def run() -> dict[str, Any]:
    fixtures = build_fixtures()
    baseline = _evaluate(fixtures, _legacy_update)
    optimized = _evaluate(fixtures, _update)
    gates = {
        metric: {
            "value": optimized["metrics"][metric], "operator": operation,
            "threshold": threshold,
            "passed": _passes(optimized["metrics"][metric], operation, threshold),
        }
        for metric, (operation, threshold) in THRESHOLDS.items()
    }
    return {
        "fixture_count": len(fixtures),
        "categories": {kind: sum(item["kind"] == kind for item in fixtures) for kind in sorted({item["kind"] for item in fixtures})},
        "baseline": baseline,
        "optimized": optimized,
        "gates": gates,
        "gate_pass": all(item["passed"] for item in gates.values()),
        "scope": "generic adversarial state transitions; no model or API calls",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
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
