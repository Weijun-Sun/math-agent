from math_agent.agent_algorithms.openai_math.planning import (
    STEP_PLANNER_SYSTEM_PROMPT,
    build_step_planner_prompt,
    parse_step_plan,
)


PLAN_RESPONSE = """
[[PLAN_BEGIN]]
[[STEP_BEGIN]]
[[STEP_ID_BEGIN]]step_1[[STEP_ID_END]]
[[GOAL_BEGIN]]Compute the committee-count expression[[GOAL_END]]
[[INPUT_BEGIN]]ten labeled students and committees of size three[[INPUT_END]]
[[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]a justified exact expression for the committee count is established[[SUCCESS_CRITERIA_END]]
[[DEPENDENCIES_BEGIN]]none[[DEPENDENCIES_END]]
[[STEP_END]]
[[STEP_BEGIN]]
[[STEP_ID_BEGIN]]step_2[[STEP_ID_END]]
[[GOAL_BEGIN]]Evaluate the exact expression C(10,3)[[GOAL_END]]
[[INPUT_BEGIN]]C(10,3) from step_1[[INPUT_END]]
[[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]a justified exact integer count is established[[SUCCESS_CRITERIA_END]]
[[DEPENDENCIES_BEGIN]]step_1[[DEPENDENCIES_END]]
[[STEP_END]]
[[PLAN_END]]
"""


def test_parse_step_plan_marker_protocol() -> None:
    plan = parse_step_plan(PLAN_RESPONSE)

    assert plan.parse_ok is True
    assert [step.step_id for step in plan.steps] == ["step_1", "step_2"]
    assert plan.steps[1].dependencies == ["step_1"]


def test_parse_step_plan_line_protocol() -> None:
    response = (
        "Step 1: GOAL: Compute C(10,3) | INPUT: n=10 and k=3 | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a justified exact integer value is established | DEPENDENCIES: none\n"
        "Step 2: GOAL: State the final count | INPUT: C(10,3) from step_1 | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a justified exact integer count is established | DEPENDENCIES: step_1"
    )
    plan = parse_step_plan(response)

    assert plan.parse_ok is True
    assert plan.steps[0].step_id == "step_1"
    assert plan.steps[0].goal == "Compute C(10,3)"
    assert plan.steps[1].dependencies == ["step_1"]


def test_line_protocol_slices_fields_by_keyword_boundaries() -> None:
    response = (
        "Step 1: GOAL: Compute an expression whose prose mentions INPUT: as text | "
        "INPUT: Let s be the literal string 'INPUT: not a field' and n=3 | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: an exact expression involving s and n is established | DEPENDENCIES: none\n"
        "Step 2: GOAL: Simplify the expression from step_1 | INPUT: expression from Step 1 | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: the expression is fully simplified | DEPENDENCIES: Step 1"
    )

    plan = parse_step_plan(response)

    assert plan.parse_ok is True
    assert "INPUT: not a field" in plan.steps[0].input
    assert plan.steps[1].dependencies == ["step_1"]


def test_line_protocol_accepts_wrapped_step_fields() -> None:
    response = (
        "Step 1: GOAL: Compute the determinant D\n"
        "| INPUT: A=[[1,2],[3,4]]\n"
        "| EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a justified exact integer value of D is established\n"
        "| DEPENDENCIES: none\n"
        "Step 2: GOAL: State the determinant value\n"
        "| INPUT: D from Step 1\n"
        "| EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a justified exact integer value is established\n"
        "| DEPENDENCIES: Step 1"
    )

    plan = parse_step_plan(response)

    assert plan.parse_ok is True
    assert len(plan.steps) == 2
    assert plan.steps[0].input == "A=[[1,2],[3,4]]"
    assert plan.steps[1].dependencies == ["step_1"]


def test_parse_step_plan_anchored_blocks_accept_ordinary_labels() -> None:
    response = (
        "[[PLAN_BEGIN]]\n"
        "[[STEP_BEGIN]]\n"
        "GOAT: Justify attainability of the maximum\n"
        "INPUT: the candidate length from the preceding argument\n"
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: attainability of the maximum is established\n"
        "DEPENDENCIES: none\n"
        "[[STEP_END]]\n"
        "[[PLAN_END]]"
    )
    plan = parse_step_plan(response)

    assert plan.parse_ok is True
    assert plan.steps[0].step_id == "step_1"
    assert plan.steps[0].goal == "Justify attainability of the maximum"


