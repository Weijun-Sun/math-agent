from __future__ import annotations

import inspect
import types
from types import SimpleNamespace
from typing import Union

from math_agent.agent_algorithms.openai_math.nodes.route import select_active_tools
from math_agent.agent_algorithms.openai_math.nodes.route import build_fixed_initial_route
from math_agent.mathmcp.helper_llm import LOCAL_HELPER_PROMPT, LocalGoalLLM
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher
from math_agent.agent_algorithms.openai_math.reasoning.control_tools import control_tool_schemas
from math_agent.schemas import RouteDecision
from math_agent.math_tools.tool_catalog import function_tool_contract, native_parameter_schema
from math_agent.math_tools.tool_manifests import SUBJECT_PACKAGES, load_tool_manifests


JSON_TYPES = {"array", "boolean", "integer", "null", "number", "object", "string"}


def test_native_parameter_schema_handles_typing_union_without_union_type(monkeypatch) -> None:
    annotation = Union[int, str]
    monkeypatch.delattr(types, "UnionType", raising=False)

    assert native_parameter_schema(annotation) == {
        "anyOf": [{"type": "integer"}, {"type": "string"}]
    }


def test_subject_manifests_are_complete_and_drive_native_tools() -> None:
    manifests = load_tool_manifests()
    dispatcher = MathToolDispatcher()

    assert len(SUBJECT_PACKAGES) == 19
    assert set(manifests) == set(dispatcher.available_tool_names())
    for name, contract in manifests.items():
        assert contract.conditions, name
        assert contract.return_description, name
        assert contract.exposure == "reasoning", name
        assert dispatcher.openai_tools_for_names([name]) == [contract.native_tool]


def test_every_reasoning_tool_owns_a_complete_local_contract() -> None:
    dispatcher = MathToolDispatcher()

    for name, spec in dispatcher.registry.items():
        if spec.exposure != "reasoning":
            continue

        contract = function_tool_contract(spec.func)
        signature = inspect.signature(spec.func)
        expected_parameters = {
            parameter_name
            for parameter_name, parameter in signature.parameters.items()
            if parameter.kind
            not in {inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD}
        }

        assert contract.complete, name
        assert contract.description and contract.description.isascii(), name
        assert contract.returns and contract.returns.isascii(), name
        assert set(contract.parameters) == expected_parameters, name
        native_function = dispatcher.openai_tools_for_names([name])[0]["function"]
        assert native_function["description"].startswith(contract.description), name
        for parameter_name, description in contract.parameters.items():
            assert description and description.isascii(), f"{name}.{parameter_name}"
            native_description = native_function["parameters"]["properties"][parameter_name][
                "description"
            ]
            assert native_description == description, f"{name}.{parameter_name}"


def _assert_json_schema(schema: dict, location: str) -> None:
    assert isinstance(schema, dict), location
    if "anyOf" in schema:
        assert len(schema["anyOf"]) >= 2, location
        for index, option in enumerate(schema["anyOf"]):
            _assert_json_schema(option, f"{location}.anyOf[{index}]")
        return

    assert schema.get("type") in JSON_TYPES, location
    if schema["type"] == "array":
        assert isinstance(schema.get("items"), dict), location
        _assert_json_schema(schema["items"], f"{location}.items")
    if schema["type"] == "object" and isinstance(schema.get("additionalProperties"), dict):
        _assert_json_schema(schema["additionalProperties"], f"{location}.additionalProperties")


def test_every_reasoning_tool_has_complete_english_native_schema() -> None:
    dispatcher = MathToolDispatcher()

    for name, spec in dispatcher.registry.items():
        if spec.exposure != "reasoning":
            continue

        function = dispatcher.openai_tools_for_names([name])[0]["function"]
        description = function["description"]
        assert description
        assert description.isascii(), name

        parameters = function["parameters"]
        assert parameters["type"] == "object"
        assert parameters["additionalProperties"] is False
        for parameter_name, schema in parameters["properties"].items():
            assert schema.get("description"), f"{name}.{parameter_name}"
            assert schema["description"].isascii(), f"{name}.{parameter_name}"
            schema_without_description = {
                key: value for key, value in schema.items() if key != "description"
            }
            _assert_json_schema(schema_without_description, f"{name}.{parameter_name}")

        signature = inspect.signature(spec.func)
        expected_required = {
            parameter_name
            for parameter_name, parameter in signature.parameters.items()
            if parameter.default is inspect._empty
            and parameter.kind
            not in {inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD}
        }
        assert set(parameters["required"]) == expected_required, name


