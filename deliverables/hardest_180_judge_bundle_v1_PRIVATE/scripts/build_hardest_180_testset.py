"""Build and audit the isolated 18-module, 180-problem hard test set."""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from math_agent.knowledge.taxonomy.competition_categories import (
    COMPETITION_CATEGORIES,
    classify_competition_category,
)
from math_agent.knowledge.taxonomy.router_taxonomy import classify_subject


PARTS = ROOT / "data" / "eval_datasets" / "hardest_180_parts"
OUT = ROOT / "data" / "eval_datasets"
REPORTS = ROOT / "reports"
LABELED_PATH = OUT / "hardest_180_questions_labeled.jsonl"
BLIND_PATH = OUT / "hardest_180_questions_blind.jsonl"
MANIFEST_PATH = OUT / "hardest_180_manifest.jsonl"
GOLD_PATH = OUT / "hardest_180_gold.jsonl"
AUDIT_JSON = REPORTS / "hardest_180_testset_audit.json"
AUDIT_MD = REPORTS / "hardest_180_testset_audit.md"


QUESTION_FIELDS = {
    "id",
    "module",
    "module_slug",
    "difficulty",
    "language",
    "problem",
    "answer_type",
    "topic_tags",
    "source_basis",
    "adaptation",
}
GOLD_FIELDS = {
    "id",
    "final_answer",
    "solution_outline",
    "grading_criteria",
    "verification_method",
    "common_failure_modes",
}


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_number}: {exc}") from exc
        if not isinstance(value, dict):
            raise ValueError(f"{path}:{line_number}: row must be an object")
        rows.append(value)
    return rows


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows),
        encoding="utf-8",
    )


def _normalise(text: str) -> str:
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", text.lower())


