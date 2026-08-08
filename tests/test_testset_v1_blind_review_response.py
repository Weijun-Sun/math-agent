from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.testset_v1 import validate_blind_review_response as validator


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def complete_response(identifier: str) -> dict:
    return {
        "opaque_id": identifier,
        "final_answer": "42",
        "full_derivation": "A complete independent derivation.",
        "key_checks": ["boundary checked"],
        "confidence": 0.8,
        "verdict": "complete",
    }


def test_validate_accepts_exact_coverage_and_matching_manifest(tmp_path: Path) -> None:
    blind = tmp_path / "blind.jsonl"
    responses = tmp_path / "responses.jsonl"
    manifest = tmp_path / "review_manifest.json"
    write_jsonl(blind, [{"id": "R-A", "problem": "Problem A"}, {"id": "R-B", "problem": "Problem B"}])
    write_jsonl(responses, [complete_response("R-B"), complete_response("R-A")])
    manifest.write_text(
        json.dumps(
            {
                "output_count": 2,
                "input_sha256": sha256(blind),
                "output_sha256": sha256(responses),
            }
        ),
        encoding="utf-8",
    )

    summary = validator.validate(blind, responses, manifest)

    assert summary["status"] == "PASS_BLIND_RESPONSE_ONLY_NOT_GOLD_ASSESSED"
    assert summary["id_coverage_complete"] is True
    assert summary["verdict_counts"]["complete"] == 2
    assert summary["gold_accessed"] is False


def test_validate_rejects_duplicate_or_missing_ids(tmp_path: Path) -> None:
    blind = tmp_path / "blind.jsonl"
    responses = tmp_path / "responses.jsonl"
    write_jsonl(blind, [{"id": "R-A", "problem": "Problem A"}, {"id": "R-B", "problem": "Problem B"}])
    write_jsonl(responses, [complete_response("R-A"), complete_response("R-A")])

    with pytest.raises(ValueError, match="duplicate opaque_id"):
        validator.validate(blind, responses)


def test_validate_rejects_complete_response_without_derivation(tmp_path: Path) -> None:
    blind = tmp_path / "blind.jsonl"
    responses = tmp_path / "responses.jsonl"
    row = complete_response("R-A")
    row["full_derivation"] = ""
    write_jsonl(blind, [{"id": "R-A", "problem": "Problem A"}])
    write_jsonl(responses, [row])

    with pytest.raises(ValueError, match="lacks answer, derivation, or checks"):
        validator.validate(blind, responses)


def test_validate_rejects_gold_or_problem_leak_fields(tmp_path: Path) -> None:
    blind = tmp_path / "blind.jsonl"
    responses = tmp_path / "responses.jsonl"
    row = complete_response("R-A")
    row["slot_id"] = "AQ-0001"
    write_jsonl(blind, [{"id": "R-A", "problem": "Problem A"}])
    write_jsonl(responses, [row])

    with pytest.raises(ValueError, match="prohibited fields"):
        validator.validate(blind, responses)


def test_validate_rejects_manifest_hash_mismatch(tmp_path: Path) -> None:
    blind = tmp_path / "blind.jsonl"
    responses = tmp_path / "responses.jsonl"
    manifest = tmp_path / "review_manifest.json"
    write_jsonl(blind, [{"id": "R-A", "problem": "Problem A"}])
    write_jsonl(responses, [complete_response("R-A")])
    manifest.write_text(
        json.dumps({"output_count": 1, "input_sha256": "0" * 64, "output_sha256": sha256(responses)}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="input_sha256 mismatch"):
        validator.validate(blind, responses, manifest)
