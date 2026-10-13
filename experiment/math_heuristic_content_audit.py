"""Check method provenance offline; source IDs never enter the production index."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiment.build_math_heuristic_corpus_report import read_jsonl
from math_agent.agent_ability.math_heuristics.router import LIBRARY


def audit(corpus: Path) -> dict:
    rows = read_jsonl(corpus)
    annotations = json.loads((ROOT / "experiment/math_heuristic_annotations.json").read_text(encoding="utf-8"))
    by_id = {str(row["idx"]): row for row in annotations["problems"]}
    cards = json.loads(LIBRARY.read_text(encoding="utf-8"))
    names = {card["name"] for card in cards}
    if len(by_id) != len(rows) or set(by_id) != {str(row["idx"]) for row in rows}:
        raise ValueError("Annotations must cover exactly the unchanged corpus.")
    if any(set(row["methods"]) - names for row in by_id.values()):
        raise ValueError("An annotation refers to an unknown method.")
    records = []
    for card in cards:
        body = "\n".join([card["idea"], *card["questions"], card["caution"]])
        sources = [row["idx"] for row in by_id.values() if card["name"] in row["methods"]]
        problems = []
        if not sources:
            problems.append("no_source_annotation")
        if set(card) & {"idx", "ground_truth", "answer", "problem", "solution", "steps"}:
            problems.append("answer_or_problem_field")
        if re.search(r"\b\d{2,}\b|\\boxed|最终答案(?:为|是)|答案为", body):
            problems.append("specific_answer_or_numeric_payload")
        if len(body) > 750:
            problems.append("hint_body_too_long")
        if not card["questions"] or not card["caution"]:
            problems.append("missing_applicability_boundary")
        records.append({"name": card["name"], "source_ids": sources,
                        "body_chars": len(body), "issues": problems})
    return {"corpus_sha256": hashlib.sha256(corpus.read_bytes()).hexdigest(),
            "library_sha256": hashlib.sha256(LIBRARY.read_bytes()).hexdigest(),
            "problem_count": len(rows), "card_count": len(cards),
            "source_coverage": sum(bool(row["methods"]) for row in by_id.values()),
            "cards_with_issues": sum(bool(row["issues"]) for row in records),
            "scope": "Content and provenance checks, not proof of transfer or answer correctness. All IDs are offline only.",
            "records": records}


if __name__ == "__main__":
    report = audit(Path("E:/挑战杯实验/problems_new.jsonl"))
    (ROOT / "output/math_heuristic_content_audit.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "records"}, indent=2))
