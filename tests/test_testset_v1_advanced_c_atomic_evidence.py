from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "testset_v1" / "build_advanced_c_atomic_evidence.py"
QUEUE = ROOT / "tmp" / "testset_v1_authoring_queue" / "authoring_queue.jsonl"
EXPECTED_QUEUE_SHA256 = "e0aa875ea089fd947478af3122108ca5b13b5b864bbb7ffce385ac602ffe4bee"
OUTPUT_FILENAMES = (
    "slot_evidence.jsonl",
    "document_evidence.jsonl",
    "summary.json",
    "run_manifest.json",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


@pytest.fixture(scope="module")
def generated_outputs():
    # The Windows account used by this workspace can have an inaccessible
    # system pytest temp root.  Stable workspace-local ignored directories also
    # make byte-for-byte reproducibility inspection straightforward.
    first = ROOT / "tmp" / "testset_v1_advanced_c_atomic_evidence_pytest_first"
    second = ROOT / "tmp" / "testset_v1_advanced_c_atomic_evidence_pytest_second"
    for output in (first, second):
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "--output", str(output)],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert completed.returncode == 0, completed.stderr
        assert json.loads(completed.stdout)["status"] == "PASS"
    return first, second


def test_advanced_c_atomic_evidence_is_deterministic_and_bound(generated_outputs):
    first, second = generated_outputs
    assert sha256_file(QUEUE) == EXPECTED_QUEUE_SHA256
    for filename in OUTPUT_FILENAMES:
        assert (first / filename).read_bytes() == (second / filename).read_bytes()

    summary = load_json(first / "summary.json")
    run_manifest = load_json(first / "run_manifest.json")
    assert summary["status"] == "PASS"
    assert summary["input_sha256"]["authoring_queue"] == EXPECTED_QUEUE_SHA256
    assert run_manifest["input_sha256"] == summary["input_sha256"]
    assert run_manifest["output_sha256"] == {
        "slot_evidence": sha256_file(first / "slot_evidence.jsonl"),
        "document_evidence": sha256_file(first / "document_evidence.jsonl"),
        "summary": sha256_file(first / "summary.json"),
    }


def test_all_214_selected_slots_resolve_to_integrity_checked_pdfs(generated_outputs):
    first, _second = generated_outputs
    rows = load_jsonl(first / "slot_evidence.jsonl")
    summary = load_json(first / "summary.json")

    assert len(rows) == 214
    assert len({row["slot_id"] for row in rows}) == 214
    assert Counter(row["source_id"] for row in rows) == {
        "mit_6_262_s11": 83,
        "mit_18_445_s15": 32,
        "mit_6_436j_f18": 99,
    }
    assert summary["selected_slot_count"] == 214
    assert summary["resolved_slot_count"] == 214
    assert summary["unresolved_slot_count"] == 0
    assert summary["selected_document_count"] == 36

    ordinals = defaultdict(list)
    contracts = defaultdict(set)
    unique_files = {}
    for row in rows:
        ordinals[row["source_id"]].append(row["source_unit_ordinal"])
        contracts[row["source_id"]].add(row["ordering_contract_sha256"])
        assert row["resolution_status"] == "exact_pdf_and_document_problem_ordinal"
        assert row["resolution_level"] == "atomic_with_page_hint"
        assert row["source_file_integrity_status"] == "PASS"
        assert row["heading_evidence_status"] == "PASS"
        assert row["contains_problem_text"] is False
        assert isinstance(row["document_problem_ordinal"], int)
        assert row["document_problem_ordinal"] >= 1
        assert isinstance(row["pdf_page_hint"], int)
        assert row["pdf_page_hint"] >= 1
        assert len(row["ordering_contract_sha256"]) == 64
        unique_files[row["source_file_path"]] = row["source_file_sha256"]

    assert ordinals["mit_6_262_s11"] == list(range(1, 84))
    assert ordinals["mit_18_445_s15"] == list(range(1, 33))
    assert ordinals["mit_6_436j_f18"] == list(range(1, 100))
    assert all(len(values) == 1 for values in contracts.values())

    for relative_path, expected_sha256 in unique_files.items():
        path = ROOT / relative_path
        assert path.is_file()
        assert sha256_file(path) == expected_sha256


def test_non_contiguous_6436_labels_and_review_flags_are_preserved(generated_outputs):
    first, _second = generated_outputs
    rows = load_jsonl(first / "slot_evidence.jsonl")
    rows = [row for row in rows if row["source_id"] == "mit_6_436j_f18"]

    homework_5 = [row for row in rows if row["source_document_label"] == "homework_5"]
    homework_8 = [row for row in rows if row["source_document_label"] == "homework_8"]
    assert [row["printed_problem_label"] for row in homework_5] == ["1", "2", "3", "4", "5", "7"]
    assert [row["document_problem_ordinal"] for row in homework_5] == [1, 2, 3, 4, 5, 7]
    assert [row["printed_problem_label"] for row in homework_8] == [
        "1",
        "2",
        "3",
        "4",
        "5",
        "6",
        "8",
        "9",
    ]
    assert [row["document_problem_ordinal"] for row in homework_8] == [1, 2, 3, 4, 5, 6, 8, 9]

    flagged = [row for row in rows if row["downstream_optional_practice_review_required"]]
    assert len(flagged) == 17
    assert Counter(row["downstream_optional_practice_review_reason"] for row in flagged) == {
        "source_document_marked_optional": 9,
        "optional_not_graded": 5,
        "optional_not_for_grade": 2,
        "practice_problem_not_for_grade": 1,
    }
    assert all(row["downstream_optional_practice_review_reason"] for row in flagged)


def test_manifest_111_defect_is_explicit_and_problem_text_is_absent(generated_outputs):
    first, _second = generated_outputs
    summary = load_json(first / "summary.json")
    defect = summary["manifest_defects"]
    assert defect == [
        {
            "source_id": "mit_6_436j_f18",
            "status": "CONFIRMED_SOURCE_METADATA_DEFECT",
            "manifest_declared_problem_count": 111,
            "manifest_basis_claimed_homework_count": 87,
            "manifest_basis_claimed_exam_count": 24,
            "auditable_homework_count": 87,
            "auditable_exam_top_level_count": 12,
            "auditable_problem_count": 99,
            "manifest_overstatement": 12,
            "evidence_basis": (
                "files.csv-recognized homework heading partition plus numbered PDF headings "
                "Exercise 1-5 in the midterm and Exercise 1-7 in the final"
            ),
            "contains_problem_text": False,
        }
    ]

    forbidden_keys = {
        "problem_text",
        "problem_statement",
        "source_text",
        "answer",
        "gold_answer",
        "solution",
        "solution_text",
    }
    for filename in OUTPUT_FILENAMES:
        path = first / filename
        if path.suffix == ".jsonl":
            values = load_jsonl(path)
        else:
            values = [load_json(path)]
        stack = list(values)
        while stack:
            value = stack.pop()
            if isinstance(value, dict):
                assert forbidden_keys.isdisjoint(value)
                stack.extend(value.values())
            elif isinstance(value, list):
                stack.extend(value)
