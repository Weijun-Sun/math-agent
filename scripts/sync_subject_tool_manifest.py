"""Synchronize one subject manifest from function-owned tool contracts."""

from __future__ import annotations

import argparse
import importlib
import inspect
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from math_agent.math_tools.tool_catalog import function_tool_contract


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("subject", help="Subject package name under math_agent/math_tools")
    return parser.parse_args()


def main() -> None:
    subject = _parse_args().subject
    path = ROOT / "math_agent" / "math_tools" / subject / "tools.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    contracts = payload["contracts"]

    for native_tool in payload["tools"]:
        function = native_tool["function"]
        name = function["name"]
        manifest_contract = contracts[name]
        binding = manifest_contract["binding"]
        module = importlib.import_module(binding["module"])
        callable_name = binding["callable"]
        func = getattr(module, callable_name)
        local_contract = function_tool_contract(func)
        condition = getattr(module, "TOOL_CONDITIONS", {}).get(callable_name)
        if not condition:
            raise ValueError(f"Missing TOOL_CONDITIONS entry for {binding}")

        signature = inspect.signature(func)
        properties = function["parameters"]["properties"]
        for parameter_name in list(properties):
            if parameter_name not in signature.parameters:
                del properties[parameter_name]
        for parameter_name in signature.parameters:
            if parameter_name not in properties:
                raise ValueError(f"Missing JSON Schema for {name}.{parameter_name}")
            properties[parameter_name]["description"] = local_contract.parameters[
                parameter_name
            ]

        function["parameters"]["required"] = [
            parameter_name
            for parameter_name, parameter in signature.parameters.items()
            if parameter.default is inspect._empty
        ]
        function["description"] = (
            f"{local_contract.description} Returns: {local_contract.returns} "
            f"Conditions: {condition}"
        )
        manifest_contract["conditions"] = [condition]
        manifest_contract["returns"]["description"] = local_contract.returns

    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Synchronized {len(payload['tools'])} tools in {path}")


if __name__ == "__main__":
    main()
