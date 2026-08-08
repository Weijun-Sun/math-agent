"""Evaluate the local discrete-mathematics skill without calling a paid model.

The script always evaluates deterministic assets: data quotas, route
recall/precision, subfield routing, language parity, answer extraction, card
loading, and the discrete test suite.  Model-answer and A/B thresholds are
evaluated only when a prediction JSONL is supplied; otherwise they are reported
as NOT_MEASURED instead of being guessed.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Iterable


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from math_agent.knowledge.skills import DEFAULT_SKILL_REGISTRY, resolve_skill_cards
from math_agent.knowledge.taxonomy import router_taxonomy
from math_agent.verification.answer_check import answers_match, extract_answer


COURSE_DATA = REPO_ROOT / "data" / "eval_datasets" / "discrete_mathematics_course_coverage.jsonl"
NEGATIVE_DATA = REPO_ROOT / "data" / "eval_datasets" / "discrete_mathematics_adjacent_negatives.jsonl"
CORE_DATA = REPO_ROOT / "data" / "problem_test" / "intern_s1_eval_verified_core.jsonl"
OLYMPIAD_DATA = REPO_ROOT / "data" / "eval_datasets" / "Discrete_Math_Olympiad_Set.jsonl"
BIG_DATA = REPO_ROOT / "data" / "eval_datasets" / "Discrete_Math_BigProblems_Set.jsonl"
HELL_DATA = REPO_ROOT / "data" / "eval_datasets" / "Discrete_Math_Hell_Set.jsonl"
AB_MANIFEST_DATA = REPO_ROOT / "data" / "eval_datasets" / "discrete_mathematics_ab_manifest.jsonl"
DEFAULT_JSON_REPORT = REPO_ROOT / "reports" / "discrete_mathematics_skill_evaluation.json"
DEFAULT_MD_REPORT = REPO_ROOT / "reports" / "discrete_mathematics_skill_evaluation.md"

SUBFIELDS = (
    "discrete_logic_proof",
    "discrete_sets_relations_functions",
    "discrete_combinatorial_counting",
    "discrete_recurrence_generating_asymptotics",
    "discrete_graphs_networks",
    "discrete_trees_spanning_structures",
    "discrete_number_theory_crypto",
    "discrete_boolean_lattices",
    "discrete_algebraic_structures",
    "discrete_automata_computation",
    "discrete_probability",
)
ACCEPTED_DISCRETE_SUBJECTS = {"discrete_math", "combinatorics", "number_theory"}

# These immutable-core rows conflict with the routing boundary stated in the
# skill plan.  They remain in the raw metric, and are excluded only from the
# separately named boundary-adjudicated diagnostic.
CORE_BOUNDARY_CONFLICTS = {
    793: "probability_statistics",   # distribution represented by a directed tree
    1868: "probability_statistics",  # Chebyshev inequality
    1878: "abstract_algebra",        # ideals in a ring
    1890: "abstract_algebra",        # zero divisors in rings
    1891: "abstract_algebra",        # classification of abelian groups
    1902: "abstract_algebra",        # group classification up to isomorphism
    1916: "abstract_algebra",        # abelian groups up to isomorphism
    1919: "abstract_algebra",        # group homomorphism
}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def percent(value: float | None) -> str:
    return "NOT_MEASURED" if value is None else f"{100 * value:.2f}%"


def gate(value: float | None, threshold: float, *, direction: str = "min") -> str:
    if value is None:
        return "NOT_MEASURED"
    passed = value >= threshold if direction == "min" else value <= threshold
    return "PASS" if passed else "FAIL"


def route_metrics(course_rows: list[dict[str, Any]], negative_rows: list[dict[str, Any]]) -> dict[str, Any]:
    positives = []
    subfield_hits: dict[str, list[bool]] = defaultdict(list)
    language_hits: dict[str, list[bool]] = defaultdict(list)
    for row in course_rows:
        subject = router_taxonomy.classify_subject(row["problem"])
        subject_hit = subject in ACCEPTED_DISCRETE_SUBJECTS
        positives.append(subject_hit)
        predicted_subfield = router_taxonomy.classify_subfield(row["problem"], "discrete_math")
        subfield_hit = predicted_subfield == row["subfield"]
        subfield_hits[row["subfield"]].append(subfield_hit)
        language_hits[row["language"]].append(subject_hit and subfield_hit)

    false_positives = [
        row["idx"]
        for row in negative_rows
        if router_taxonomy.classify_subject(row["problem"]) in ACCEPTED_DISCRETE_SUBJECTS
    ]
    tp = sum(positives)
    fp = len(false_positives)
    per_subfield = {
        subfield: ratio(sum(hits), len(hits))
        for subfield, hits in sorted(subfield_hits.items())
    }
    language_accuracy = {
        language: ratio(sum(hits), len(hits))
        for language, hits in sorted(language_hits.items())
    }
    return {
        "positive_count": len(course_rows),
        "negative_count": len(negative_rows),
        "subject_recall": ratio(tp, len(course_rows)),
        "subject_precision": ratio(tp, tp + fp),
        "false_positive_count": fp,
        "false_positive_ids": false_positives,
        "subfield_accuracy": ratio(
            sum(sum(hits) for hits in subfield_hits.values()),
            sum(len(hits) for hits in subfield_hits.values()),
        ),
        "subfield_macro_accuracy": (
            sum(per_subfield.values()) / len(per_subfield)
            if per_subfield
            else 0.0
        ),
        "per_subfield": per_subfield,
        "language_accuracy": language_accuracy,
        "language_gap": (
            abs(language_accuracy.get("zh", 0.0) - language_accuracy.get("en", 0.0))
        ),
    }


def dataset_metrics(course_rows: list[dict[str, Any]], negative_rows: list[dict[str, Any]]) -> dict[str, Any]:
    per_subfield: dict[str, dict[str, Any]] = {}
    for subfield in SUBFIELDS:
        rows = [row for row in course_rows if row["subfield"] == subfield]
        per_subfield[subfield] = {
            "count": len(rows),
            "split": dict(Counter(row["split"] for row in rows)),
            "difficulty": dict(Counter(row["difficulty"] for row in rows)),
            "language": dict(Counter(row["language"] for row in rows)),
            "implicit_route": sum("implicit_route" in row["tags"] for row in rows),
            "adversarial": sum("adversarial" in row["tags"] for row in rows),
        }
    required = {
        "idx",
        "problem",
        "answer",
        "solution",
        "subject",
        "subfield",
        "source",
        "language",
        "problem_type",
        "difficulty",
        "split",
        "tags",
    }
    schema_failures = [
        row.get("idx", "<missing>")
        for row in course_rows
        if not required <= set(row)
        or not str(row.get("problem", "")).strip()
        or not str(row.get("answer", "")).strip()
        or not str(row.get("solution", "")).strip()
    ]
    ids = [row["idx"] for row in course_rows]
    negative_ids = [row["idx"] for row in negative_rows]
    return {
        "course_count": len(course_rows),
        "negative_count": len(negative_rows),
        "unique_course_ids": len(ids) == len(set(ids)),
        "unique_negative_ids": len(negative_ids) == len(set(negative_ids)),
        "schema_failures": schema_failures,
        "per_subfield": per_subfield,
    }


def extraction_metrics(course_rows: list[dict[str, Any]]) -> dict[str, Any]:
    wrappers = (
        lambda answer: f"FINAL_ANSWER: {answer}",
        lambda answer: f"最终答案：{answer}",
        lambda answer: f"[[ANSWER_BEGIN]]{answer}[[ANSWER_END]]",
        lambda answer: f"#### {answer}",
        lambda answer: f"Answer: {answer}",
    )
    failures: list[str] = []
    unknowns: list[str] = []
    for index, row in enumerate(course_rows):
        output = wrappers[index % len(wrappers)](str(row["answer"]))
        extracted = extract_answer(output).strip()
        if not extracted:
            failures.append(row["idx"])
        if extracted.upper() == "UNKNOWN":
            unknowns.append(row["idx"])
    return {
        "count": len(course_rows),
        "success_rate": ratio(len(course_rows) - len(failures), len(course_rows)),
        "unknown_rate": ratio(len(unknowns), len(course_rows)),
        "failure_ids": failures,
        "unknown_ids": unknowns,
        "formats": 5,
    }


def core_regression_metrics(core_rows: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [row for row in core_rows if row.get("subject") == "离散数学"]
    misses = {
        int(row["idx"]): router_taxonomy.classify_subject(row["problem"])
        for row in rows
        if router_taxonomy.classify_subject(row["problem"]) not in ACCEPTED_DISCRETE_SUBJECTS
    }
    conflict_matches = {
        idx: predicted
        for idx, predicted in misses.items()
        if CORE_BOUNDARY_CONFLICTS.get(idx) == predicted
    }
    adjudicated_rows = [
        row for row in rows if int(row["idx"]) not in CORE_BOUNDARY_CONFLICTS
    ]
    adjudicated_hits = sum(
        router_taxonomy.classify_subject(row["problem"]) in ACCEPTED_DISCRETE_SUBJECTS
        for row in adjudicated_rows
    )
    return {
        "count": len(rows),
        "raw_source_label_recall": ratio(len(rows) - len(misses), len(rows)),
        "raw_misses": misses,
        "declared_boundary_conflicts": CORE_BOUNDARY_CONFLICTS,
        "conflicts_routed_to_declared_neighbor": len(conflict_matches),
        "boundary_adjudicated_count": len(adjudicated_rows),
        "boundary_adjudicated_recall": ratio(adjudicated_hits, len(adjudicated_rows)),
        "blind_holdout": False,
        "note": "The immutable file was route-audited during this build, so this is a regression set, not a blind estimate.",
    }


def card_metrics() -> dict[str, Any]:
    names = set(DEFAULT_SKILL_REGISTRY.list_skills())
    specialist_present = [name for name in SUBFIELDS if name in names]
    exact_loads = {}
    for subfield in SUBFIELDS:
        exact_loads[subfield] = [
            card["name"]
            for card in resolve_skill_cards(subject="discrete_math", subfield=subfield)
        ]
    umbrella = DEFAULT_SKILL_REGISTRY.get("discrete_mathematics") or {}
    return {
        "umbrella_present": "discrete_mathematics" in names,
        "specialist_count": len(specialist_present),
        "exact_loads": exact_loads,
        "runtime_pdf_dependency": bool(
            (umbrella.get("upstream_provenance") or {}).get("runtime_dependency", True)
        ),
    }


def run_discrete_tests() -> dict[str, Any]:
    command = [
        sys.executable,
        "-m",
        "pytest",
        "tests/test_discrete_mathematics_skill.py",
        "-q",
    ]
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    combined = f"{completed.stdout}\n{completed.stderr}"
    passed_match = re.search(r"(\d+) passed", combined)
    failed_match = re.search(r"(\d+) failed", combined)
    return {
        "command": " ".join(command),
        "returncode": completed.returncode,
        "passed": int(passed_match.group(1)) if passed_match else 0,
        "failed": int(failed_match.group(1)) if failed_match else 0,
        "status": "PASS" if completed.returncode == 0 else "FAIL",
        "summary": next(
            (line.strip() for line in reversed(combined.splitlines()) if "passed" in line),
            combined[-1000:],
        ),
    }


def evaluate_ab_predictions(
    path: Path | None,
    course_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    if path is None:
        return {
            "status": "NOT_MEASURED",
            "reason": "No paired Intern-S1 baseline/skill prediction JSONL was supplied.",
            "required_fields": ["idx", "baseline_output", "skill_output"],
        }
    predictions = read_jsonl(path)
    by_id = {row["idx"]: row for row in course_rows}
    usable = [
        row
        for row in predictions
        if row.get("idx") in by_id
        and "baseline_output" in row
        and "skill_output" in row
    ]
    if len(usable) < 220:
        return {
            "status": "INVALID",
            "reason": f"Need at least 220 paired rows; found {len(usable)}.",
            "prediction_count": len(predictions),
            "usable_count": len(usable),
        }

    scored: list[dict[str, Any]] = []
    for prediction in usable:
        gold_row = by_id[prediction["idx"]]
        baseline = answers_match(
            prediction["baseline_output"],
            gold_row["answer"],
            strict=False,
        ).gold_match
        skill = answers_match(
            prediction["skill_output"],
            gold_row["answer"],
            strict=False,
        ).gold_match
        scored.append({**gold_row, "baseline_correct": baseline, "skill_correct": skill})

    def accuracy(rows: Iterable[dict[str, Any]], key: str) -> float:
        values = list(rows)
        return ratio(sum(bool(row[key]) for row in values), len(values))

    per_subfield = {}
    for subfield in SUBFIELDS:
        rows = [row for row in scored if row["subfield"] == subfield]
        if not rows:
            continue
        baseline_accuracy = accuracy(rows, "baseline_correct")
        skill_accuracy = accuracy(rows, "skill_correct")
        per_subfield[subfield] = {
            "count": len(rows),
            "baseline_accuracy": baseline_accuracy,
            "skill_accuracy": skill_accuracy,
            "delta": skill_accuracy - baseline_accuracy,
        }

    baseline_accuracy = accuracy(scored, "baseline_correct")
    skill_accuracy = accuracy(scored, "skill_correct")
    hard_rows = [row for row in scored if row["difficulty"] == "hard"]
    standard_rows = [row for row in scored if row["difficulty"] in {"easy", "medium"}]
    holdout_rows = [row for row in scored if row["split"] == "holdout"]
    language_skill = {
        language: accuracy(
            [row for row in scored if row["language"] == language],
            "skill_correct",
        )
        for language in ("zh", "en")
    }
    return {
        "status": "MEASURED",
        "prediction_count": len(predictions),
        "usable_count": len(scored),
        "baseline_accuracy": baseline_accuracy,
        "skill_accuracy": skill_accuracy,
        "delta": skill_accuracy - baseline_accuracy,
        "standard_accuracy": accuracy(standard_rows, "skill_correct"),
        "hard_accuracy": accuracy(hard_rows, "skill_correct"),
        "holdout_accuracy": accuracy(holdout_rows, "skill_correct"),
        "language_accuracy": language_skill,
        "language_gap": abs(language_skill["zh"] - language_skill["en"]),
        "per_subfield": per_subfield,
        "worst_subfield_accuracy": min(
            (row["skill_accuracy"] for row in per_subfield.values()),
            default=0.0,
        ),
        "worst_subfield_delta": min(
            (row["delta"] for row in per_subfield.values()),
            default=0.0,
        ),
    }


def acceptance(report: dict[str, Any]) -> dict[str, str]:
    route = report["routing"]
    extraction = report["answer_extraction"]
    hell_extraction = report["hell_format_regression"]
    tests = report["tests"]
    ab = report["model_ab"]
    gates = {
        "route_recall_ge_97": gate(route["subject_recall"], 0.97),
        "route_precision_ge_95": gate(route["subject_precision"], 0.95),
        "subfield_macro_ge_90": gate(route["subfield_macro_accuracy"], 0.90),
        "route_language_gap_le_5": gate(route["language_gap"], 0.05, direction="max"),
        "answer_extraction_ge_99": gate(extraction["success_rate"], 0.99),
        "unknown_lt_1": (
            "PASS"
            if hell_extraction["unknown_rate"] < 0.01
            else "FAIL"
        ),
        "deterministic_tests_all_pass": "PASS" if tests["status"] == "PASS" else "FAIL",
        "standard_accuracy_ge_95": gate(ab.get("standard_accuracy"), 0.95),
        "hard_accuracy_ge_85": gate(ab.get("hard_accuracy"), 0.85),
        "holdout_accuracy_ge_92": gate(ab.get("holdout_accuracy"), 0.92),
        "worst_subfield_ge_88": gate(ab.get("worst_subfield_accuracy"), 0.88),
        "ab_delta_ge_10pp": gate(ab.get("delta"), 0.10),
        "worst_subfield_drop_le_3pp": gate(ab.get("worst_subfield_delta"), -0.03),
        "answer_language_gap_le_5": gate(ab.get("language_gap"), 0.05, direction="max"),
        "proof_manual_audit": "NOT_MEASURED",
    }
    measured = [value for value in gates.values() if value != "NOT_MEASURED"]
    if any(value == "FAIL" for value in measured):
        overall = "FAIL"
    elif any(value == "NOT_MEASURED" for value in gates.values()):
        overall = "PARTIAL_NOT_MEASURED"
    else:
        overall = "PASS"
    return {"overall": overall, **gates}


def markdown(report: dict[str, Any]) -> str:
    route = report["routing"]
    data = report["datasets"]
    extract = report["answer_extraction"]
    hell_extract = report["hell_format_regression"]
    core = report["historical_core_regression"]
    tests = report["tests"]
    ab = report["model_ab"]
    acceptance_rows = "\n".join(
        f"| `{name}` | {status} |"
        for name, status in report["acceptance"].items()
        if name != "overall"
    )
    topic_rows = "\n".join(
        "| `{}` | {} | {} | {} | {} |".format(
            subfield,
            values["count"],
            values["language"].get("zh", 0),
            values["language"].get("en", 0),
            percent(route["per_subfield"].get(subfield)),
        )
        for subfield, values in data["per_subfield"].items()
    )
    conflicts = "\n".join(
        f"- `{idx}` → `{predicted}`"
        for idx, predicted in core["raw_misses"].items()
    ) or "- 无"
    if ab["status"] == "MEASURED":
        ab_text = (
            f"已评测 {ab['usable_count']} 对输出：baseline {percent(ab['baseline_accuracy'])}，"
            f"Skill {percent(ab['skill_accuracy'])}，提升 {100 * ab['delta']:.2f} 个百分点。"
        )
    else:
        ab_text = (
            "`NOT_MEASURED`。当前没有提供同一批题的 Intern-S1 无 Skill/有 Skill "
            "成对输出；评测器不会用金答案、规则自测或合成文本冒充模型 A/B 成绩。"
        )
    return f"""# 离散数学 Skill 量化评测报告

