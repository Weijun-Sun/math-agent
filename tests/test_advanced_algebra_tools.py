from __future__ import annotations

import inspect

from math_agent.math_tools.advanced_algebra import linear_algebra_tools, rule_tools
from math_agent.math_tools.tool_manifests import load_tool_manifests
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher


VALID_CASES = {
    "to_matrix": ({"data": [[1, 2], [3, 4]]}, "Matrix([[1, 2], [3, 4]])"),
    "matrix_add": (
        {"a": [[1, 2], [3, 4]], "b": [[5, 6], [7, 8]]},
        "Matrix([[6, 8], [10, 12]])",
    ),
    "matrix_multiply": (
        {"a": [[1, 2], [3, 4]], "b": [[5, 6], [7, 8]]},
        "Matrix([[19, 22], [43, 50]])",
    ),
    "matrix_transpose": (
        {"a": [[1, 2, 3], [4, 5, 6]]},
        "Matrix([[1, 4], [2, 5], [3, 6]])",
    ),
    "matrix_power": ({"a": [[1, 1], [0, 1]], "n": 3}, "Matrix([[1, 3], [0, 1]])"),
    "trace": ({"a": [[1, 2], [3, 4]]}, "5"),
    "determinant": ({"a": [[1, 2], [3, 4]]}, "-2"),
    "inverse_matrix": ({"a": [[1, 2], [3, 5]]}, "Matrix([[-5, 2], [3, -1]])"),
    "matrix_rank": ({"a": [[1, 2], [2, 4]]}, "1"),
    "rref": (
        {"a": [[1, 2, 3], [2, 4, 6]]},
        "rref: Matrix([[1, 2, 3], [0, 0, 0]]), pivots: (0,)",
    ),
    "solve_linear_system_matrix": (
        {"a": [[1, 1], [2, -1]], "b": [3, 3]},
        "Matrix([[2], [1]])",
    ),
    "is_linearly_independent": ({"vectors": [[1, 0], [0, 1]]}, True),
    "basis_and_dimension": (
        {"vectors": [[1, 0], [2, 0], [0, 1]]},
        "basis: Matrix([[0], [1]]),Matrix([[1], [0]]), dimension: 2",
    ),
    "nullspace_basis": ({"a": [[1, 2], [2, 4]]}, "Matrix([[-2], [1]])"),
    "columnspace_basis": ({"a": [[1, 2], [2, 4]]}, "Matrix([[1], [2]])"),
    "rowspace_basis": ({"a": [[1, 2], [2, 4]]}, "Matrix([[1, 2]])"),
    "characteristic_polynomial": (
        {"a": [[1, 2], [3, 4]], "variable": "t"},
        "t**2 - 5*t - 2",
    ),
    "eigenvalues": ({"a": [[2, 1], [0, 2]]}, "2,2"),
    "eigenvectors": (
        {"a": [[2, 0], [0, 3]]},
        "(2, 1, [Matrix([\n[1],\n[0]])]),(3, 1, [Matrix([\n[0],\n[1]])])",
    ),
    "diagonalize_matrix": (
        {"a": [[2, 0], [0, 3]]},
        "P: Matrix([[1, 0], [0, 1]]), D: Matrix([[2, 0], [0, 3]])",
    ),
    "jordan_form": (
        {"a": [[2, 1], [0, 2]]},
        "P: Matrix([[1, 0], [0, 1]]), J: Matrix([[2, 1], [0, 2]])",
    ),
    "solve_homogeneous_system": ({"a": [[1, 2], [2, 4]]}, "Matrix([[-2], [1]])"),
    "rank_nullity": ({"a": [[1, 2, 3], [2, 4, 6]]}, "rank: 1, nullity: 2"),
    "quadratic_form_definiteness": ({"matrix_data": [[2, 0], [0, -3]]}, "indefinite"),
    "gram_schmidt": (
        {"vectors": [[1, 1], [1, 0]], "normalize": False},
        "Matrix([[1/2], [-1/2]]),Matrix([[1], [1]])",
    ),
    "linear_algebra_inner_product": ({"a": [1, 2, 3], "b": [4, 5, 6]}, "32"),
    "vector_norm": ({"a": [3, 4]}, "5"),
    "projection": ({"vector": [1, 2], "onto": [1, 0]}, "Matrix([[1], [0]])"),
    "rule_linear_algebra_symbolic": (
        {
            "problem": (
                r"Compute the determinant of $\begin{pmatrix}"
                r"1&2\\3&4\end{pmatrix}$."
            )
        },
        {"final_answer": "-2"},
    ),
}


