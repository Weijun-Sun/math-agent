from __future__ import annotations

from experiment.solver_pass1_report import normalize_answer


def test_normalize_answer_removes_only_submission_wrappers() -> None:
    assert normalize_answer(r"\boxed{\dfrac{1}{2}}") == normalize_answer(r"$\frac{1}{2}$")
    assert normalize_answer(r"\boxed{B,D}") == normalize_answer("B, D")


def test_normalize_answer_does_not_claim_symbolic_equivalence() -> None:
    assert normalize_answer("2-2m") != normalize_answer("-4(m-1)")
