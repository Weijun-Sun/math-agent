from __future__ import annotations

import json

import pytest

from scripts.testset_v1 import build_harvard_mit_atomic_evidence as evidence


@pytest.mark.parametrize(
    ("ordinal", "expected"),
    [
        (1, ("AT", 1)),
        (30, ("AT", 30)),
        (31, ("AG", 1)),
        (60, ("AG", 30)),
        (61, ("DG", 1)),
        (90, ("DG", 30)),
    ],
)
def test_harvard_slice_position_has_three_exact_tag_blocks(ordinal: int, expected: tuple[str, int]) -> None:
    assert evidence.harvard_slice_position(ordinal) == expected


def test_harvard_slice_position_rejects_out_of_range_ordinals() -> None:
    with pytest.raises(ValueError):
        evidence.harvard_slice_position(0)
    with pytest.raises(ValueError):
        evidence.harvard_slice_position(91)


def test_cumulative_position_maps_mit_first_eight_slots_to_ps1_then_ps2() -> None:
    counts = sorted(evidence.EXPECTED_MIT_COUNTS.items())
    assert evidence.cumulative_position(1, counts) == (1, 1)
    assert evidence.cumulative_position(7, counts) == (1, 7)
    assert evidence.cumulative_position(8, counts) == (2, 1)
    assert evidence.cumulative_position(47, counts) == (9, 3)


def test_metadata_only_guard_rejects_text_bearing_fields() -> None:
    with pytest.raises(ValueError, match="text-bearing key"):
        evidence.metadata_only_guard([{"problem": "must not persist"}])
    with pytest.raises(ValueError, match="text-bearing key"):
        evidence.metadata_only_guard([{"nested": {"answer": "must not persist"}}])
    evidence.metadata_only_guard([{"printed_problem_number": 1, "contains_problem_text": False}])


def test_current_harvard_mit_evidence_closes_all_selected_slots_when_present() -> None:
    output = evidence.DEFAULT_OUTPUT
    summary_path = output / "summary.json"
    evidence_path = output / "atomic_evidence.jsonl"
    if not summary_path.exists():
        pytest.skip("local metadata evidence is an optional integration artifact")

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    rows = evidence.load_jsonl(evidence_path)
    assert summary["status"] == "PASS"
    assert summary["selected_queue_count"] == len(rows) == 61
    assert summary["input_sha256"]["authoring_queue"] == evidence.sha256_file(evidence.DEFAULT_QUEUE)
    assert summary["input_sha256"]["advanced_c_files"] == evidence.sha256_file(evidence.DEFAULT_FILES)
    assert summary["source_counts"] == {
        "harvard_quals_2019_2026": 53,
        "mit_18_700_f13": 8,
    }
    assert summary["module_counts"] == {
        "advanced_algebra": 8,
        "advanced_mathematics_topics": 26,
        "differential_geometry": 27,
    }
    assert summary["harvard"]["full_subset_topic_counts"] == {"AG": 30, "AT": 30, "DG": 30}
    assert summary["harvard"]["selected_topic_counts"] == {"AT": 26, "DG": 27}
    assert summary["harvard"]["fully_tagged_document_count"] == 10
    assert summary["harvard"]["excluded_untagged_document_count"] == 2
    assert summary["mit_18_700"]["full_aggregate_count"] == 47
    assert summary["mit_18_700"]["verified_selected_problem_sets"] == [1, 2]
    assert summary["unresolved_selected_slot_count"] == 0
    assert all(row["resolution_level"] == "atomic_with_start_page" for row in rows)
    assert all(row["contains_problem_text"] is False for row in rows)
    assert len({(row["source_file_sha256"], row["document_problem_ordinal"]) for row in rows}) == 61
    rendered = evidence_path.read_text(encoding="utf-8")
    assert '"problem":' not in rendered
    assert '"solution":' not in rendered
    assert '"answer":' not in rendered
