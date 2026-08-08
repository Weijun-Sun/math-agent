from __future__ import annotations

from scripts.testset_v1 import scan_draft_contamination as scan


def source_row(problem: str, record_id: str = "src-1"):
    fp = scan.fingerprint_problem(problem)
    return {
        **fp,
        "source_id": "source",
        "opaque_record_id": record_id,
        "record_locator_hash": "a" * 64,
        "family_id": "family",
        "module_slug": "discrete_mathematics",
    }


def candidate(problem: str, candidate_id: str = "C-ABCDEFGHIJ"):
    return {
        "candidate_id": candidate_id,
        "problem": problem,
        "authoring_slot": {"slot_id": "AQ-0001"},
    }


def test_exact_canonical_match_is_rejected() -> None:
    problem = "Prove that  1 + 1 = 2."
    rows = scan.scan_candidates([candidate(problem)], [source_row(problem)], near_hamming=3)
    assert rows[0]["status"] == "REJECT_EXACT_MATCH"
    assert len(rows[0]["canonical_exact_matches"]) == 1


def test_number_only_template_change_requires_manual_review() -> None:
    source = source_row("Find x such that x + 17 = 23.")
    rows = scan.scan_candidates(
        [candidate("Find y such that y + 19 = 29.")],
        [source],
        near_hamming=0,
    )
    assert rows[0]["status"] == "MANUAL_REVIEW"
    assert rows[0]["structural_template_matches"]


def test_distinct_problem_passes_local_only() -> None:
    rows = scan.scan_candidates(
        [candidate("Classify finite lattices satisfying a complemented modular identity.")],
        [source_row("Compute the derivative of x squared.")],
        near_hamming=0,
    )
    assert rows[0]["status"] == "PASS_LOCAL_ONLY"
