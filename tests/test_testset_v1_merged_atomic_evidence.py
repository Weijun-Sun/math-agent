from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.testset_v1 import merge_atomic_source_evidence as merge


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _base_row(slot_id: str, unresolved: bool) -> dict:
    return {
        "slot_id": slot_id,
        "module_slug": "probability_theory",
        "mother_group": "advanced_c",
        "source_id": f"source_{slot_id}",
        "source_unit_ordinal": int(slot_id[-1]),
        "source_locator_hash": _digest(f"locator:{slot_id}"),
        "expected_source_locator_hash": _digest(f"locator:{slot_id}"),
        "locator_hash_valid": True,
        "manifest_hash_valid": True,
        "resolution_status": "aggregate_source_unresolved" if unresolved else "exact_pdf",
        "resolution_level": "source_bundle_only" if unresolved else "atomic_without_exact_page",
        "unresolved_reason": "fixture gap" if unresolved else None,
        "source_file_path": None if unresolved else f"source/{slot_id}.pdf",
        "source_file_sha256": None if unresolved else _digest(f"pdf:{slot_id}"),
        "source_file_integrity_status": None if unresolved else "PASS",
        "document_problem_ordinal": None if unresolved else 1,
        "contains_problem_text": False,
    }


def _overlay(base: dict, **changes) -> dict:
    row = {
        "slot_id": base["slot_id"],
        "module_slug": base["module_slug"],
        "mother_group": base["mother_group"],
        "source_id": base["source_id"],
        "source_unit_ordinal": base["source_unit_ordinal"],
        "source_locator_hash": base["source_locator_hash"],
        "resolution_status": "exact_pdf_and_document_problem_ordinal",
        "resolution_level": "atomic_with_page_hint",
        "unresolved_reason": None,
        "source_file_path": f"source/{base['slot_id']}.pdf",
        "source_file_sha256": _digest(f"pdf:{base['slot_id']}"),
        "source_file_integrity_status": "PASS",
        "document_problem_ordinal": 1,
        "contains_problem_text": False,
    }
    row.update(changes)
    return row


def _queue_row(base: dict) -> dict:
    return {
        "slot_id": base["slot_id"],
        "module_slug": base["module_slug"],
        "mother_source": {
            "source_id": base["source_id"],
            "source_unit_ordinal": base["source_unit_ordinal"],
            "source_locator_hash": base["source_locator_hash"],
        },
    }


def test_exact_overlay_produces_only_atomic_hash_bound_rows() -> None:
    base = [_base_row("AQ-1", False), _base_row("AQ-2", True), _base_row("AQ-3", True)]
    result = merge.merge_atomic_rows(
        base,
        (("harvard_mit", [_overlay(base[1])]), ("advanced_c", [_overlay(base[2])])),
        queue_rows=[_queue_row(row) for row in base],
        expected_unresolved=2,
    )
    assert [row["slot_id"] for row in result] == ["AQ-1", "AQ-2", "AQ-3"]
    assert all(row["resolution_level"].startswith("atomic_") for row in result)
    assert all(row["unresolved_reason"] is None for row in result)
    assert [row["atomic_evidence_source"] for row in result] == [
        "base",
        "harvard_mit",
        "advanced_c",
    ]
    assert len({row["complete_record_sha256"] for row in result}) == 3


def test_tampered_identity_is_rejected() -> None:
    base = [_base_row("AQ-1", True)]
    tampered = _overlay(base[0], source_id="substituted_source")
    with pytest.raises(merge.MergeValidationError, match="identity mismatch"):
        merge.merge_atomic_rows(base, (("tampered", [tampered]),), expected_unresolved=1)


def test_duplicate_overlay_slot_across_packages_is_rejected() -> None:
    base = [_base_row("AQ-1", True)]
    evidence = _overlay(base[0])
    with pytest.raises(merge.MergeValidationError, match="duplicate overlay slot_id"):
        merge.merge_atomic_rows(
            base,
            (("first", [evidence]), ("second", [dict(evidence)])),
            expected_unresolved=1,
        )


def test_missing_overlay_slot_is_rejected() -> None:
    base = [_base_row("AQ-1", True), _base_row("AQ-2", True)]
    with pytest.raises(merge.MergeValidationError, match="coverage does not exactly equal"):
        merge.merge_atomic_rows(
            base,
            (("incomplete", [_overlay(base[0])]),),
            expected_unresolved=2,
        )


def test_problem_text_leakage_is_rejected_recursively() -> None:
    base = [_base_row("AQ-1", True)]
    leaked = _overlay(base[0], audit_payload={"problem": "secret statement"})
    with pytest.raises(merge.MergeValidationError, match="text-bearing key"):
        merge.merge_atomic_rows(base, (("leaked", [leaked]),), expected_unresolved=1)
    with pytest.raises(merge.MergeValidationError, match="disclosure flag"):
        merge.assert_metadata_only({"nested": {"contains_problem_text": True}}, "fixture")


def test_hash_and_queue_binding_tampering_are_rejected(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact.jsonl"
    with artifact.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write("{}\n")
    with pytest.raises(merge.MergeValidationError, match="SHA-256 mismatch"):
        merge.require_sha256(artifact, "0" * 64, "fixture")
    with pytest.raises(merge.MergeValidationError, match="authoring-queue SHA mismatch"):
        merge.require_queue_binding(
            {"input_sha256": {"authoring_queue": "1" * 64}}, "2" * 64, "fixture"
        )


def test_authoritative_private_snapshot_merges_when_present(tmp_path: Path) -> None:
    snapshot = Path(r"C:\TestsetV1-private")
    queue = snapshot / "authoring_queue_v2_20260805_0205" / "authoring_queue.jsonl"
    audit = snapshot / "source_audit_v2_20260805_0205"
    paths = {
        "base": audit / "base" / "atomic_locator_audit.jsonl",
        "harvard": audit / "harvard_mit" / "atomic_evidence.jsonl",
        "advanced_c": audit / "advanced_c" / "slot_evidence.jsonl",
    }
    if not queue.is_file() or not all(path.is_file() for path in paths.values()):
        pytest.skip("authoritative private source-audit snapshot is not installed")

    summary = merge.run_merge(
        queue,
        paths["base"],
        paths["harvard"],
        paths["advanced_c"],
        tmp_path / "merged",
    )
    assert summary["output_slot_count"] == summary["atomic_slot_count"] == 1178
    assert summary["unresolved_slot_count"] == 0
    assert summary["overlay_package_counts"] == {"harvard_mit": 61, "advanced_c": 214}

    output = tmp_path / "merged"
    manifest = json.loads((output / "run_manifest.json").read_text(encoding="utf-8"))
    for filename, expected_sha256 in manifest["output_sha256"].items():
        assert merge.sha256_file(output / filename) == expected_sha256
    rendered = (output / "atomic_locator_complete.jsonl").read_text(encoding="utf-8")
    assert '"problem":' not in rendered
    assert '"solution":' not in rendered
    assert '"answer":' not in rendered
