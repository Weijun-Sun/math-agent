"""Evaluate the local 18-category competition Skill pack.

The report distinguishes deterministic package/routing evidence from model answer
accuracy, which requires a live Intern-S1 A/B run.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
CARD_ROOT = REPO_ROOT / "math_agent" / "knowledge" / "skills" / "cards"
MANIFEST_PATH = CARD_ROOT / "competition_skill_manifest.json"
ROUTER_GOLD_PATH = REPO_ROOT / "data" / "eval_datasets" / "competition_skill_router_gold.jsonl"
JSON_REPORT = REPO_ROOT / "reports" / "competition_skill_pack_evaluation.json"
MD_REPORT = REPO_ROOT / "reports" / "competition_skill_pack_evaluation.md"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def evaluate(run_tests: bool = False) -> dict[str, Any]:
    from math_agent.knowledge.skills import DEFAULT_SKILL_REGISTRY, resolve_skill_cards
    from math_agent.knowledge.taxonomy.competition_categories import (
        COMPETITION_CATEGORIES,
        classify_competition_category,
    )

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    entries = manifest["skills"]
    top_names = {entry["runtime_name"] for entry in entries}
    structural_failures: list[str] = []
    max_skill_lines = 0
    reference_files = 0
    hygiene_failures: list[str] = []
    forbidden = re.compile(r"[A-Za-z]:[\\/]|Users[\\/]zyy20|\.pdf\b", re.I)

    for entry in entries:
        root = CARD_ROOT / entry["folder"]
        skill_path = root / "SKILL.md"
        card_path = root / "skill.json"
        if not skill_path.is_file() or not card_path.is_file():
            structural_failures.append(f"{entry['category']}: missing SKILL.md or skill.json")
            continue
        skill_text = skill_path.read_text(encoding="utf-8")
        max_skill_lines = max(max_skill_lines, len(skill_text.splitlines()))
        if not skill_text.startswith("---\nname:") or "\ndescription:" not in skill_text[:1200]:
            structural_failures.append(f"{entry['category']}: invalid frontmatter")
        if len(skill_text.splitlines()) > 500:
            structural_failures.append(f"{entry['category']}: SKILL.md exceeds 500 lines")
        card = json.loads(card_path.read_text(encoding="utf-8"))
        if card.get("competition_categories") != [entry["category"]]:
            structural_failures.append(f"{entry['category']}: category mismatch")
        for key, minimum in (
            ("decision_protocol", 6),
            ("topic_router", 7),
            ("core_invariants", 6),
            ("forbidden_steps", 5),
            ("answer_contract", 5),
        ):
            if len(card.get(key, []) or []) < minimum:
                structural_failures.append(f"{entry['category']}: insufficient {key}")
        references = list((root / "references").glob("*.md"))
        reference_files += len(references)
        if not references:
            structural_failures.append(f"{entry['category']}: no references")
        for path in [skill_path, card_path, *references]:
            if forbidden.search(path.read_text(encoding="utf-8")):
                hygiene_failures.append(str(path.relative_to(REPO_ROOT)))

    category_card_counts: dict[str, int] = {}
    all_cards = [
        DEFAULT_SKILL_REGISTRY.get(name)
        for name in DEFAULT_SKILL_REGISTRY.list_skills()
    ]
    for category in COMPETITION_CATEGORIES:
        category_card_counts[category] = sum(
            1
            for card in all_cards
            if card and category in (card.get("competition_categories") or [])
        )

    gold = _load_jsonl(ROUTER_GOLD_PATH)
    correct = 0
    per_category: dict[str, dict[str, int]] = defaultdict(lambda: {"correct": 0, "total": 0})
    route_errors: list[dict[str, str]] = []
    for row in gold:
        prediction = classify_competition_category(row["problem"])
        bucket = per_category[row["category"]]
        bucket["total"] += 1
        if prediction == row["category"]:
            correct += 1
            bucket["correct"] += 1
        else:
            route_errors.append(
                {"id": row["id"], "gold": row["category"], "predicted": prediction}
            )

    unique_loading: dict[str, list[str]] = {}
    for entry in entries:
        card = DEFAULT_SKILL_REGISTRY.get(entry["runtime_name"]) or {}
        subfield = (card.get("subfields") or [""])[0]
        resolved = resolve_skill_cards(
            subject=entry["subject"],
            subfield=subfield,
            competition_category=entry["category"],
        )
        unique_loading[entry["category"]] = [
            item["name"] for item in resolved if item.get("name") in top_names
        ]

    tests: dict[str, Any] = {"status": "NOT_RUN", "returncode": None, "summary": ""}
    if run_tests:
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", "-q"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        combined = (completed.stdout + "\n" + completed.stderr).strip()
        summary_lines = [line for line in combined.splitlines() if "passed" in line or "failed" in line]
        tests = {
            "status": "PASS" if completed.returncode == 0 else "FAIL",
            "returncode": completed.returncode,
            "summary": summary_lines[-1] if summary_lines else combined[-500:],
        }

    exact_categories = tuple(entry["category"] for entry in entries) == tuple(COMPETITION_CATEGORIES)
    one_card_each = all(value == 1 for value in category_card_counts.values())
    unique_load_ok = all(values == [next(e["runtime_name"] for e in entries if e["category"] == category)] for category, values in unique_loading.items())
    report = {
        "status": "PASS"
        if (
            exact_categories
            and not structural_failures
            and not hygiene_failures
            and one_card_each
            and unique_load_ok
            and correct == len(gold)
            and tests["status"] in {"PASS", "NOT_RUN"}
        )
        else "FAIL",
        "scope": {
            "official_categories": len(COMPETITION_CATEGORIES),
            "manifest_categories": len(entries),
            "exact_category_order": exact_categories,
            "reference_files": reference_files,
            "max_skill_lines": max_skill_lines,
        },
        "structure": {
            "failures": structural_failures,
            "category_card_counts": category_card_counts,
            "one_card_per_category": one_card_each,
        },
        "routing": {
            "gold_examples": len(gold),
            "correct": correct,
            "accuracy": correct / len(gold) if gold else 0.0,
            "per_category": dict(per_category),
            "errors": route_errors,
            "unique_loading": unique_loading,
            "unique_loading_ok": unique_load_ok,
        },
        "hygiene": {"failures": hygiene_failures},
        "tests": tests,
        "model_answer_ab": {
            "status": "NOT_MEASURED",
            "note": "Requires a fixed live Intern-S1 baseline/Skill A-B run; static checks do not claim answer accuracy.",
        },
    }
    return report


def render_markdown(report: dict[str, Any]) -> str:
    scope = report["scope"]
    routing = report["routing"]
    tests = report["tests"]
    rows = []
    for category, values in routing["per_category"].items():
        rows.append(
            f"| {category} | {values['correct']}/{values['total']} | "
            f"{routing['unique_loading'][category][0] if routing['unique_loading'][category] else 'NONE'} |"
        )
    return f"""# 18板块 Skill 量化验收报告