def test_representative_collection_schemas_are_not_strings() -> None:
    dispatcher = MathToolDispatcher()

    counts = dispatcher.openai_tools_for_names(["inclusion_exclusion_counts"])[0]
    counts_schema = counts["function"]["parameters"]["properties"]["counts"]
    assert counts_schema == {
        "type": "array",
        "items": {"type": "integer"},
        "description": counts_schema["description"],
    }

    determinant = dispatcher.openai_tools_for_names(["determinant"])[0]
    matrix_schema = determinant["function"]["parameters"]["properties"]["a"]
    assert matrix_schema["type"] == "array"
    assert matrix_schema["items"]["type"] == "array"
    assert "[[1, 2], [3, 4]]" in matrix_schema["description"]
    assert "Never flatten" in matrix_schema["description"]

    substitution = dispatcher.openai_tools_for_names(["direct_substitution"])[0]
    substitutions_schema = substitution["function"]["parameters"]["properties"]["substitutions"]
    assert substitutions_schema["type"] == "object"
    assert "anyOf" in substitutions_schema["additionalProperties"]

    relation = dispatcher.openai_tools_for_names(["relation_properties"])[0]
    relation_schema = relation["function"]["parameters"]["properties"]["relation"]
    assert relation_schema["type"] == "array"
    assert relation_schema["items"]["type"] == "array"
    assert relation_schema["items"]["minItems"] == 2
    assert relation_schema["items"]["maxItems"] == 2

    integral = dispatcher.openai_tools_for_names(["multiple_integral"])[0]
    bounds_schema = integral["function"]["parameters"]["properties"]["bounds"]
    assert bounds_schema["items"]["type"] == "array"
    assert bounds_schema["items"]["minItems"] == 3
    assert bounds_schema["items"]["maxItems"] == 3


def test_native_string_functions_execute_in_numerical_tools() -> None:
    dispatcher = MathToolDispatcher(timeout=10.0)

    newton = dispatcher.execute(
        {
            "request_id": "newton_test",
            "tool_name": "newton_iteration",
            "arguments": {
                "function": "x**2 - 2",
                "derivative": "2*x",
                "x0": 1.0,
            },
        },
        active_tools=["newton_iteration"],
    )
    assert newton.status == "success"
    assert newton.result["converged"] is True
    assert abs(newton.result["root"] - 2**0.5) < 1e-8

    euler = dispatcher.execute(
        {
            "request_id": "euler_test",
            "tool_name": "euler_method",
            "arguments": {
                "function": "x + y",
                "x0": 0.0,
                "y0": 1.0,
                "h": 0.1,
                "steps": 2,
            },
        },
        active_tools=["euler_method"],
    )
    assert euler.status == "success"
    assert len(euler.result) == 3


def test_native_array_replacements_for_variadic_tools() -> None:
    dispatcher = MathToolDispatcher()

    gcd_result = dispatcher.execute(
        {
            "request_id": "gcd_test",
            "tool_name": "gcd_lcm",
            "arguments": {"numbers": [12, 18, 30]},
        },
        active_tools=["gcd_lcm"],
    )
    assert gcd_result.status == "success"
    assert gcd_result.result == {"gcd": 6, "lcm": 180}

    union_result = dispatcher.execute(
        {
            "request_id": "union_test",
            "tool_name": "set_union",
            "arguments": {"sets": [[1, 2], [2, 3]]},
        },
        active_tools=["set_union"],
    )
    assert union_result.status == "success"
    assert union_result.result == [1, 2, 3]


