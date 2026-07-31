from __future__ import annotations

from math_agent.math_tools.abstract_algebra.number_theory_tools import (
    gcd_lcm,
    modular_inverse,
    prime_factorization,
    solve_linear_congruence,
)
from math_agent.math_tools.abstract_algebra.rule_tools import (
    rule_cyclic_group_generator_count,
    rule_finite_field_generator_count,
    rule_number_theory_arithmetic,
    rule_zn_unit_count,
)
from math_agent.math_tools.tool_manifests import load_tool_manifests
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher


ABSTRACT_ALGEBRA_TOOL_NAMES = {
    "gcd_lcm",
    "modular_inverse",
    "prime_factorization",
    "rule_cyclic_group_generator_count",
    "rule_finite_field_generator_count",
    "rule_number_theory_arithmetic",
    "rule_zn_unit_count",
    "solve_linear_congruence",
}


def test_abstract_algebra_manifest_has_specific_contracts() -> None:
    contracts = {
        name: contract
        for name, contract in load_tool_manifests().items()
        if contract.subject == "abstract_algebra"
    }
    assert set(contracts) == ABSTRACT_ALGEBRA_TOOL_NAMES

    forbidden_phrases = {
        "fields described above",
        "operation is not applicable",
        "All supplied arguments must satisfy",
    }
    for name, contract in contracts.items():
        function = contract.native_tool["function"]
        combined = " ".join(
            [
                function["description"],
                contract.return_description,
                *contract.conditions,
                *(
                    schema["description"]
                    for schema in function["parameters"]["properties"].values()
                ),
            ]
        )
        assert not any(phrase in combined for phrase in forbidden_phrases), name

    inverse_schema = contracts["modular_inverse"].native_tool["function"]["parameters"]
    assert inverse_schema["properties"]["modulus"]["minimum"] == 2
    congruence_schema = contracts["solve_linear_congruence"].native_tool["function"]["parameters"]
    assert congruence_schema["properties"]["modulus"]["minimum"] == 1
    expected_rule_parameters = {
        "rule_number_theory_arithmetic": {"problem"},
        "rule_finite_field_generator_count": {"base_field_order", "extension_field_order"},
        "rule_cyclic_group_generator_count": {"order"},
        "rule_zn_unit_count": {"modulus"},
    }
    for rule_name, expected_parameters in expected_rule_parameters.items():
        properties = contracts[rule_name].native_tool["function"]["parameters"]["properties"]
        assert set(properties) == expected_parameters


def test_integer_arithmetic_tools_match_documented_boundaries() -> None:
    assert gcd_lcm([-6, 0, 9]) == {"gcd": 3, "lcm": 0}
    assert prime_factorization(-12) == {-1: 1, 2: 2, 3: 1}
    assert prime_factorization(1) is None
    assert modular_inverse(3, 7) == 5
    assert modular_inverse(2, 4) is None

    assert solve_linear_congruence(2, 4, 6) == [2, 5]
    assert solve_linear_congruence(2, 3, 6) == []
    assert solve_linear_congruence(0, 0, 5) == [0, 1, 2, 3, 4]
    assert solve_linear_congruence(3, 1, 1) == [0]
    assert solve_linear_congruence(3, 1, 0) == []


def test_abstract_algebra_rule_adapters_parse_documented_forms() -> None:
    arithmetic = rule_number_theory_arithmetic("gcd(84, 30)")
    assert arithmetic is not None
    assert arithmetic["final_answer"] == "6"

    finite_field = rule_finite_field_generator_count(2, 8)
    assert finite_field is not None
    assert finite_field["final_answer"] == "6"

    cyclic_group = rule_cyclic_group_generator_count(12)
    assert cyclic_group is not None
    assert cyclic_group["final_answer"] == "4"

    units = rule_zn_unit_count(12)
    assert units is not None
    assert units["final_answer"] == "4"

    for result in (arithmetic, finite_field, cyclic_group, units):
        assert result["solution_summary"].isascii()
        assert result["learning_hint"].isascii()


def test_dispatcher_enforces_abstract_algebra_json_constraints() -> None:
    dispatcher = MathToolDispatcher()

    invalid_modulus = dispatcher.execute(
        {
            "request_id": "invalid_modulus",
            "tool_name": "modular_inverse",
            "arguments": {"a": 3, "modulus": 1},
        },
        active_tools=["modular_inverse"],
    )
    assert invalid_modulus.status == "failed"
    assert invalid_modulus.error_type == "invalid_arguments"

    invalid_factorization = dispatcher.execute(
        {
            "request_id": "invalid_factorization",
            "tool_name": "prime_factorization",
            "arguments": {"number": 1},
        },
        active_tools=["prime_factorization"],
    )
    assert invalid_factorization.status == "failed"
    assert invalid_factorization.error_type == "tool_failed_or_timed_out"