生成时间：{report['generated_at']}  
总体验收状态：`{report['acceptance']['overall']}`

## 已完成的本地量化

| 指标 | 实测值 | 门槛 |
|---|---:|---:|
| 正样本路由召回 | {percent(route['subject_recall'])} | ≥97% |
| 路由精确率（440正样本 + 220相邻负样本） | {percent(route['subject_precision'])} | ≥95% |
| 专题宏平均准确率 | {percent(route['subfield_macro_accuracy'])} | ≥90% |
| 中英文专题路由差 | {percent(route['language_gap'])} | ≤5个百分点 |
| 答案提取成功率 | {percent(extract['success_rate'])} | ≥99% |
| Hell 格式切片 `UNKNOWN` 比例 | {percent(hell_extract['unknown_rate'])} | <1% |
| 离散专项测试 | {tests['passed']} passed / {tests['failed']} failed | 100%通过 |

## 数据与专题覆盖

- 原创/重述课程题：{data['course_count']} 道；相邻学科负样本：{data['negative_count']} 道。
- 固定 Intern-S1 A/B 清单：{data['ab_manifest_count']} 道，每专题20题，不含答案与解法。
- 现有回归切片：Olympiad {data['existing_slices']['olympiad']} 道、Big {data['existing_slices']['big']} 道、Hell {data['existing_slices']['hell']} 道；仅作开发/格式回归，不并入440道原创题计数。
- 每专题 40 道，30 dev + 10 holdout，10 easy + 18 medium + 12 hard。
- 每专题 12 道英文、至少 5 道隐式路由、至少 5 道对抗/易错题。
- 课程题 ID 唯一：`{data['unique_course_ids']}`；负样本 ID 唯一：`{data['unique_negative_ids']}`；schema 失败：{len(data['schema_failures'])}。

