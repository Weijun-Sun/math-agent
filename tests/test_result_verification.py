from math_agent.agent_algorithms.openai_math.result_verification import (
    run_candidate_hard_checks,
)


PROBLEM = r"""
For any integer n >= 2, let N(n) be the maximal number of triples
(a_{i}, b_{i}, c_{i}) of nonnegative integers such that
a_{i} + b_{i} + c_{i} = n and, if i != j, then
a_{i} \neq a_{j}, b_{i} \neq b_{j}, and c_{i} \neq c_{j}.
"""


def test_small_case_enumeration_rejects_false_triple_bound() -> None:
    result = run_candidate_hard_checks(
        problem=PROBLEM,
        artifact_contents=[r"N(n) \leq \left\lfloor\frac{n+2}{2}\right\rfloor"],
    )

    assert result["valid"] is False
    assert result["checks"] == ["distinct_coordinate_triple_small_n_enumeration"]
    assert result["issues"][0]["reason_type"] == "wrong_claim"
    assert "n=3" in result["issues"][0]["counterexample"]


def test_small_case_enumeration_accepts_matching_triple_formula() -> None:
    result = run_candidate_hard_checks(
        problem=PROBLEM,
        artifact_contents=[r"N(n)=\left\lfloor\frac{2n+3}{3}\right\rfloor"],
    )

    assert result["valid"] is True
    assert result["issues"] == []


def test_small_case_enumeration_rejects_equivalent_false_triple_bound() -> None:
    result = run_candidate_hard_checks(
        problem=PROBLEM,
        artifact_contents=[r"N(n) \leq \lfloor n/2 \rfloor + 1"],
    )

    assert result["valid"] is False
    assert "n=3" in result["issues"][0]["counterexample"]


def test_unrelated_problem_is_not_subject_to_triple_checker() -> None:
    result = run_candidate_hard_checks(
        problem="Solve x^2 = 4.",
        artifact_contents=[r"N(n)=\left\lfloor\frac{n+2}{2}\right\rfloor"],
    )

    assert result == {"valid": True, "checks": [], "issues": []}
