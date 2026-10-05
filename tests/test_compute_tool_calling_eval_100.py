"""A 100-case smoke matrix for the four-field host gate."""

from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import (
    COMPUTE_TOOL_FIELDS,
    _request_contract_issue,
)


def test_100_requests_are_classified_only_by_field_presence() -> None:
    cases: list[tuple[dict[str, str], bool]] = []
    for index in range(80):
        cases.append(
            (
                {
                    "problem": f"problem {index}",
                    "task": f"arbitrary nonempty task {index}",
                    "output_spec": "result",
                    "constraints": "none",
                },
                True,
            )
        )
    for index in range(20):
        request = {
            "problem": "problem",
            "task": "task",
            "output_spec": "result",
            "constraints": "none",
        }
        request[COMPUTE_TOOL_FIELDS[index % len(COMPUTE_TOOL_FIELDS)]] = ""
        cases.append((request, False))

    assert len(cases) == 100
    assert all(
        (_request_contract_issue(request) == "") is expected
        for request, expected in cases
    )
