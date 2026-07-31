"""Export subject-owned native-tool manifests from the current tool catalog.

This is a migration utility. Runtime code reads the resulting JSON files and
validates each entry against its bound Python callable.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
TOOLS_ROOT = ROOT / "math_agent" / "math_tools"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from math_agent.math_tools.tool_catalog import function_tool_contract, reasoning_formula_catalog
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher

SUBJECTS = {
    "abstract_algebra": ("抽象代数", "Abstract Algebra"),
    "advanced_algebra": ("高等代数", "Advanced Algebra"),
    "advanced_courses": ("非基础及进阶课程", "Non-Elementary and Advanced Courses"),
    "basic_common": ("基础公用工具", "Basic Common Tools"),
    "complex_analysis": ("复分析", "Complex Analysis"),
    "differential_geometry": ("微分几何", "Differential Geometry"),
    "discrete_mathematics": ("离散数学", "Discrete Mathematics"),
    "functional_analysis": ("泛函分析", "Functional Analysis"),
    "linear_regression": ("线性回归", "Linear Regression"),
    "mathematical_analysis": ("数学分析", "Mathematical Analysis"),
    "measure_integration": ("测度积分", "Measure Theory and Integration"),
    "numerical_analysis": ("数值分析", "Numerical Analysis"),
    "operations_research": ("运筹学", "Operations Research"),
    "ordinary_differential_equations": ("常微分方程", "Ordinary Differential Equations"),
    "partial_differential_equations": ("偏微分方程", "Partial Differential Equations"),
    "probability_theory": ("概率论", "Probability Theory"),
    "statistical_inference": ("统计推断", "Statistical Inference"),
    "stochastic_processes": ("随机过程", "Stochastic Processes"),
    "topology": ("拓扑学", "Topology"),
}


def _default_conditions(native_tool: dict) -> list[str]:
    function = native_tool["function"]
    required = function["parameters"].get("required", [])
    conditions = [
        "All supplied arguments must satisfy the declared JSON Schema and parameter descriptions."
    ]
    if required:
        conditions.append(f"Required arguments: {', '.join(required)}.")
    return conditions


def main() -> None:
    catalog = reasoning_formula_catalog()
    dispatcher = MathToolDispatcher()
    grouped: dict[str, list[tuple[str, object]]] = {subject: [] for subject in SUBJECTS}

    for name, spec in catalog.items():
        subject = spec.module.split(".")[2]
        grouped[subject].append((name, spec))

    for subject, (name_zh, name_en) in SUBJECTS.items():
        tools = []
        contracts = {}
        for name, spec in sorted(grouped[subject], key=lambda item: item[0]):
            native_tool = dispatcher.openai_tools_for_names([name])[0]
            local_contract = function_tool_contract(spec.func)
            conditions = _default_conditions(native_tool)
            base_description = native_tool["function"]["description"].split(
                " Conditions:", 1
            )[0].rstrip()
            native_tool["function"]["description"] = (
                f"{base_description} Conditions: {' '.join(conditions)}"
            )
            tools.append(native_tool)
            contracts[name] = {
                "binding": {
                    "module": spec.module,
                    "callable": spec.function_name,
                },
                "exposure": "reasoning",
                "conditions": conditions,
                "returns": {
                    "type": spec.output_type,
                    "description": local_contract.returns,
                },
            }

        payload = {
            "schema_version": "1.0",
            "subject": {
                "key": subject,
                "name_zh": name_zh,
                "name_en": name_en,
            },
            "tools": tools,
            "contracts": contracts,
        }
        destination = TOOLS_ROOT / subject / "tools.json"
        destination.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"{subject}: {len(tools)}")


if __name__ == "__main__":
    main()
