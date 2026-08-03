from scripts.test_multiturn_step_replanning_real_api import (
    answer_contains_reference,
    brute_force_reference,
    build_step_anchor,
    compact_text_observation,
    compact_solve_steps,
    namespace_path,
)


def test_dodecagon_offline_reference_count() -> None:
    reference = brute_force_reference()

    assert reference["labeled_valid_colorings"] == 804
    assert reference["dihedral_orbits"] == 41
    assert reference["orbit_size_distribution"] == {6: 4, 12: 9, 24: 28}


def test_path_steps_are_namespaced_across_full_replans() -> None:
    raw = [{"step_id": "step_1", "goal": "derive a local count"}]

    first = namespace_path(raw, 1)
    second = namespace_path(raw, 2)

    assert first[0]["step_id"] == "path_1.step_1"
    assert second[0]["step_id"] == "path_2.step_1"


def test_step_anchor_exposes_one_current_step_and_completed_facts() -> None:
    current = {
        "step_id": "path_2.step_1",
        "goal": "count fixed colorings for one symmetry type",
        "input": "one reflection cycle structure",
        "expected_output": "one integer fixed-point count",
    }
    solved = [
        {
            "step_id": "path_1.step_1",
            "goal": "count labeled valid colorings",
            "input": "the cycle adjacency constraint",
            "result": "there are 804 labeled valid colorings",
            "internal_status": "accepted",
        }
    ]

    anchor = build_step_anchor(
        problem="Count colorings up to dihedral symmetry.",
        path_id="path_2",
        current_step=current,
        solve_steps=solved,
    )

    assert "path_2.step_1" in anchor
    assert "there are 804" in anchor
    assert "future hidden step" not in anchor
    assert list(compact_solve_steps(solved)[0]) == ["step_id", "goal", "input", "result"]


def test_reference_match_uses_standalone_integer_tokens() -> None:
    assert answer_contains_reference("The answer is 41.", 41)
    assert not answer_contains_reference("The answer is 141.", 41)


def test_text_reasoning_observation_keeps_latest_step_local_content() -> None:
    observation = compact_text_observation("0123456789", limit=4)

    assert observation == "[earlier reasoning omitted]\n6789"