def test_anchored_block_repairs_one_character_goal_label_typo() -> None:
    response = (
        "[[PLAN_BEGIN]]\n[[STEP_BEGIN]]\n"
        "Step ID: step_1\n"
        "GOOL: Compute the determinant D\n"
        "INPUT: A=[[1,2],[3,4]]\n"
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a justified exact integer value of D is established\n"
        "DEPENDENCIES: none\n"
        "[[STEP_END]]\n[[PLAN_END]]"
    )

    plan = parse_step_plan(response)

    assert plan.parse_ok is True
    assert plan.steps[0].goal == "Compute the determinant D"


def test_anchored_block_accepts_local_field_wrappers_and_surrounding_text() -> None:
    response = (
        "planner note that must be ignored\n"
        "[[PLAN_BEGIN]]\n"
        "[[STEP_BEGIN]]\n"
        "[step_id]step_1[/step_id]\n"
        "[goal]\nCompute the determinant D\n[/goal]\n"
        "[input]A=[[1,2],[3,4]][/input]\n"
        "[expected_output]a proof or exact mathematical expression[/expected_output][success_criteria]a justified exact integer value of D is established[/success_criteria]\n"
        "[dependencies]none[/dependencies]\n"
        "[[STEP_END]]\n"
        "[[PLAN_END]]\n"
        "trailing model text"
    )

    plan = parse_step_plan(response)

    assert plan.parse_ok is True
    assert plan.steps[0].step_id == "step_1"
    assert plan.steps[0].goal == "Compute the determinant D"


def test_parse_step_plan_accepts_single_bracket_step_anchors() -> None:
    response = (
        "[PLAN_BEGIN]\n"
        "[STEP_BEGIN]\n"
        "GOAL: Compute the determinant D\n"
        "INPUT: A=[[1,2],[3,4]]\n"
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a justified exact integer value of D is established\n"
        "DEPENDENCIES: none\n"
        "[STEP_END]\n"
        "[PLAN_END]"
    )
    plan = parse_step_plan(response)

    assert plan.parse_ok is True
    assert plan.steps[0].step_id == "step_1"


def test_line_protocol_rejects_explanation_after_steps() -> None:
    response = (
        "Step 1: GOAL: Compute C(10,3) | INPUT: n=10 and k=3 | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a justified exact integer value is established | DEPENDENCIES: none\n"
        "The answer follows by direct counting."
    )
    plan = parse_step_plan(response)

    assert plan.parse_ok is False
    assert plan.parse_error == "simple_plan_extra_text"


def test_concrete_search_goal_is_not_rejected_as_implicit() -> None:
    response = (
        "Step 1: GOAL: Search for maximal consecutive runs in D | "
        "INPUT: D is the set of products of two primes | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: all maximal runs in the stated finite range are identified | "
        "DEPENDENCIES: none"
    )
    plan = parse_step_plan(response)

    assert plan.parse_ok is True


def test_parse_step_plan_repairs_one_repeated_begin_marker() -> None:
    malformed = PLAN_RESPONSE.replace(
        "[[GOAL_END]]\n[[INPUT_BEGIN]]",
        "[[GOAL_BEGIN]]\n[[INPUT_BEGIN]]",
        1,
    )
    plan = parse_step_plan(malformed)

    assert plan.parse_ok is True
    assert plan.steps[0].goal == "Compute the committee-count expression"
    assert plan.steps[0].status == "pending"


def test_parser_rejects_unstructured_model_output() -> None:
    plan = parse_step_plan("I will solve the whole problem now.")

    assert plan.parse_ok is False
    assert plan.parse_error == "planner_protocol_missing"


def test_parser_rejects_incomplete_marker_protocol() -> None:
    plan = parse_step_plan(
        "[[PLAN_BEGIN]]\n[[STEP_BEGIN]]\nSTEP_ID: step_1\n"
        "[[STEP_END]]\n[[PLAN_END]]"
    )

    assert plan.parse_ok is False
    assert plan.parse_error == "step_block_fields_missing"


def test_parser_requires_all_five_fields() -> None:
    plan = parse_step_plan(
        "[[PLAN_BEGIN]]\n[[STEP_BEGIN]]\n"
        "[[STEP_ID_BEGIN]]step_1[[STEP_ID_END]]\n"
        "[[GOAL_BEGIN]]Compute the count[[GOAL_END]]\n"
        "[[INPUT_BEGIN]]n=10[[INPUT_END]]\n"
        "[[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]a justified integer count is established[[SUCCESS_CRITERIA_END]]\n"
        "[[STEP_END]]\n[[PLAN_END]]"
    )

    assert plan.parse_ok is False
    assert plan.parse_error == "marker_step_fields_missing"


