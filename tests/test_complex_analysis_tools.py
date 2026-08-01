from __future__ import annotations

from math_agent.math_tools.complex_analysis.complex_tools import (
    cauchy_riemann_check,
    complex_argument,
    complex_conjugate,
    complex_modulus,
    mobius_transform,
    residue_at,
)
from math_agent.math_tools.complex_analysis.rule_tools import rule_simple_residue
from math_agent.math_tools.tool_manifests import load_tool_manifests
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher


def _execute(dispatcher: MathToolDispatcher, name: str, arguments: dict):
    return dispatcher.execute(
        {"request_id": f"complex_analysis_{name}", "tool_name": name, "arguments": arguments},
        active_tools=[name],
    )


def test_complex_analysis_manifest_has_specific_contracts() -> None:
    contracts = {
        name: contract
        for name, contract in load_tool_manifests().items()
        if contract.subject == "complex_analysis"
    }
    assert set(contracts) == {
        "complex_modulus",
        "complex_argument",
        "complex_conjugate",
        "cauchy_riemann_check",
        "residue_at",
        "mobius_transform",
        "rule_simple_residue",
    }
    for contract in contracts.values():
        function = contract.native_tool["function"]
        assert function["description"].isascii()
        assert "Returns:" in function["description"]
        assert "Conditions:" in function["description"]
        assert contract.conditions
        assert contract.return_description


def test_complex_analysis_symbolic_tools_return_expected_results() -> None:
    assert complex_modulus("3+4*I") == "5"
    assert complex_argument("-1") == "pi"
    assert complex_conjugate("2-5*I") == "2 + 5*I"
    assert residue_at("1/((z-2)*(z-3)**2)", "2") == "1"
    assert mobius_transform("1+2*I", 1, 2, 3, 4) == "(3 + 2*I)*(7 - 6*I)/85"


def test_cauchy_riemann_check_reports_residuals_and_rejects_bad_variables() -> None:
    analytic = cauchy_riemann_check("x**2-y**2", "2*x*y")
    assert analytic == {
        "satisfied": True,
        "u_x_minus_v_y": "0",
        "u_y_plus_v_x": "0",
    }

    non_analytic = cauchy_riemann_check("x**2+y**2", "2*x*y")
    assert non_analytic["satisfied"] is False
    assert non_analytic["u_y_plus_v_x"] == "4*y"
    assert cauchy_riemann_check("x", "y", ("x",)) is None


def test_complex_analysis_rule_adapter_requires_supported_single_residue_format() -> None:
    result = rule_simple_residue(
        "Find the residue of f(z)=$\\frac{1}{(z-2)(z-3)^2}$ at z=2."
    )
    assert result is not None
    assert result["final_answer"] == "1"
    plain_text_result = rule_simple_residue(
        "Find the residue of f(z) = 1/((z-2)*(z-3)^2) at z=2."
    )
    assert plain_text_result is not None
    assert plain_text_result["final_answer"] == "1"
    assert rule_simple_residue("Solve this multi-part problem.") is None


def test_complex_analysis_dispatcher_uses_manifest_schema_and_bindings() -> None:
    dispatcher = MathToolDispatcher(timeout=10)
    result = _execute(dispatcher, "cauchy_riemann_check", {
        "u_expr": "x**2-y**2",
        "v_expr": "2*x*y",
    })
    assert result.status == "success"
    assert result.result["satisfied"] is True

    invalid = _execute(dispatcher, "cauchy_riemann_check", {
        "u_expr": "x",
        "v_expr": "y",
        "variables": ["x"],
    })
    assert invalid.status == "failed"
    assert invalid.error_type == "invalid_arguments"
