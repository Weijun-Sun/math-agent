from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from scripts.testset_v1 import build_authoring_queue as queue


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "eval_datasets" / "testset_v1"


def _fingerprint(
    source_id: str,
    ordinal: int,
    structural: str,
    *,
    verified_core: bool,
) -> dict[str, object]:
    return {
        "source_id": source_id,
        "module_slug": "discrete_mathematics",
        "mapping_status": "exact",
        "has_answer": True,
        "has_solution": True,
        "source_quality": {
            "verification_tier": "VERIFIED_CORE" if verified_core else "PUBLIC_BENCHMARK",
            "evaluation_eligible": verified_core,
            "is_independent": verified_core,
            "problem_type": "PROOF",
        },
        "difficulty_bucket": "source_9",
        "character_count": 500 - ordinal,
        "opaque_record_id": f"record-{source_id}-{ordinal}",
        "family_id": f"family-{source_id}-{ordinal}",
        "canonical_sha256": f"{ordinal + (0 if source_id == 'internal' else 100):064x}",
        "structural_sha256": structural,
        "record_ordinal": ordinal,
        "record_locator_hash": f"{ordinal + 200:064x}",
        "asset_file_sha256": "f" * 64,
    }


def test_priority_fallback_preserves_quota_after_structural_deduplication() -> None:
    rows = [
        _fingerprint("internal", 1, "a" * 64, verified_core=True),
        _fingerprint("internal", 2, "a" * 64, verified_core=True),
        _fingerprint("internal", 3, "b" * 64, verified_core=True),
        _fingerprint("fallback", 1, "c" * 64, verified_core=False),
        _fingerprint("fallback", 2, "d" * 64, verified_core=False),
    ]
    canonical: set[str] = set()
    structural: set[str] = set()
    selected = queue.select_structured_by_priority(
        rows,
        "discrete_mathematics",
        3,
        [("internal", 3, True), ("fallback", None, False)],
        canonical,
        structural,
    )
    assert len(selected) == 3
    assert Counter(row["source_id"] for row in selected) == {"internal": 2, "fallback": 1}
    assert len(structural) == 3


def test_strict_structured_selection_still_reports_underflow() -> None:
    rows = [
        _fingerprint("internal", 1, "a" * 64, verified_core=True),
        _fingerprint("internal", 2, "a" * 64, verified_core=True),
    ]
    with pytest.raises(ValueError, match="need 2, found 1"):
        queue.select_structured(
            rows,
            "discrete_mathematics",
            "internal",
            2,
            set(),
            set(),
            verified_core=True,
        )


def test_advanced_a_verified_mit_cc_license_is_preserved() -> None:
    assert queue.license_status_from_a(
        {"license": {"status": "verified", "name": "CC BY-NC-SA 4.0"}}
    ) == "declared_cc"
    assert queue.license_status_from_a(
        {"license": {"status": "no_explicit_redistribution_license_found", "name": None}}
    ) == "rights_unstated_internal_only"


def test_incumbent_180_is_id_aligned_and_exactly_ten_per_module() -> None:
    allocation = json.loads((DATA / "allocation.json").read_text(encoding="utf-8"))
    modules = {row["module_slug"] for row in allocation["allocations"]}
    pools = queue.load_incumbent_pools(modules)
    assert set(pools) == modules
    assert all(len(pools[module]) == 10 for module in modules)
    mothers = [mother for module in modules for mother in pools[module]]
    assert len(mothers) == 180
    assert len({mother["source_record_id"] for mother in mothers}) == 180
    assert all(mother["queue_status"] == "awaiting_model_screen" for mother in mothers)
    assert all(mother["incumbent_review_status"] == "double_checked_and_closed" for mother in mothers)
    rendered = json.dumps(mothers, ensure_ascii=False)
    assert '"problem"' not in rendered
    assert '"final_answer"' not in rendered


def test_queue_metadata_allowlist_rejects_text_aliases() -> None:
    row = {
        "slot_id": "AQ-0001",
        "module": "离散数学",
        "module_slug": "discrete_mathematics",
        "module_slot": 1,
        "status": "awaiting_substantive_authoring",
        "mother_source": {"source_id": "x", "prompt_text": "hidden statement"},
        "required_transformation_mechanisms": [],
        "minimum_independent_gold_derivations": 2,
        "requires_blind_reviewers": 2,
        "requires_model_screening": True,
        "final_candidate_id": None,
    }
    with pytest.raises(ValueError, match="non-metadata mother keys"):
        queue.validate_no_text([row])


def test_current_authoring_queue_preserves_all_frozen_quotas_when_sources_exist() -> None:
    if not queue.DEFAULT_FINGERPRINTS.exists():
        pytest.skip("local source fingerprint inventory is an optional integration artifact")
    allocation = queue.load_json(queue.DEFAULT_ALLOCATION)
    rows = queue.build_queue(
        allocation,
        queue.load_json(queue.DEFAULT_ADVANCED_SUMMARY),
        queue.load_jsonl(queue.DEFAULT_FINGERPRINTS),
    )
    queue.validate_no_text(rows)
    expected = {row["module_slug"]: row["target_count"] for row in allocation["allocations"]}
    assert len(rows) == 2000
    assert Counter(row["module_slug"] for row in rows) == expected
    assert len({row["mother_source"]["source_locator_hash"] for row in rows}) == 2000

    incumbent = [row for row in rows if row["mother_source"]["mother_group"] == "hardest_180_incumbent"]
    assert Counter(row["module_slug"] for row in incumbent) == {module: 10 for module in expected}
    assert all(row["status"] == "awaiting_model_screen" for row in incumbent)
    assert all(row["existing_independent_gold_derivations"] == 2 for row in incumbent)
    assert all(row["required_transformation_mechanisms"] == [] for row in incumbent)

    discrete_sources = Counter(
        row["mother_source"]["source_id"]
        for row in rows
        if row["module_slug"] == "discrete_mathematics"
    )
    assert discrete_sources == {"hardest_180": 10, "intern_s_qmatrix": 160, "omni_math": 259}
    for module, expected_internal in {
        "statistical_inference": 61,
        "linear_regression": 44,
    }.items():
        sources = Counter(
            row["mother_source"]["source_id"]
            for row in rows
            if row["module_slug"] == module
        )
        assert sources == {"hardest_180": 10, "intern_s_qmatrix": expected_internal}
    probability_sources = Counter(
        row["mother_source"]["source_id"]
        for row in rows
        if row["module_slug"] == "probability_theory"
    )
    assert probability_sources == {
        "hardest_180": 10,
        "mit_6_436j_f18": 99,
        "intern_s_qmatrix": 34,
    }
    non_incumbent = [row for row in rows if row not in incumbent]
    assert all(len(set(row["required_transformation_mechanisms"])) == 2 for row in non_incumbent)
