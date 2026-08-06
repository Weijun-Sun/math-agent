from math_agent.agent_algorithms.openai_math.planning.plan_critic import (
    PLAN_CRITIC_SYSTEM_PROMPT,
    build_plan_critic_prompt,
    parse_plan_critic_response,
)


def test_plan_critic_parses_accepted_review() -> None:
    review = parse_plan_critic_response(
        "[[PLAN_CRITIC_STATUS_BEGIN]]accepted[[PLAN_CRITIC_STATUS_END]]\n"
        "[[PLAN_CRITIC_ISSUES_BEGIN]]none[[PLAN_CRITIC_ISSUES_END]]"
    )

    assert review.parse_ok is True
    assert review.status == "accept"
    assert review.issues == []


def test_plan_critic_parses_rejected_review_with_issue_codes() -> None:
    review = parse_plan_critic_response(
        "[[PLAN_CRITIC_STATUS_BEGIN]]rejected[[PLAN_CRITIC_STATUS_END]]\n"
        "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
        "MISSING_DEPENDENCY | step_2 | Fact A is unavailable\n"
        "UNVERIFIED_CLAIM | step_3 | The example has not been proved\n"
        "[[PLAN_CRITIC_ISSUES_END]]"
    )

    assert review.parse_ok is True
    assert review.status == "repair"
    assert len(review.issues) == 2


def test_plan_critic_extracts_local_suffix_repair_scope() -> None:
    review = parse_plan_critic_response(
        "[[PLAN_CRITIC_STATUS_BEGIN]]rejected[[PLAN_CRITIC_STATUS_END]]\n"
        "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
        "DEPENDENCY_GAP | step_3 | missing verified output; "
        "REPAIR_SCOPE: suffix_from=step_3\n"
        "[[PLAN_CRITIC_ISSUES_END]]"
    )

    assert review.parse_ok is True
    assert review.repair_scope == "step_3"


def test_plan_critic_prompt_contains_plan_and_trusted_state() -> None:
    prompt = build_plan_critic_prompt(
        problem="Prove termination.",
        candidate_plan={"steps": [{"id": "step_1", "goal": "Solve everything"}]},
        verified_facts={"F1": {"statement": "n > 0"}},
        failures=[{"step_id": "old_step", "reason": "counterexample"}],
    )

    assert "Solve everything" in prompt
    assert "n > 0" in prompt
    assert "counterexample" in prompt
    assert "Do not output JSON" in PLAN_CRITIC_SYSTEM_PROMPT
    assert "not a second solver" in PLAN_CRITIC_SYSTEM_PROMPT
    assert "Never include a solution" in PLAN_CRITIC_SYSTEM_PROMPT


def test_plan_critic_parses_structured_issue_fields() -> None:
    review = parse_plan_critic_response(
        "[[PLAN_CRITIC_STATUS_BEGIN]]rejected[[PLAN_CRITIC_STATUS_END]]\n"
        "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
        "UNVERIFIED_CLAIM | step_2 | severity=fatal | ISSUE: locked method | "
        "TEST: inspect the candidate claim | REPAIR_SCOPE: suffix_from=step_2 | "
        "MINIMAL_REPAIR: remove the forced formula | BLOCKS_EXECUTION: true\n"
        "[[PLAN_CRITIC_ISSUES_END]]"
    )

    issue = review.issue_objects[0]
    assert issue.code == "UNVERIFIED_CLAIM"
    assert issue.step_id == "step_2"
    assert review.status == "accept"
    assert issue.severity == "advisory"
    assert issue.repair_scope == "step_2"
    assert issue.blocks_execution is False


def test_plan_critic_supports_accept_repair_reject_protocol() -> None:
    repair = parse_plan_critic_response(
        "[[PLAN_CRITIC_STATUS_BEGIN]]repair[[PLAN_CRITIC_STATUS_END]]\n"
        "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
        "MISSING_DEPENDENCY | step_2 | ISSUE: required input is unavailable | "
        "REPAIR_SCOPE: step_2 | MINIMAL_REPAIR: declare the dependency\n"
        "[[PLAN_CRITIC_ISSUES_END]]"
    )
    reject = parse_plan_critic_response(
        "[[PLAN_CRITIC_STATUS_BEGIN]]reject[[PLAN_CRITIC_STATUS_END]]\n"
        "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
        "ROOT_COVERAGE_GAP | plan | ISSUE: a required subproblem is omitted | "
        "REPAIR_SCOPE: suffix_from=step_2 | MINIMAL_REPAIR: replace the route\n"
        "[[PLAN_CRITIC_ISSUES_END]]"
    )

    assert repair.status == "repair"
    assert repair.repair_scope == "step_2"
    assert reject.status == "reject"
    assert "accept or repair or reject" in PLAN_CRITIC_SYSTEM_PROMPT


def test_parser_downgrades_explicit_reject_for_advisory_issue() -> None:
    review = parse_plan_critic_response(
        "[[PLAN_CRITIC_STATUS_BEGIN]]reject[[PLAN_CRITIC_STATUS_END]]\n"
        "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
        "STEP_TOO_LARGE | step_2 | severity=repairable | "
        "ISSUE: this may still be difficult | BLOCKS_EXECUTION: false\n"
        "[[PLAN_CRITIC_ISSUES_END]]"
    )

    assert review.status == "accept"
    assert review.issue_objects[0].severity == "advisory"
    assert review.issue_objects[0].blocks_execution is False


def test_parser_preserves_hard_reject_for_deterministic_issue() -> None:
    review = parse_plan_critic_response(
        "[[PLAN_CRITIC_STATUS_BEGIN]]rejected[[PLAN_CRITIC_STATUS_END]]\n"
        "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
        "DAG_CYCLE | step_2 | ISSUE: step_1 and step_2 form a cycle\n"
        "[[PLAN_CRITIC_ISSUES_END]]"
    )

    assert review.status == "reject"
    assert review.issue_objects[0].blocks_execution is True


def test_parser_reads_unlabelled_positional_critic_fields() -> None:
    review = parse_plan_critic_response(
        "[[PLAN_CRITIC_STATUS_BEGIN]]reject[[PLAN_CRITIC_STATUS_END]]\n"
        "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
        "INVALID_GOAL | step_1 | fatal | This step is unrelated to the original problem. | "
        "Replace the unrelated route. | step_1 |\n"
        "[[PLAN_CRITIC_ISSUES_END]]"
    )

    issue = review.issue_objects[0]
    assert issue.concrete_issue == "This step is unrelated to the original problem."
    assert issue.repair_scope == "step_1"
