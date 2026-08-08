from __future__ import annotations

from scripts.testset_v1 import prepare_blind_review_batch as review


def test_review_ids_are_stable_random_looking_and_keyed() -> None:
    first = review.review_id(b"a" * 32, "batch-1", "C-ABCDEFGHIJ")
    assert first == review.review_id(b"a" * 32, "batch-1", "C-ABCDEFGHIJ")
    assert first != review.review_id(b"b" * 32, "batch-1", "C-ABCDEFGHIJ")
    assert first.startswith("R-")
    assert len(first) == 26
    assert "C-ABCDEFGHIJ" not in first


def test_blind_row_contains_only_problem_and_opaque_id() -> None:
    candidate = {
        "candidate_id": "C-ABCDEFGHIJ",
        "module_slug": "discrete_mathematics",
        "problem": "A self-contained problem statement long enough for review.",
        "answer": "42",
        "solution": "private",
    }
    row = review.blind_row("R-1234567890ABCDEF12345678", candidate)
    assert row == {
        "id": "R-1234567890ABCDEF12345678",
        "problem": candidate["problem"],
    }


def test_private_row_binds_gold_without_copying_module_label() -> None:
    candidate = {
        "candidate_id": "C-ABCDEFGHIJ",
        "authoring_slot": {"slot_id": "AQ-0001"},
        "module_slug": "discrete_mathematics",
        "problem": "A self-contained problem statement.",
        "answer": "42",
        "solution": "derivation",
        "rubric": [{"criterion": "result", "points": 1, "required": True}],
        "answer_equivalence": {"kind": "integer"},
    }
    row = review.private_row("R-1234567890ABCDEF12345678", candidate)
    assert row["candidate_id"] == candidate["candidate_id"]
    assert row["slot_id"] == "AQ-0001"
    assert row["answer"] == "42"
    assert "module_slug" not in row