def _as_steps(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        pieces = re.split(r"(?<=[。！？.!?；;])\s*", value.strip())
        return [piece.strip() for piece in pieces if piece.strip()]
    return []


def _as_sources(value: Any) -> list[dict[str, str]]:
    if isinstance(value, list):
        sources: list[dict[str, str]] = []
        for item in value:
            sources.extend(_as_sources(item))
        return sources
    if isinstance(value, dict):
        return [
            {
                "title": str(value.get("title") or "authoritative course source").strip(),
                "url": str(value.get("url") or "").strip(),
                "use": str(value.get("use") or "method calibration for original synthesis").strip(),
            }
        ]
    if isinstance(value, str):
        urls = re.findall(r"https://[^\s;；，。]+", value)
        if not urls:
            return []
        title = re.split(r"https://", value, maxsplit=1)[0].strip(" ,，;；")
        return [
            {
                "title": title or "authoritative course source",
                "url": url.rstrip(")]}>,."),
                "use": "method and theorem calibration; problem is original synthesis",
            }
            for url in urls
        ]
    return []


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def build() -> dict[str, Any]:
    question_files = sorted(PARTS.glob("*_questions.jsonl"))
    gold_files = sorted(PARTS.glob("*_gold.jsonl"))
    questions = [row for path in question_files for row in _load_jsonl(path)]
    gold = [row for path in gold_files for row in _load_jsonl(path)]
    failures: list[str] = []

    if not question_files or not gold_files:
        failures.append("no part files found")
    if len(questions) != 180:
        failures.append(f"expected 180 questions, found {len(questions)}")
    if len(gold) != 180:
        failures.append(f"expected 180 gold rows, found {len(gold)}")

    question_ids = [str(row.get("id") or "") for row in questions]
    gold_ids = [str(row.get("id") or "") for row in gold]
    if len(set(question_ids)) != len(question_ids):
        failures.append("duplicate question ids")
    if len(set(gold_ids)) != len(gold_ids):
        failures.append("duplicate gold ids")
    if set(question_ids) != set(gold_ids):
        failures.append("question/gold id sets do not match")

    modules = Counter(str(row.get("module") or "") for row in questions)
    english = Counter(str(row.get("module") or "") for row in questions if row.get("language") == "en")
    for module in COMPETITION_CATEGORIES:
        if modules[module] != 10:
            failures.append(f"{module}: expected 10 questions, found {modules[module]}")
        if english[module] < 3:
            failures.append(f"{module}: expected at least 3 English questions, found {english[module]}")
    unknown_modules = sorted(set(modules) - set(COMPETITION_CATEGORIES))
    if unknown_modules:
        failures.append(f"unknown modules: {unknown_modules}")

    q_by_id: dict[str, dict[str, Any]] = {}
    for row in questions:
        row_id = str(row.get("id") or "")
        row["source_basis"] = _as_sources(row.get("source_basis"))
        q_by_id[row_id] = row
        missing = QUESTION_FIELDS - set(row)
        extra = set(row) - QUESTION_FIELDS
        if missing or extra:
            failures.append(f"{row_id}: question schema missing={sorted(missing)} extra={sorted(extra)}")
        if row.get("difficulty") != "hell":
            failures.append(f"{row_id}: difficulty must be hell")
        if row.get("language") not in {"zh", "en"}:
            failures.append(f"{row_id}: unsupported language")
        if row.get("adaptation") != "original_synthesis":
            failures.append(f"{row_id}: adaptation must be original_synthesis")
        if len(str(row.get("problem") or "").strip()) < 35:
            failures.append(f"{row_id}: problem is too short for a self-contained hell item")
        sources = row.get("source_basis")
        if not isinstance(sources, list) or not sources:
            failures.append(f"{row_id}: source_basis is empty")
        else:
            for source in sources:
                if not isinstance(source, dict) or not str(source.get("url") or "").startswith("https://"):
                    failures.append(f"{row_id}: invalid source entry")

    g_by_id: dict[str, dict[str, Any]] = {}
    for row in gold:
        row_id = str(row.get("id") or "")
        g_by_id[row_id] = row
        missing = GOLD_FIELDS - set(row)
        extra = set(row) - GOLD_FIELDS
        if missing or extra:
            failures.append(f"{row_id}: gold schema missing={sorted(missing)} extra={sorted(extra)}")
        if not str(row.get("final_answer") or "").strip():
            failures.append(f"{row_id}: empty final_answer")
        if len(_as_steps(row.get("solution_outline"))) < 3:
            failures.append(f"{row_id}: solution_outline needs at least 3 steps")
        if len(_as_steps(row.get("grading_criteria"))) < 3:
            failures.append(f"{row_id}: grading_criteria needs at least 3 checks")

    exact_duplicates: list[list[str]] = []
    near_duplicates: list[dict[str, Any]] = []
    normalised: dict[str, str] = {}
    seen_text: dict[str, str] = {}
    for row in questions:
        row_id = str(row["id"])
        value = _normalise(str(row["problem"]))
        normalised[row_id] = value
        if value in seen_text:
            exact_duplicates.append([seen_text[value], row_id])
        else:
            seen_text[value] = row_id
    ids = sorted(normalised)
    for index, left in enumerate(ids):
        for right in ids[index + 1 :]:
            a, b = normalised[left], normalised[right]
            if min(len(a), len(b)) < 60:
                continue
            ratio = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
            if ratio >= 0.92:
                near_duplicates.append({"left": left, "right": right, "ratio": round(ratio, 4)})
    if exact_duplicates:
        failures.append(f"exact duplicate problems: {exact_duplicates}")
    if near_duplicates:
        failures.append(f"near duplicate problems: {near_duplicates[:10]}")

    leakage: list[str] = []
    for row_id in sorted(set(q_by_id) & set(g_by_id)):
        answer = _normalise(str(g_by_id[row_id].get("final_answer") or ""))
        problem = _normalise(str(q_by_id[row_id].get("problem") or ""))
        if len(answer) >= 40 and answer in problem:
            leakage.append(row_id)
    if leakage:
        failures.append(f"answer text leaked into problem: {leakage}")

    module_order = {module: index for index, module in enumerate(COMPETITION_CATEGORIES)}
    questions.sort(key=lambda row: (module_order[str(row["module"])], str(row["id"])))
    gold.sort(key=lambda row: (module_order[str(q_by_id[str(row["id"])]["module"])], str(row["id"])))
    blind = [
        {
            "id": row["id"],
            "language": row["language"],
            "problem": row["problem"],
            "answer_type": row["answer_type"],
        }
        for row in questions
    ]
    manifest = [
        {key: value for key, value in row.items() if key != "problem"}
        for row in questions
    ]
    enriched_gold = [
        {
            "id": row["id"],
            "module": q_by_id[str(row["id"])]["module"],
            "module_slug": q_by_id[str(row["id"])]["module_slug"],
            "final_answer": row["final_answer"],
            "solution_outline": _as_steps(row["solution_outline"]),
            "grading_criteria": _as_steps(row["grading_criteria"]),
            "verification_method": row["verification_method"],
            "common_failure_modes": _as_steps(row["common_failure_modes"]),
        }
        for row in gold
    ]

    _write_jsonl(LABELED_PATH, questions)
    _write_jsonl(BLIND_PATH, blind)
    _write_jsonl(MANIFEST_PATH, manifest)
    _write_jsonl(GOLD_PATH, enriched_gold)

    route_errors: list[dict[str, str]] = []
    for row in questions:
        subject = classify_subject(str(row["problem"]))
        actual = classify_competition_category(str(row["problem"]), subject)
        expected = str(row["module"])
        if actual != expected:
            route_errors.append(
                {"id": str(row["id"]), "expected": expected, "actual": actual, "subject": subject}
            )

    report = {
        "status": "PASS" if not failures else "FAIL",
        "scope": {
            "questions": len(questions),
            "gold_rows": len(gold),
            "modules": len(modules),
            "difficulty": "hell",
            "part_question_files": [path.name for path in question_files],
            "part_gold_files": [path.name for path in gold_files],
        },
        "coverage": {
            "per_module": {module: modules[module] for module in COMPETITION_CATEGORIES},
            "english_per_module": {module: english[module] for module in COMPETITION_CATEGORIES},
        },
        "integrity": {
            "question_ids_unique": len(set(question_ids)) == len(question_ids),
            "gold_ids_unique": len(set(gold_ids)) == len(gold_ids),
            "id_sets_match": set(question_ids) == set(gold_ids),
            "exact_duplicate_pairs": exact_duplicates,
            "near_duplicate_pairs": near_duplicates,
            "answer_leakage_ids": leakage,
            "failures": failures,
        },
        "baseline_router": {
            "correct": len(questions) - len(route_errors),
            "total": len(questions),
            "accuracy": round((len(questions) - len(route_errors)) / len(questions), 6) if questions else 0.0,
            "errors": route_errors,
            "gate": "diagnostic_only",
        },
        "outputs": {
            "blind_questions": str(BLIND_PATH),
            "labeled_questions": str(LABELED_PATH),
            "manifest": str(MANIFEST_PATH),
            "judge_gold": str(GOLD_PATH),
            "sha256": {
                BLIND_PATH.name: _sha256(BLIND_PATH),
                LABELED_PATH.name: _sha256(LABELED_PATH),
                MANIFEST_PATH.name: _sha256(MANIFEST_PATH),
                GOLD_PATH.name: _sha256(GOLD_PATH),
            },
        },
        "model_answer_accuracy": {
            "status": "NOT_MEASURED",
            "note": "Run the blind file only; keep manifest and judge gold outside the model context.",
        },
    }
    REPORTS.mkdir(parents=True, exist_ok=True)
    AUDIT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# 18模块极难180题测试集审计",
        "",
        f"结论：**{report['status']}**",
        "",
        f"- 题目：{len(questions)}",
        f"- 模块：{len(modules)}",
        f"- 金答案：{len(gold)}",
        f"- 精确重复：{len(exact_duplicates)}",
        f"- 近重复：{len(near_duplicates)}",
        f"- 答案泄漏：{len(leakage)}",
        f"- 当前确定性路由基线：{report['baseline_router']['correct']}/{report['baseline_router']['total']}（仅诊断，不作为题集结构门槛）",
        "",
        "| 模块 | 题数 | 英文题 |",
        "|---|---:|---:|",
    ]
    lines.extend(f"| {module} | {modules[module]} | {english[module]} |" for module in COMPETITION_CATEGORIES)
    lines.extend(
        [
            "",
            "## 隔离规则",
            "",
            "模型只能读取 `hardest_180_questions_blind.jsonl`。`manifest`、带标签题面和 `gold` 均属于评测端；把它们放入模型上下文会使成绩失效。",
        ]
    )
    AUDIT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    result = build()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["status"] == "PASS" else 1)