def test_parser_requires_dependencies_to_reference_an_earlier_step() -> None:
    plan = parse_step_plan(
        "[[PLAN_BEGIN]]\n[[STEP_BEGIN]]\n"
        "[[STEP_ID_BEGIN]]step_2[[STEP_ID_END]]\n"
        "[[GOAL_BEGIN]]Compute the count[[GOAL_END]]\n"
        "[[INPUT_BEGIN]]n=10[[INPUT_END]]\n"
        "[[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]a justified integer count is established[[SUCCESS_CRITERIA_END]]\n"
        "[[DEPENDENCIES_BEGIN]]step_1[[DEPENDENCIES_END]]\n"
        "[[STEP_END]]\n[[PLAN_END]]"
    )

    assert plan.parse_ok is False
    assert plan.parse_error == "invalid_dependency:step_2:step_1"


def test_parser_accepts_broad_goal_wording() -> None:
    response = (
        "Step 1: GOAL: Hypothesize the general formula for A_n | "
        "INPUT: A_1=1, A_2=3, A_3=6 | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: A candidate expression for A_n is stated | "
        "DEPENDENCIES: none\n"
        "Step 2: GOAL: Prove the candidate formula | "
        "INPUT: candidate expression from step_1 and recurrence "
        "A_n=A_{n-1}+n | EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: The candidate is proved or a specific obstruction is established | "
        "DEPENDENCIES: step_1"
    )

    plan = parse_step_plan(response)

    assert plan.parse_ok is True
    assert [step.step_id for step in plan.steps] == ["step_1", "step_2"]


def test_planner_prompt_declares_marker_protocol_without_step_limit() -> None:
    assert "Step 1: GOAL:" in STEP_PLANNER_SYSTEM_PROMPT
    assert "SUCCESS_CRITERIA" in STEP_PLANNER_SYSTEM_PROMPT
    assert "EXPECTED_OUTPUT" in STEP_PLANNER_SYSTEM_PROMPT
    assert "METHOD_HINTS" in STEP_PLANNER_SYSTEM_PROMPT
    assert "DEPENDENCIES" in STEP_PLANNER_SYSTEM_PROMPT
    assert "Do not output JSON" in STEP_PLANNER_SYSTEM_PROMPT
    assert "Maximum new steps" not in STEP_PLANNER_SYSTEM_PROMPT


def test_planner_user_prompt_matches_primary_line_protocol() -> None:
    prompt = build_step_planner_prompt(problem="Compute 2+2", problem_spec={})

    assert "one Step N line per step" in prompt
    assert "GOAL, INPUT, EXPECTED_OUTPUT, SUCCESS_CRITERIA" in prompt


def test_structural_parser_leaves_prescribed_method_for_plan_critic() -> None:
    plan = parse_step_plan(
        "Step 1: GOAL: Prove termination using Phi | INPUT: the transition rule | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a valid proof of termination | DEPENDENCIES: none"
    )

    assert plan.parse_ok is True


def test_quality_gate_reports_answer_value_for_plan_critic() -> None:
    plan = parse_step_plan(
        "Step 1: GOAL: Determine the finite count | INPUT: the stated finite set | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: the answer is 106 | DEPENDENCIES: none"
    )

    assert plan.parse_ok is True
    assert "invalid_plan_quality:answer_value_leaked:step_1" in plan.quality_warnings


def test_quality_gate_reports_asserted_result_for_plan_critic() -> None:
    plan = parse_step_plan(
        "Step 1: GOAL: Determine the rank | INPUT: matrix J_n | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: rank(J_n) is established as n/2 | DEPENDENCIES: none"
    )

    assert plan.parse_ok is True
    assert "invalid_plan_quality:result_leaked:step_1" in plan.quality_warnings


def test_structural_parser_leaves_selected_method_for_plan_critic() -> None:
    plan = parse_step_plan(
        "Step 1: GOAL: Define the probability generating function | "
        "INPUT: the independent coin probabilities | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a suitable polynomial representation is established | "
        "DEPENDENCIES: none",
        problem="Find the probability that an even number of coins show heads.",
    )

    assert plan.parse_ok is True


