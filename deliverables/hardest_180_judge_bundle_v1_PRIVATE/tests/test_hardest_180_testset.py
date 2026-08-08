from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from math_agent.knowledge.taxonomy.competition_categories import COMPETITION_CATEGORIES


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "eval_datasets"


def _load(name: str) -> list[dict[str, object]]:
    return [
        json.loads(line)
        for line in (DATA / name).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_hardest_180_exact_module_coverage() -> None:
    labeled = _load("hardest_180_questions_labeled.jsonl")
    counts = Counter(str(row["module"]) for row in labeled)
    assert len(labeled) == 180
    assert set(counts) == set(COMPETITION_CATEGORIES)
    assert all(counts[module] == 10 for module in COMPETITION_CATEGORIES)
    assert all(row["difficulty"] == "hell" for row in labeled)


def test_blind_file_contains_no_labels_sources_or_gold() -> None:
    blind = _load("hardest_180_questions_blind.jsonl")
    assert len(blind) == 180
    assert all(set(row) == {"id", "language", "problem", "answer_type"} for row in blind)
    forbidden = {"module", "module_slug", "topic_tags", "source_basis", "final_answer", "solution_outline"}
    assert all(not (set(row) & forbidden) for row in blind)


def test_gold_is_complete_and_id_aligned() -> None:
    blind = _load("hardest_180_questions_blind.jsonl")
    gold = _load("hardest_180_gold.jsonl")
    assert len(gold) == 180
    assert {row["id"] for row in blind} == {row["id"] for row in gold}
    for row in gold:
        assert str(row["final_answer"]).strip()
        assert isinstance(row["solution_outline"], list) and len(row["solution_outline"]) >= 3
        assert isinstance(row["grading_criteria"], list) and len(row["grading_criteria"]) >= 3
        assert str(row["verification_method"]).strip()


def test_manifest_has_original_sources_and_language_coverage() -> None:
    manifest = _load("hardest_180_manifest.jsonl")
    english = Counter(str(row["module"]) for row in manifest if row["language"] == "en")
    assert len(manifest) == 180
    assert all(row["adaptation"] == "original_synthesis" for row in manifest)
    assert all(english[module] >= 3 for module in COMPETITION_CATEGORIES)
    for row in manifest:
        sources = row["source_basis"]
        assert isinstance(sources, list) and sources
        assert all(str(source["url"]).startswith("https://") for source in sources)


def test_audit_passes_without_duplicate_or_leakage_flags() -> None:
    audit = json.loads((ROOT / "reports" / "hardest_180_testset_audit.json").read_text(encoding="utf-8"))
    assert audit["status"] == "PASS"
    assert audit["integrity"]["failures"] == []
    assert audit["integrity"]["exact_duplicate_pairs"] == []
    assert audit["integrity"]["near_duplicate_pairs"] == []
    assert audit["integrity"]["answer_leakage_ids"] == []
