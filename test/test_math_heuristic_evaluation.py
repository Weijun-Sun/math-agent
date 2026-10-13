from experiment.math_heuristic_answer_eval import answer_content, grade_answer, simple_grade
from experiment.math_heuristic_solver_eval import sanitized_items


def test_answer_keys_are_removed_before_solving():
    assert sanitized_items([{"idx": 0, "problem": "problem", "ground_truth": "secret", "methods": ["secret"]}]) == [
        {"idx": 0, "problem": "problem"},
    ]


def test_boxed_nested_expression_and_choices_are_not_partial_matches():
    assert answer_content(r"Some work. \boxed{\frac{1}{2}}") == r"\frac{1}{2}"
    assert simple_grade("B, D", r"\boxed{DB}") == (True, "choice_set")
    assert simple_grade("B, D", r"\boxed{B}") == (False, "choice_set")
    assert simple_grade("正确", "true") == (True, "boolean")


def test_symbolic_equivalence_and_mismatches():
    assert grade_answer(r"$\frac{1}{2}$", r"\boxed{0.5}")["correct"]
    assert not grade_answer("20460", r"\boxed{2^{20}-2=1048574}")["correct"]
    assert not grade_answer("5129", "UNDETERMINED")["correct"]


def test_missing_answers_are_not_accepted_by_symbolic_parser():
    assert not grade_answer("2026, 2030", r"\boxed{2026}")["correct"]
    assert not grade_answer(
        r"$A(x)=1-x, A(x)=1+2x, A(x)=1-x^{2}$",
        r"\boxed{A(x)=1-x^{2}}",
    )["correct"]


def test_numeric_solution_lists_require_every_member():
    assert not grade_answer("1/3, 2", "2")["correct"]
    assert not grade_answer("1/3, 2", "1/3")["correct"]
    assert grade_answer("1/3, 2", r"\boxed{2, \frac{1}{3}}")["correct"]
    assert not grade_answer("1/3, 2", "1/3, 1/3")["correct"]
    assert not grade_answer("(1/3, 2)", "(2, 1/3)")["correct"]


def test_ellipsis_notation_does_not_change_the_answer_or_the_endpoint():
    expected = r"$1,2,\ldots,1235$"
    assert simple_grade(expected, r"\boxed{1, 2, \dots, 1235}") == (True, "exact")
    assert simple_grade(expected, "1,2,\u2026,1235") == (True, "exact")
    assert simple_grade(expected, r"1,2,\cdots,1235") == (True, "exact")
    assert simple_grade(expected, r"1,2,\dots,1234")[0] is not True
    assert simple_grade(expected, r"1,2,\dotsc,1235")[0] is not True