def test_structural_parser_leaves_hidden_dependency_for_plan_critic() -> None:
    response = (
        "Step 1: GOAL: Establish a local bound | INPUT: n is a positive integer | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a justified bound is established | DEPENDENCIES: none\n"
        "Step 2: GOAL: Deduce the target bound | INPUT: n is a positive integer | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a valid proof of the target bound is established | "
        "DEPENDENCIES: step_1"
    )

    plan = parse_step_plan(response)

    assert plan.parse_ok is True


def test_structural_parser_leaves_step_granularity_for_plan_critic() -> None:
    plan = parse_step_plan(
        "Step 1: GOAL: Find a candidate quantity and prove its monotonicity | "
        "INPUT: the transition rule | EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a suitable quantity and its "
        "required property are established | DEPENDENCIES: none"
    )

    assert plan.parse_ok is True


def test_quality_gate_accepts_atomic_termination_decomposition() -> None:
    response = (
        "Step 1: GOAL: Identify a suitable well-founded quantity | "
        "INPUT: the state space and transition rule | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a candidate quantity with a stated domain is identified | "
        "DEPENDENCIES: none\n"
        "Step 2: GOAL: Check the candidate on one transition | "
        "INPUT: the candidate from step_1 and one arbitrary legal transition | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: the before-and-after relation is established | "
        "DEPENDENCIES: step_1\n"
        "Step 3: GOAL: Establish the required global transition property | "
        "INPUT: the candidate from step_1 and transition relation from step_2 | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: the property holds for every legal transition | "
        "DEPENDENCIES: step_1, step_2\n"
        "Step 4: GOAL: Deduce termination | INPUT: the global property from step_3 | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a valid proof of termination is established | "
        "DEPENDENCIES: step_3"
    )

    plan = parse_step_plan(response)

    assert plan.parse_ok is True
    assert len(plan.steps) == 4


def test_prompt_allows_concrete_candidate_methods_without_promoting_them() -> None:
    assert "mathematical solution planner" in STEP_PLANNER_SYSTEM_PROMPT
    assert "candidate formulas" in STEP_PLANNER_SYSTEM_PROMPT
    assert "not verified facts" in STEP_PLANNER_SYSTEM_PROMPT
    assert "downstream Solver" in STEP_PLANNER_SYSTEM_PROMPT


def test_single_termination_obligation_is_valid() -> None:
    plan = parse_step_plan(
        "Step 1: GOAL: Prove that the process terminates | "
        "INPUT: the original state space and transition rule | "
        "EXPECTED_OUTPUT: a termination proof | "
        "SUCCESS_CRITERIA: a rigorous argument rules out every infinite legal trajectory | "
        "DEPENDENCIES: none | METHOD_HINTS: consider a potential function"
    )

    assert plan.parse_ok is True
    assert plan.steps[0].expected_output == "a termination proof"
    assert plan.steps[0].method_hints == ["consider a potential function"]


def test_nonbinding_use_method_hint_is_not_rejected_locally() -> None:
    plan = parse_step_plan(
        "Step 1: GOAL: Prove termination | "
        "INPUT: the state space and transition rule | "
        "EXPECTED_OUTPUT: a termination proof | "
        "SUCCESS_CRITERIA: every infinite legal trajectory is excluded | "
        "DEPENDENCIES: none | METHOD_HINTS: use a potential function if useful"
    )

    assert plan.parse_ok is True


def test_expected_output_cannot_reveal_answer() -> None:
    plan = parse_step_plan(
        "Step 1: GOAL: Determine the minimum n | INPUT: the original constraints | "
        "EXPECTED_OUTPUT: n=101 | SUCCESS_CRITERIA: minimality and attainability "
        "are both rigorously established | DEPENDENCIES: none | METHOD_HINTS: none"
    )

    assert plan.parse_ok is True
    assert "invalid_plan_quality:result_leaked:step_1" in plan.quality_warnings


def test_method_hint_cannot_bind_solver_or_assert_formula() -> None:
    plan = parse_step_plan(
        "Step 1: GOAL: Prove that the process terminates | "
        "INPUT: the original state space and transition rule | "
        "EXPECTED_OUTPUT: a termination proof | "
        "SUCCESS_CRITERIA: every infinite legal trajectory is rigorously excluded | "
        "DEPENDENCIES: none | METHOD_HINTS: must use Phi(C)=number of heads"
    )

    assert plan.parse_ok is True
    assert "invalid_plan_quality:binding_method_hint:step_1" in plan.quality_warnings