| 专题 | 题数 | 中文 | 英文 | 专题路由准确率 |
|---|---:|---:|---:|---:|
{topic_rows}

## 历史 178 题核心回归

原文件保持不变。按原始“离散数学”标签计算的语义路由召回为
{percent(core['raw_source_label_recall'])}；按本 Skill 明确的学科边界复核后为
{percent(core['boundary_adjudicated_recall'])}。

以下 {len(core['raw_misses'])} 题与原子标签冲突，仍保留在原标签指标中：

{conflicts}

这些题包括 Chebyshev 不等式以及理想、零因子、群同构分类等；强制把它们路由到
组合/集合/图论会破坏“概率统计、高阶群环域交回相邻学科”的边界。另需明确：
本轮已经查看该核心集以诊断路由，因此它现在是不可变回归集，不再宣称为盲测集。

## Intern-S1 A/B

{ab_text}

运行真实 A/B 时，准备至少 220 行 JSONL，每行字段为
`idx`、`baseline_output`、`skill_output`，然后执行：

```powershell
python scripts/evaluate_discrete_skill.py --predictions <paired_predictions.jsonl> --run-tests
```

## 验收门

| 验收项 | 状态 |
|---|---|
{acceptance_rows}

`PARTIAL_NOT_MEASURED` 表示工程、路由、格式、工具和数据门已实测，但模型正确率、
A/B 提升与证明人工抽检尚无真实观测；这不是失败成绩，也不是通过成绩。