def _execute(dispatcher: MathToolDispatcher, name: str, arguments: dict):
    return dispatcher.execute(
        {"request_id": f"test_{name}", "tool_name": name, "arguments": arguments},
        active_tools=[name],
    )


def test_all_advanced_algebra_tools_execute_representative_inputs() -> None:
    dispatcher = MathToolDispatcher(timeout=10)
    manifests = load_tool_manifests()
    subject_tools = {name for name, contract in manifests.items() if contract.subject == "advanced_algebra"}

    assert subject_tools == set(VALID_CASES)
    for name, (arguments, expected) in VALID_CASES.items():
        execution = _execute(dispatcher, name, arguments)
        assert execution.status == "success", (name, execution.message)
        if name == "rule_linear_algebra_symbolic":
            assert execution.result["final_answer"] == expected["final_answer"]
        else:
            assert execution.result == expected, name


def test_eigenvectors_returns_grouped_eigenspace_data() -> None:
    execution = _execute(
        MathToolDispatcher(),
        "eigenvectors",
        {"a": [[2, 0], [0, 3]]},
    )
    assert execution.status == "success"
    assert "(2, 1," in execution.result
    assert "(3, 1," in execution.result
    assert "Matrix" in execution.result


def test_advanced_algebra_contracts_are_specific_and_function_owned() -> None:
    manifests = load_tool_manifests()
    modules = (linear_algebra_tools, rule_tools)
    expected_conditions = {
        name: condition
        for module in modules
        for name, condition in module.TOOL_CONDITIONS.items()
    }

    for name, contract in manifests.items():
        if contract.subject != "advanced_algebra":
            continue
        callable_name = contract.callable_name
        assert contract.conditions == (expected_conditions[callable_name],)
        assert expected_conditions[callable_name] in contract.native_tool["function"]["description"]
        assert "All supplied arguments" not in contract.native_tool["function"]["description"]
        assert "computed mathematical result" not in contract.native_tool["function"]["description"]

        module = linear_algebra_tools if contract.module.endswith("linear_algebra_tools") else rule_tools
        signature = inspect.signature(getattr(module, callable_name))
        properties = contract.native_tool["function"]["parameters"]["properties"]
        assert set(properties) == set(signature.parameters)


def test_invalid_linear_algebra_inputs_fail_without_misleading_results() -> None:
    dispatcher = MathToolDispatcher()
    cases = (
        ("matrix_add", {"a": [[1, 2]], "b": [[1], [2]]}),
        ("matrix_multiply", {"a": [[1, 2]], "b": [[1, 2]]}),
        ("inverse_matrix", {"a": [[1, 2], [2, 4]]}),
        ("solve_linear_system_matrix", {"a": [[1, 0], [0, 1]], "b": [1]}),
        ("is_linearly_independent", {"vectors": []}),
        ("projection", {"vector": [1, 2], "onto": [0, 0]}),
        ("quadratic_form_definiteness", {"matrix_data": [[1, 2], [0, 1]]}),
    )
    for name, arguments in cases:
        execution = _execute(dispatcher, name, arguments)
        assert execution.status == "failed", name


def test_rule_tool_exposes_no_internal_subject_parameter() -> None:
    tool = MathToolDispatcher().openai_tools_for_names(["rule_linear_algebra_symbolic"])[0]
    parameters = tool["function"]["parameters"]
    assert set(parameters["properties"]) == {"problem"}
    assert parameters["required"] == ["problem"]
