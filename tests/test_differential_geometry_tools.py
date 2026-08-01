from __future__ import annotations

from math_agent.math_tools.differential_geometry.geometry_tools import (
    curvature_parametric,
    line_integral_scalar,
    space_curve_arc_length,
    space_curve_curvature_torsion,
    space_curve_frenet_frame,
    surface_christoffel_symbols,
    surface_first_fundamental_form,
    surface_gauss_mean_curvature,
    surface_second_fundamental_form,
)
from math_agent.math_tools.tool_manifests import load_tool_manifests
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher
from math_agent.agent_algorithms.openai_math.nodes.execute import _progress_steps_from_results
from math_agent.agent_algorithms.openai_math.reasoning.progress_context import _compact_evidence


def _execute(dispatcher: MathToolDispatcher, name: str, arguments: dict):
    return dispatcher.execute(
        {"request_id": f"differential_geometry_{name}", "tool_name": name, "arguments": arguments},
        active_tools=[name],
    )


def test_differential_geometry_contracts_are_specific() -> None:
    contracts = {
        name: contract
        for name, contract in load_tool_manifests().items()
        if contract.subject == "differential_geometry"
    }
    expected = {
        "curvature_parametric",
        "line_integral_scalar",
        "space_curve_arc_length",
        "space_curve_curvature_torsion",
        "space_curve_frenet_frame",
        "surface_christoffel_symbols",
        "surface_first_fundamental_form",
        "surface_gauss_mean_curvature",
        "surface_second_fundamental_form",
    }
    assert set(contracts) == expected
    for contract in contracts.values():
        description = contract.native_tool["function"]["description"]
        assert description.isascii()
        assert "Returns:" in description
        assert "Conditions:" in description
        assert "All supplied arguments" not in description
        assert "computed fields described above" not in description
        assert contract.conditions
        assert contract.return_description


def test_curve_tools_return_documented_values() -> None:
    assert curvature_parametric("cos(t)", "sin(t)") == "1"
    assert line_integral_scalar("x**2+y**2", ["t", "t"], "t", 0, 1) == "2*sqrt(2)/3"
    assert space_curve_arc_length("t", "0", "0", "t", 0, 2) == "2"
    assert space_curve_curvature_torsion(
        "cos(t)", "sin(t)", "t", "t", 0
    ) == {"kappa": "1/2", "torsion": "1/2"}
    assert space_curve_frenet_frame("t", "t**2", "0", "t", 0) == {
        "T": "Matrix([[1], [0], [0]])",
        "N": "Matrix([[0], [1], [0]])",
        "B": "Matrix([[0], [0], [1]])",
    }


def test_surface_tools_return_documented_fields() -> None:
    plane = ("u", "v", "0")
    assert surface_first_fundamental_form(*plane) == {"E": "1", "F": "0", "G": "1"}
    assert surface_second_fundamental_form(*plane) == {"L": "0", "M": "0", "N": "0"}
    assert surface_gauss_mean_curvature(*plane) == {"K": "0", "H": "0"}
    assert surface_christoffel_symbols(*plane) == {}


def test_differential_geometry_dispatcher_executes_native_schema() -> None:
    dispatcher = MathToolDispatcher(timeout=20)
    result = _execute(dispatcher, "surface_first_fundamental_form", {
        "x_uv": "u",
        "y_uv": "v",
        "z_uv": "0",
    })
    assert result.status == "success"
    assert result.result == {"E": "1", "F": "0", "G": "1"}

    planar = _execute(dispatcher, "line_integral_scalar", {
        "field": "x",
        "parameterization": ["t"],
        "parameter": "t",
        "lower": 0,
        "upper": 1,
    })
    assert planar.status == "success"


def test_differential_geometry_results_remain_usable_in_next_context() -> None:
    dispatcher = MathToolDispatcher(timeout=20)
    result = _execute(dispatcher, "surface_first_fundamental_form", {
        "x_uv": "u",
        "y_uv": "v",
        "z_uv": "0",
    }).to_dict()

    progress = _progress_steps_from_results(
        [{"id": result["request_id"], "tool_name": result["tool_name"], "arguments": {}}],
        [result],
    )
    assert progress[0]["result"] == '{"E": "1", "F": "0", "G": "1"}'

    evidence = {
        result["request_id"]: {
            "tool_id": "tool_1",
            "source": {"name": result["tool_name"]},
            "status": result["status"],
            "verified": True,
            "result": result["result"],
        }
    }
    compact = _compact_evidence(evidence, verified=True)
    assert compact[0]["content"] == '{"E": "1", "F": "0", "G": "1"}'
