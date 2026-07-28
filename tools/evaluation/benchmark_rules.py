"""Benchmark the current deterministic rule-solver layer.

This script does not call the LLM and does not require an API key. It loads
``data/dev_extra.jsonl``, runs ``math_agent.rule_tools.rule_solvers.solve_by_rules`` for
each problem, and reports hit/correct statistics.

Usage:
    python tools/evaluation/benchmark_rules.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from math_agent.verification import answer_check, rule_solvers


DEFAULT_INPUT = ROOT / "data" / "dev_extra.jsonl"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    problems: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file):
            if not line.strip():
                continue
            item = json.loads(line)
            item.setdefault("idx", line_number)
            problems.append(item)
    return problems


def main() -> None:
    problems = load_jsonl(DEFAULT_INPUT)

    print(f"Input: {DEFAULT_INPUT.relative_to(ROOT)}")
    print(f"Loaded {len(problems)} problems")
    print("=" * 96)
    print(f"{'idx':>4} {'subject':<18} {'rule':<30} {'engine':<12} {'answer':<12} {'status':<8}")
    print("-" * 96)

    total = len(problems)
    hit = 0
    correct = 0
    by_rule: dict[str, dict[str, int]] = {}

    for item in problems:
        subject = str(item.get("subject", "general"))
        priority = rule_solvers.rule_priority_for_subject(subject)
        result = rule_solvers.solve_by_rules(item["problem"], subject, priority)

        if result is None:
            status = "missing"
            rule = "-"
            engine = "-"
            predicted = ""
        else:
            hit += 1
            rule = result.rule or "-"
            engine = result.engine or "-"
            predicted = result.final_answer
            check = answer_check.answers_match(predicted, item.get("answer", ""))
            if check.gold_match:
                correct += 1
                status = "correct"
            else:
                status = "wrong"

            bucket = by_rule.setdefault(rule, {"hit": 0, "correct": 0})
            bucket["hit"] += 1
            if status == "correct":
                bucket["correct"] += 1

        print(
            f"{item['idx']:>4} {subject[:18]:<18} {rule[:30]:<30} "
            f"{engine[:12]:<12} {str(predicted)[:12]:<12} {status:<8}"
        )

    print("=" * 96)
    print(f"Rule hit:      {hit}/{total} ({hit / total * 100:.2f}%)")
    print(f"Rule correct:  {correct}/{total} ({correct / total * 100:.2f}%)")
    if hit:
        print(f"Correct on hit: {correct}/{hit} ({correct / hit * 100:.2f}%)")

    if by_rule:
        print("\nBy rule:")
        for rule, stats in sorted(by_rule.items()):
            rule_hit = stats["hit"]
            rule_correct = stats["correct"]
            print(f"  {rule}: {rule_correct}/{rule_hit} correct")


if __name__ == "__main__":
    main()

