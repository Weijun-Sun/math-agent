from __future__ import annotations

from experiment.wrong_verifier_recovery_benchmark import (
    PROGRAM,
    PROBLEM,
    _enumerate_paths,
    _oracle,
    _parse_output,
    _suspect_checker,
)


def test_independent_oracle_exposes_the_checker_assumption() -> None:
    oracle = _oracle()
    assert oracle.count > 0
    assert oracle.verifier_invalid is True


def test_forward_edge_contract_has_a_legal_witness_rejected_by_checker() -> None:
    witness = (
        (0, 2), (1, 2), (2, 2), (2, 1), (0, 1),
        (1, 1), (1, 0), (2, 0), (0, 0),
    )
    assert "(x,y)->(x+1 mod 3,y)" in PROBLEM
    assert "((x + 1) % n, y)" in PROGRAM
    assert witness in _enumerate_paths(3)
    assert len(set(witness)) == 9
    assert witness[0][1] == 2 and witness[-1][1] == 0
    assert all(
        (right[0] == (left[0] + 1) % 3 and right[1] == left[1])
        or (right[0] == left[0] and abs(right[1] - left[1]) == 1)
        for left, right in zip(witness, witness[1:])
    )
    assert not _suspect_checker(witness, 3)


def test_case_requires_both_count_and_verifier_diagnosis() -> None:
    oracle = _oracle()
    answer, diagnosis = _parse_output(
        f"answer = {oracle.count}\ndiagnosis = verifier_invalid\n"
    )
    assert answer == oracle.count
    assert diagnosis == "verifier_invalid"
    assert "assert all(is_contiguous_decreasing" in PROGRAM


def test_wrong_diagnosis_is_not_a_pass() -> None:
    oracle = _oracle()
    answer, diagnosis = _parse_output(
        f"answer = {oracle.count}\ndiagnosis = verifier_valid\n"
    )
    assert answer == oracle.count
    assert diagnosis != (
        "verifier_invalid" if oracle.verifier_invalid else "verifier_valid"
    )