结论：**{report['status']}**

## 确定性验收

- 官方类别 / manifest：{scope['official_categories']} / {scope['manifest_categories']}
- 类别顺序完全一致：{scope['exact_category_order']}
- 每类唯一总卡：{report['structure']['one_card_per_category']}
- 每题唯一加载：{routing['unique_loading_ok']}
- 路由金标准：{routing['correct']}/{routing['gold_examples']} = {routing['accuracy']:.2%}
- references 文件数：{scope['reference_files']}
- 最长 SKILL.md：{scope['max_skill_lines']} 行（门槛 ≤500）
- 路径/PDF卫生问题：{len(report['hygiene']['failures'])}
- 全项目测试：{tests['status']}，{tests['summary']}

| 比赛类别 | 路由正确 | 唯一加载总卡 |
|---|---:|---|
{chr(10).join(rows)}

## 边界说明

本报告证明文件完整性、18类覆盖、双语确定性降级路由、唯一Skill注入和项目回归状态；不把这些静态指标冒充模型答案正确率。Intern-S1无Skill/有Skill正式A/B尚未运行，状态为 `{report['model_answer_ab']['status']}`，需要固定模型、温度、题集和Judger后单独报告。
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-tests", action="store_true")
    args = parser.parse_args()
    report = evaluate(run_tests=args.run_tests)
    JSON_REPORT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    MD_REPORT.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