def test_local_helper_native_schema_describes_all_required_inputs() -> None:
    class _Client:
        def chat(self, **kwargs):  # pragma: no cover - schema-only fake
            raise AssertionError("the helper must not be called by this test")

    helper = LocalGoalLLM(_Client())
    dispatcher = MathToolDispatcher(helper_llm=helper)
    tool = dispatcher.openai_tools_for_names(["solve_local_goal"])[0]["function"]

    assert "Main LLM remains the Controller" in tool["description"]
    assert "subordinate Helper LLM" in tool["description"]
    assert "private solve_code_agent" in tool["description"]
    assert "Candidate Artifact" in tool["description"]
    assert tool["parameters"]["required"] == [
        "local_goal",
        "context",
        "expected_output",
    ]
    assert tool["parameters"]["additionalProperties"] is False
    for name in tool["parameters"]["required"]:
        parameter = tool["parameters"]["properties"][name]
        assert parameter["type"] == "string"
        assert len(parameter["description"]) >= 80
        assert parameter["description"].isascii()


def test_local_helper_prompt_is_generic_and_keeps_role_boundaries() -> None:
    assert "Main LLM is the Controller" in LOCAL_HELPER_PROMPT
    assert "private context" in LOCAL_HELPER_PROMPT
    assert "Candidate Artifact" in LOCAL_HELPER_PROMPT
    assert "complete original problem" in LOCAL_HELPER_PROMPT
    assert "coin-process" not in LOCAL_HELPER_PROMPT
    assert "Phi(C)" not in LOCAL_HELPER_PROMPT


def test_code_agent_schema_exposes_the_code_intent_contract() -> None:
    code_agent = SimpleNamespace(solve_code_agent=lambda **kwargs: kwargs)
    dispatcher = MathToolDispatcher(code_agent_llm=code_agent)
    tool = dispatcher.openai_tools_for_names(["solve_code_agent"])[0]["function"]

    assert "validated Code Intent" in tool["description"]
    assert "Harness returns an assembled result" in tool["description"]
    assert "graph paths/connectivity/matching/flow/coloring" in tool["description"]
    assert "These examples are not exhaustive" in tool["description"]
    assert tool["parameters"]["required"] == [
        "local_goal",
        "context",
        "expected_output",
    ]
    assert tool["parameters"]["additionalProperties"] is False


def test_helper_offers_code_agent_for_bounded_discrete_algorithm_tasks() -> None:
    class _Client:
        def __init__(self) -> None:
            self.tool_names: list[list[str]] = []

        def chat(self, **kwargs):
            self.tool_names.append(
                [tool["function"]["name"] for tool in kwargs.get("tools", [])]
            )
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content="",
                            tool_calls=[
                                SimpleNamespace(
                                    id="matching_result",
                                    type="function",
                                    function=SimpleNamespace(
                                        name="submit_local_result",
                                        arguments=(
                                            '{"result":"A finite witness was computed.",'
                                            '"status":"success"}'
                                        ),
                                    ),
                                )
                            ],
                        ),
                        finish_reason="tool_calls",
                    )
                ],
                usage=None,
            )

    client = _Client()
    helper = LocalGoalLLM(
        client,
        code_agent_llm=SimpleNamespace(solve_code_agent=lambda **kwargs: kwargs),
    )

    helper.solve_local_goal(
        local_goal="Find a maximum matching in the supplied finite bipartite graph.",
        context="The complete vertex and edge lists are supplied.",
        expected_output="An explicit matching and its exact size.",
    )

    assert client.tool_names == [["solve_code_agent", "submit_local_result"]]


def test_model_assisted_tool_uses_its_own_timeout_contract() -> None:
    class _Helper:
        def solve_local_goal(self, local_goal, context, expected_output):
            return {
                "status": "success",
                "result": f"{local_goal}|{context}|{expected_output}",
            }

    dispatcher = MathToolDispatcher(
        timeout=0.000001,
        helper_llm=_Helper(),
        helper_timeout=30.0,
    )
    result = dispatcher.execute(
        {
            "request_id": "helper_timeout_contract",
            "tool_name": "solve_local_goal",
            "arguments": {
                "local_goal": "compute one value",
                "context": "given data",
                "expected_output": "exact integer",
            },
        },
        active_tools=["solve_local_goal"],
    )

    assert result.status == "llm_returned"
    assert result.result["status"] == "success"


