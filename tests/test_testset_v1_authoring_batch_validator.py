from __future__ import annotations

import json

import pytest

from scripts.testset_v1 import validate_authoring_batch as validator


def test_recursive_manifest_guard_rejects_nested_text_fields() -> None:
    with pytest.raises(ValueError, match="text-bearing key"):
        validator.recursive_metadata_guard({"files": [{"safe": {"answer": "leak"}}]})
    validator.recursive_metadata_guard({"files": [{"relative_path": "proof.json"}]})


def test_safe_batch_file_rejects_escape(tmp_path) -> None:
    with pytest.raises(ValueError, match="escapes"):
        validator.safe_batch_file(tmp_path, "../escape.json")
    assert validator.safe_batch_file(tmp_path, "evidence/check.json") == (
        tmp_path / "evidence" / "check.json"
    ).resolve()


def test_manifest_file_hash_and_byte_validation(tmp_path) -> None:
    artifact = tmp_path / "proof.json"
    artifact.write_text("{}\n", encoding="utf-8")
    entry = {
        "relative_path": "proof.json",
        "bytes": artifact.stat().st_size,
        "sha256": validator.sha256_file(artifact),
        "role": "verification",
        "candidate_id": "C-ABCDEFGHIJ",
    }
    assert validator.validate_manifest_files(tmp_path, {"files": [entry]}) == {
        entry["sha256"]: entry
    }
    with pytest.raises(ValueError, match="byte count mismatch"):
        validator.validate_manifest_files(tmp_path, {"files": [{**entry, "bytes": 999}]})


def test_canonical_queue_hash_is_key_order_independent() -> None:
    left = {"slot_id": "AQ-0001", "module": "离散数学", "nested": {"b": 2, "a": 1}}
    right = {"nested": {"a": 1, "b": 2}, "module": "离散数学", "slot_id": "AQ-0001"}
    assert validator.canonical_sha256(left) == validator.canonical_sha256(right)


def test_schema_errors_reports_missing_fields() -> None:
    schema = json.loads(validator.DEFAULT_SCHEMA.read_text(encoding="utf-8"))
    failures = validator.schema_errors(schema, {"candidate_id": "C-ABCDEFGHIJ"})
    assert failures
    assert any("required property" in failure for failure in failures)
