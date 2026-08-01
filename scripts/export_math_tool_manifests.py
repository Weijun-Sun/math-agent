"""Export subject-owned native-tool manifests from the current tool catalog.

This is a migration utility. Runtime code reads the resulting JSON files and
validates each entry against its bound Python callable.
"""

from __future__ import annotations

import json
import argparse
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
    properties = function["parameters"].get("properties", {})
    conditions = []
    if required:
        conditions.append(f"Required arguments: {', '.join(required)}.")
    constraints = []
    for name in required:
        description = _clean_description(
            str(properties.get(name, {}).get("description") or "").strip()
        )
        if description:
            constraints.append(f"{name}: {description}")
    if constraints:
        conditions.append("Input constraints: " + "; ".join(constraints) + ".")
    if not conditions:
        conditions.append(
            "Inputs must be parseable in the notation stated by the parameter descriptions."
        )
    return conditions


def _clean_description(text: str) -> str:
    replacements = (
        ("A JSON object mapping", "A mapping from"),
        ("a JSON object mapping", "a mapping from"),
        ("A JSON object", "A structured object"),
        ("a JSON object", "a structured object"),
        ("A JSON array", "An array"),
        ("a JSON array", "an array"),
        ("JSON array", "array"),
        ("JSON object", "structured object"),
        ("json_serializable", "structured_result"),
        ("The computed mathematical result", "The exact result"),
    )
    for old, new in replacements:
        text = text.replace(old, new)
    return " ".join(text.split())


def _return_type(description: str) -> str:
    lowered = description.lower()
    if (
        "boolean" in lowered
        or "true if" in lowered
        or "true when" in lowered
        or "true or false" in lowered
        or "false otherwise" in lowered
    ):
        return "boolean_or_none"
    if "structured object" in lowered or "structured result" in lowered or "fields" in lowered:
        return "structured_result_or_none"
    return "normalized_symbolic_string_or_none"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--subject", action="append", choices=sorted(SUBJECTS))
    args = parser.parse_args()

    catalog = reasoning_formula_catalog()
    dispatcher = MathToolDispatcher()
    selected = set(args.subject or SUBJECTS)
    grouped: dict[str, list[tuple[str, object]]] = {subject: [] for subject in selected}

    for name, spec in catalog.items():
        subject = spec.module.split(".")[2]
        if subject in grouped:
            grouped[subject].append((name, spec))

    for subject in selected:
        name_zh, name_en = SUBJECTS[subject]
        tools = []
        contracts = {}
        for name, spec in sorted(grouped[subject], key=lambda item: item[0]):
            native_tool = dispatcher.openai_tools_for_names([name])[0]
            local_contract = function_tool_contract(spec.func)
            existing = native_tool["function"]["description"]
            local_description = local_contract.description.strip()
            base_description = local_description if local_description.isascii() else existing.split(
                " Returns:", 1
            )[0].split(" Conditions:", 1)[0].rstrip()
            base_description = _clean_description(base_description)
            existing_return = existing.split(" Returns:", 1)[-1].split(
                " Domain:", 1
            )[0].split(" Conditions:", 1)[0].strip()
            return_description = _clean_description(
                local_contract.returns.strip() or existing_return
            )
            if not return_description:
                return_description = "The exact result of the requested operation, or None when inputs are invalid."
            for parameter_name, parameter_description in local_contract.parameters.items():
                property_schema = native_tool["function"]["parameters"].get("properties", {}).get(parameter_name)
                if isinstance(property_schema, dict) and parameter_description.isascii():
                    property_schema["description"] = _clean_description(parameter_description)
            conditions = _default_conditions(native_tool)
            native_tool["function"]["description"] = (
                f"{base_description} Trigger when the requested operation matches this function. "
                f"Do not use it for a different operation or when its stated input conditions fail. "
                f"Returns: {return_description} Conditions: {' '.join(conditions)}"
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
                    "type": _return_type(return_description),
                    "description": return_description,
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