def test_helper_only_route_disables_all_deterministic_math_tools() -> None:
    class _Client:
        def chat(self, **kwargs):  # pragma: no cover - catalog-only fake
            raise AssertionError("the helper must not be called by this test")

    dispatcher = MathToolDispatcher(helper_llm=LocalGoalLLM(_Client()))
    agent = SimpleNamespace(
        config=SimpleNamespace(helper_only=True),
        tool_dispatcher=dispatcher,
    )
    route = RouteDecision(
        subject="linear_algebra",
        subfield="eigen_diagonalization",
        tools=["determinant", "matrix_eigenvalues"],
    )

    assert select_active_tools(agent, route) == ["solve_local_goal"]


def test_math_tools_disabled_route_keeps_only_model_assisted_tools() -> None:
    helper = SimpleNamespace(solve_local_goal=lambda **kwargs: kwargs)
    code_agent = SimpleNamespace(solve_code_agent=lambda **kwargs: kwargs)
    dispatcher = MathToolDispatcher(helper_llm=helper, code_agent_llm=code_agent)
    agent = SimpleNamespace(
        config=SimpleNamespace(enable_math_tools=False, code_helper_only=False, helper_only=False),
        tool_dispatcher=dispatcher,
    )
    route = RouteDecision(subject="discrete_math", subfield="combinatorics", tools=["combination_count"])

    assert select_active_tools(agent, route) == ["solve_code_agent", "solve_local_goal"]


def test_fixed_initial_route_skips_domain_routing() -> None:
    agent = SimpleNamespace(
        tool_dispatcher=SimpleNamespace(
            has_available_tool=lambda name: name in {"solve_code_agent", "solve_local_goal"}
        )
    )
    route = build_fixed_initial_route(agent)
    assert route.subject == "general"
    assert route.subfield == "general"
    assert route.tools == ["solve_code_agent", "solve_local_goal"]


def test_dispatcher_rejects_arguments_that_violate_native_schema() -> None:
    dispatcher = MathToolDispatcher()

    wrong_collection = dispatcher.execute(
        {
            "request_id": "bad_gcd",
            "tool_name": "gcd_lcm",
            "arguments": {"numbers": "12, 18"},
        },
        active_tools=["gcd_lcm"],
    )
    assert wrong_collection.status == "failed"
    assert wrong_collection.error_type == "invalid_arguments"
    assert "arguments.numbers must be array" in wrong_collection.message

    odd_simpson = dispatcher.execute(
        {
            "request_id": "bad_simpson",
            "tool_name": "simpson_rule",
            "arguments": {"function": "x**2", "a": 0.0, "b": 1.0, "n": 3},
        },
        active_tools=["simpson_rule"],
    )
    assert odd_simpson.status == "failed"
    assert odd_simpson.error_type == "invalid_arguments"
    assert "multiple of 2" in odd_simpson.message


def test_control_tools_have_complete_english_native_schemas() -> None:
    tools = control_tool_schemas()
    assert {tool["function"]["name"] for tool in tools} == {
        "submit_answer",
        "submit_step_result",
        "request_reroute",
    }

    for tool in tools:
        function = tool["function"]
        assert function["description"].isascii()
        parameters = function["parameters"]
        assert parameters["type"] == "object"
        assert parameters["additionalProperties"] is False
        for name, schema in parameters["properties"].items():
            assert schema.get("description"), f"{function['name']}.{name}"
            assert schema["description"].isascii(), f"{function['name']}.{name}"
            _assert_json_schema(
                {key: value for key, value in schema.items() if key != "description"},
                f"{function['name']}.{name}",
            )

    submit_step = next(
        tool["function"]
        for tool in tools
        if tool["function"]["name"] == "submit_step_result"
    )
    assert "final planned Step" in submit_step["description"]
    assert "format and submit the final answer later" in submit_step["description"]