## 复现

```powershell
python scripts/build_discrete_skill_datasets.py
python scripts/evaluate_discrete_skill.py --run-tests
python -m pytest -q
```

原始教材 PDF 未进入仓库，运行时不依赖 PDF；本次未执行 commit、push 或远程写入。
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--predictions", type=Path)
    parser.add_argument("--run-tests", action="store_true")
    parser.add_argument("--json-out", type=Path, default=DEFAULT_JSON_REPORT)
    parser.add_argument("--md-out", type=Path, default=DEFAULT_MD_REPORT)
    args = parser.parse_args()

    course_rows = read_jsonl(COURSE_DATA)
    negative_rows = read_jsonl(NEGATIVE_DATA)
    core_rows = read_jsonl(CORE_DATA)
    olympiad_rows = read_jsonl(OLYMPIAD_DATA)
    big_rows = read_jsonl(BIG_DATA)
    hell_rows = read_jsonl(HELL_DATA)
    ab_manifest_rows = read_jsonl(AB_MANIFEST_DATA)
    test_result = (
        run_discrete_tests()
        if args.run_tests
        else {
            "status": "NOT_MEASURED",
            "passed": 0,
            "failed": 0,
            "summary": "Use --run-tests to execute the deterministic suite.",
        }
    )
    datasets = dataset_metrics(course_rows, negative_rows)
    datasets["existing_slices"] = {
        "olympiad": len(olympiad_rows),
        "big": len(big_rows),
        "hell": len(hell_rows),
    }
    datasets["ab_manifest_count"] = len(ab_manifest_rows)
    report: dict[str, Any] = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "datasets": datasets,
        "cards": card_metrics(),
        "routing": route_metrics(course_rows, negative_rows),
        "answer_extraction": extraction_metrics(course_rows),
        "hell_format_regression": extraction_metrics(hell_rows),
        "historical_core_regression": core_regression_metrics(core_rows),
        "tests": test_result,
        "model_ab": evaluate_ab_predictions(args.predictions, course_rows),
    }
    report["acceptance"] = acceptance(report)
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.md_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.md_out.write_text(markdown(report), encoding="utf-8")
    print(json.dumps(
        {
            "json_report": str(args.json_out),
            "markdown_report": str(args.md_out),
            "acceptance": report["acceptance"]["overall"],
            "routing": report["routing"],
            "tests": report["tests"],
            "model_ab_status": report["model_ab"]["status"],
        },
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
