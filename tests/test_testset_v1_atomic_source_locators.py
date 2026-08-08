from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.testset_v1 import audit_atomic_source_locators as audit


def test_locator_hash_reproduces_all_suffix_contracts() -> None:
    b_record = {"sha256": "a" * 64}
    assert audit.expected_locator_suffix("advanced_a", "source", "numerical_analysis", {}) == ""
    assert audit.expected_locator_suffix("advanced_b", "source", "complex_analysis", b_record) == "a" * 64
    assert audit.expected_locator_suffix(
        "advanced_c",
        "wisconsin_algebra_quals_1991_2012_partial",
        "abstract_algebra",
        {},
    ) == "abstract_slice"
    assert audit.expected_locator_suffix(
        "advanced_c",
        "harvard_quals_2019_2026",
        "advanced_mathematics_topics",
        {},
    ) == "AT_AG_slice"
    assert audit.expected_locator_suffix(
        "advanced_c",
        "harvard_quals_2019_2026",
        "differential_geometry",
        {},
    ) == "DG_slice"
    expected = audit.sha256_text(f"advanced_b|source|{'a' * 64}|7")
    assert audit.expected_locator_hash("advanced_b", "source", "complex_analysis", 7, b_record) == expected


def test_umd_atomic_position_requires_complete_six_problem_bookmark_partition() -> None:
    ranges = [
        {"label": "August 2010", "start": 1, "end": 2},
        {"label": "January 2010", "start": 3, "end": 5},
    ]
    assert audit.umd_atomic_position(8, 12, ranges) == {
        "source_document_index": 2,
        "source_document_label": "January 2010",
        "document_problem_ordinal": 2,
        "pdf_page_range_start": 3,
        "pdf_page_range_end": 5,
    }
    assert audit.umd_atomic_position(8, 18, ranges) is None
    assert audit.umd_atomic_position(13, 12, ranges) is None


def test_manifest_ordered_file_position_requires_exact_cumulative_partition() -> None:
    files = [
        {"workspace_relative_path": "first.pdf", "question_count_in_document": 3},
        {"workspace_relative_path": "second.pdf", "question_count_in_document": 5},
    ]
    selected = audit.manifest_ordered_file_position(6, 8, files)
    assert selected is not None
    source_file, local_ordinal, document_index = selected
    assert source_file["workspace_relative_path"] == "second.pdf"
    assert local_ordinal == 3
    assert document_index == 2
    assert audit.manifest_ordered_file_position(6, 9, files) is None
    assert audit.manifest_ordered_file_position(
        2,
        8,
        [files[0], {"workspace_relative_path": "second.pdf", "question_count_in_document": None}],
    ) is None


def test_file_identity_bundle_is_order_independent() -> None:
    first = {
        "workspace_relative_path": "tmp/a.pdf",
        "expected_sha256": "a" * 64,
        "role": "question",
    }
    second = {
        "workspace_relative_path": "tmp/b.pdf",
        "expected_sha256": "b" * 64,
        "role": "solution",
    }
    assert audit.file_identity_bundle([first, second]) == audit.file_identity_bundle([second, first])


def test_reviewed_mit_zip_partitions_match_manifest_and_archive_members() -> None:
    if not audit.DEFAULT_B_MANIFEST.exists():
        pytest.skip("local Advanced-B sources are optional integration artifacts")
    manifest = audit.load_json(audit.DEFAULT_B_MANIFEST)
    records = {row["source_id"]: row for row in manifest["records"]}
    expected = {
        "mit18_100c_f2012": 36,
        "mit18_102_s2009": 44,
        "mit18_950_f2008": 32,
    }
    for source_id, expected_count in expected.items():
        rows = audit._b_files(records[source_id])
        archive_rows = [row for row in rows if row["artifact_kind"] == "zip_archive"]
        question_rows = [row for row in rows if row["role"] == "question"]
        assert len(archive_rows) == 1
        assert len(question_rows) == records[source_id]["seed_document_count"] == 10
        assert [row["natural_document_number"] for row in question_rows] == list(range(1, 11))
        assert sum(row["question_count_in_document"] for row in question_rows) == expected_count
        assert expected_count == records[source_id]["question_count_lower_bound"]
        assert len({row["archive_member_path"] for row in question_rows}) == 10
        assert all(len(row["expected_sha256"]) == 64 for row in question_rows)


