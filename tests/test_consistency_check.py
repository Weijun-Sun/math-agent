from __future__ import annotations

from math_agent.agent_algorithms.openai_math.consistency_check import (
    run_consistency_check,
)


def _check(
    statement: str,
    *,
    facts: dict | None = None,
    constraints: list[str] | None = None,
    branch_id: str = "",
) -> dict:
    return run_consistency_check(
        claims=[{"statement": statement, "scope": {"branch_id": branch_id}}],
        fact_ledger=facts or {},
        hard_constraints=constraints or [],
    )


def test_exact_assignment_is_checked_against_hard_constraint() -> None:
    result = _check("x = 3", constraints=["x^2 = 4"])

    assert result["checked"] is True
    assert result["contradicted"] is True
    assert result["issues"][0]["check"] == "hard_constraint_substitution"


def test_same_branch_verified_assignment_conflict_is_rejected() -> None:
    result = _check(
        "x = 3",
        branch_id="case_a",
        facts={
            "fact_1": {
                "status": "verified",
                "statement": "x = 2",
                "scope": {"branch_id": "case_a"},
            }
        },
    )

    assert result["contradicted"] is True
    assert result["issues"][0]["check"] == "verified_fact_conflict"


def test_different_proof_branches_do_not_conflict() -> None:
    result = _check(
        "x = 3",
        branch_id="case_b",
        facts={
            "fact_1": {
                "status": "verified",
                "statement": "x = 2",
                "scope": {"branch_id": "case_a"},
            }
        },
    )

    assert result["contradicted"] is False
    assert result["checked"] is False


def test_natural_language_and_multiline_text_are_skipped() -> None:
    result = _check("Therefore x = 3.\nThis closes the case.", constraints=["x^2 = 4"])

    assert result == {
        "checked": False,
        "contradicted": False,
        "reason_type": "",
        "issues": [],
        "details": [],
    }


def test_symbolic_residual_is_not_treated_as_a_contradiction() -> None:
    result = _check("x = 2", constraints=["x + y = 3"])

    assert result["contradicted"] is False
    assert result["checked"] is False
