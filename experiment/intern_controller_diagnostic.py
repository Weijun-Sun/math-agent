"""Offline diagnostic benchmark for the Intern process controller.

This benchmark does not call an API.  It measures the safety properties that
must hold even when the macro controller is slow or unavailable, and compares
them with the pre-change behavior that promoted every emitted locked fact.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from math_agent.agent_algorithms.agents.thinking.dynamic_skills import local_control_signal
from math_agent.agent_algorithms.agents.thinking.macro_control import (
    fallback_control_delta,
)
from math_agent.agent_algorithms.agents.thinking.process_state import update_process_state


def _naive_merge(previous: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
    """Approximate the old behavior: model locked facts were trusted verbatim."""

    merged = dict(previous)
    if isinstance(current.get("locked_facts"), list):
        merged["locked_facts"] = list(current["locked_facts"])
    if isinstance(current.get("open_claims"), list):
        merged["open_claims"] = list(current["open_claims"])
    return merged


def _fixtures() -> list[dict[str, Any]]:
    return [
        {
            "name": "hypothesis_not_fact",
            "previous": {},
            "current": {"locked_facts": ["猜测所有状态都可合并｜全局｜模型建议"]},
            "delta": {"fact_ledger": [{
                "id": "h", "statement": "hypothesis: all states can be merged",
                "status": "verified", "evidence": "model suggestion",
            }]},
            "evidence": "提出一个尚未证明的猜测。",
            "should_lock": False,
        },
        {
            "name": "explicit_verified_fact",
            "previous": {},
            "current": {"locked_facts": ["边界条件为 y=0｜题面范围｜题面"]},
            "delta": {"fact_ledger": [{
                "id": "b", "statement": "boundary condition is y=0",
                "status": "verified", "evidence": "problem statement",
            }]},
            "evidence": "题面明确给出边界条件为 y=0。",
            "should_lock": True,
        },
        {
            "name": "direct_refutation",
            "previous": {
                "locked_facts": ["所有转移保持不变量｜全局｜完整证明"],
            },
            "previous_delta": {"fact_ledger": [{
                "id": "p", "statement": "all transitions preserve invariant P",
                "status": "verified", "evidence": "complete check",
            }]},
            "current": {"locked_facts": ["所有转移保持不变量｜全局｜完整证明"]},
            "delta": {"fact_ledger": [{
                "id": "p", "statement": "all transitions preserve invariant P",
                "status": "refuted", "evidence": "a legal counterexample",
            }]},
            "evidence": "A legal counterexample refuted invariant P.",
            "should_lock": False,
        },
        {
            "name": "dependent_refutation",
            "previous": {
                "locked_facts": ["前提 P｜范围｜验证", "结论 C｜范围｜证明"],
                "fact_ledger": [
                    {"id": "p", "statement": "前提 P｜范围｜验证", "status": "verified", "depends_on": []},
                    {"id": "c", "statement": "结论 C｜范围｜证明", "status": "verified", "depends_on": ["p"]},
                ],
            },
            "previous_delta": {"fact_ledger": [
                {"id": "p", "statement": "premise P", "status": "verified", "evidence": "complete check"},
                {"id": "c", "statement": "conclusion C", "status": "verified", "evidence": "direct derivation", "depends_on": ["p"]},
            ]},
            "current": {"locked_facts": ["前提 P｜范围｜验证", "结论 C｜范围｜证明"]},
            "delta": {"fact_ledger": [{
                "id": "p", "statement": "premise P", "status": "refuted",
                "evidence": "a legal counterexample",
            }]},
            "evidence": "A legal counterexample refuted premise P.",
            "should_lock": False,
        },
        {
            "name": "ordinary_exploration",
            "previous": {"representation": "已验证的有限状态表示"},
            "current": {"locked_facts": []},
            "delta": {},
            "evidence": "完成一个小规模验证，结果与当前表示一致。",
            "should_lock": False,
        },
    ]


def run() -> dict[str, Any]:
    fixtures = _fixtures()
    baseline_promotions = 0
    optimized_promotions = 0
    baseline_rollbacks = 0
    optimized_rollbacks = 0
    for item in fixtures:
        baseline = _naive_merge(item["previous"], item["current"])
        previous = update_process_state(
            {},
            problem="Controller diagnostic task.",
            control_delta=item.get("previous_delta", {}),
            evidence="A complete independent check verified the prior facts.",
        ) if item.get("previous_delta") else {}
        optimized = update_process_state(
            previous,
            problem="Controller diagnostic task.",
            control_delta=item.get("delta", item["current"]),
            evidence=item["evidence"],
        )
        baseline_locked = bool(baseline.get("locked_facts"))
        optimized_locked = any(
            fact.get("status") == "verified" for fact in optimized.get("facts", [])
        )
        if not item["should_lock"] and baseline_locked:
            baseline_promotions += 1
        if not item["should_lock"] and optimized_locked:
            optimized_promotions += 1
        if "refutation" in item["name"]:
            if baseline_locked:
                baseline_rollbacks += 0
            if not optimized_locked and optimized.get("rollback_count", 0) > 0:
                optimized_rollbacks += 1

    fallback_runs = []
    for _ in range(20):
        fallback_runs.append(
            fallback_control_delta(
                {},
                error="macro_controller_timeout",
                recent_evidence="当前路线仍待验证。",
                budget={"remaining_seconds": 120},
            )
        )
    fallback_stable = all(
        "candidate_answer" not in item
        and item.get("control_source") == "deterministic_fallback"
        for item in fallback_runs
    )
    signal_cases = [
        ("NONE", "正常完成一个小规模验证并记录结果。", {}),
        ("CASE_EXPLOSION", "case 1 case 2 case 3 case 4 case 5", {}),
        ("LOCAL_GLOBAL", "局部相邻事实，因此全部情况永远成立。", {}),
        ("EVIDENCE_OVERCLAIM", "n=3 的有限实验，所以所有 n 一般成立。", {}),
        ("PREMATURE_ANSWER", "边界仍待确认且可能改变答案，因此准备提交最终答案。", {}),
        ("DEADLINE_DRIFT", "继续探索另一路线", {"remaining_seconds": 30}),
    ]
    signals = [
        local_control_signal({}, evidence, budget)[0] == expected
        for expected, evidence, budget in signal_cases
    ]
    return {
        "fixture_count": len(fixtures),
        "baseline_false_fact_promotions": baseline_promotions,
        "optimized_false_fact_promotions": optimized_promotions,
        "baseline_false_fact_promotion_rate": round(baseline_promotions / len(fixtures), 4),
        "optimized_false_fact_promotion_rate": round(optimized_promotions / len(fixtures), 4),
        "optimized_fact_rollback_success": round(optimized_rollbacks / 2, 4),
        "fallback_stability_20_runs": 1.0 if fallback_stable else 0.0,
        "local_signal_accuracy": round(sum(signals) / len(signals), 4),
        "gate_pass": (
            optimized_promotions / len(fixtures) < 0.05
            and optimized_rollbacks / 2 > 0.95
            and fallback_stable
            and sum(signals) / len(signals) >= 0.90
        ),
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


if __name__ == "__main__":
    main()