def test_metadata_only_guard_rejects_problem_statement_fields() -> None:
    with pytest.raises(ValueError, match="text-bearing key"):
        audit.metadata_only_guard([{"slot_id": "AQ-0001", "problem": "do not copy"}])
    audit.metadata_only_guard([{"slot_id": "AQ-0001", "contains_problem_text": False}])


def test_current_atomic_audit_covers_all_advanced_slots_when_local_outputs_exist() -> None:
    output = audit.DEFAULT_OUTPUT
    summary_path = output / "summary.json"
    locator_path = output / "atomic_locator_audit.jsonl"
    file_path = output / "source_file_audit.jsonl"
    if not summary_path.exists():
        pytest.skip("local atomic audit output is an optional integration artifact")

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    locators = audit.load_jsonl(locator_path)
    files = audit.load_jsonl(file_path)
    assert summary["status"] == "PASS_WITH_DECLARED_GAPS"
    assert summary["advanced_slot_count"] == audit.EXPECTED_ADVANCED_SLOTS == 1178
    assert len(locators) == 1178
    assert summary["group_slot_counts"] == {
        "advanced_a": 327,
        "advanced_b": 498,
        "advanced_c": 353,
    }
    assert summary["locator_hash_failure_count"] == 0
    assert summary["manifest_hash_failure_count"] == 0
    assert summary["file_integrity_failure_count"] == 0
    assert summary["exact_pdf_count"] + summary["unresolved_or_synthetic_count"] == 1178
    assert summary["archive_bound_slot_count"] == 69
    assert summary["archive_atomic_resolved_slot_count"] == 69
    assert summary["archive_sources_missing_inner_pdf_hash_table_count"] == 0
    assert summary["exact_pdf_count"] == 903
    assert summary["unresolved_or_synthetic_count"] == 275
    assert all(row["locator_hash_valid"] and row["manifest_hash_valid"] for row in locators)
    assert all(row["contains_problem_text"] is False for row in locators)
    assert all(row["integrity_status"] == "PASS" for row in files)
    by_source = {}
    for row in locators:
        by_source.setdefault(row["source_id"], []).append(row)
    for source_id in {
        "mit_ocw_18_330_s2012",
        "mit_ocw_18_335_s2019",
        "mit_6_7220_s25",
        "wisconsin_algebra_quals_1991_2012_partial",
        "mit18_100c_f2012",
        "mit18_102_s2009",
        "mit18_950_f2008",
    }:
        assert all(row["resolution_level"] == "atomic_without_exact_page" for row in by_source[source_id])
    assert {source_id: len(by_source[source_id]) for source_id in {
        "mit18_100c_f2012",
        "mit18_102_s2009",
        "mit18_950_f2008",
    }} == {
        "mit18_100c_f2012": 8,
        "mit18_102_s2009": 39,
        "mit18_950_f2008": 22,
    }
    for source_id in {"mit18_100c_f2012", "mit18_102_s2009", "mit18_950_f2008"}:
        assert all(
            row["resolution_status"] == "exact_archive_member_pdf_and_document_problem_ordinal"
            and row["source_file_integrity_status"] == "PASS"
            and row["source_archive_integrity_status"] == "PASS"
            and row["document_problem_ordinal"] is not None
            and row["archive_member_path"]
            for row in by_source[source_id]
        )
    for source_id in {"mit_6_262_s11", "mit_18_445_s15", "mit_6_436j_f18", "mit_18_700_f13"}:
        assert all(row["resolution_level"] == "source_bundle_only" for row in by_source[source_id])
    rendered = locator_path.read_text(encoding="utf-8")
    assert '"problem":' not in rendered
    assert '"solution":' not in rendered
    assert '"answer":' not in rendered
