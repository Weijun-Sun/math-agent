"""Load and validate subject-owned native-tool JSON manifests."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from functools import lru_cache
import importlib
import inspect
import json
from pathlib import Path
import re
from typing import Any, Mapping


TOOLS_ROOT = Path(__file__).resolve().parent
SUBJECT_PACKAGES = (
    "abstract_algebra",
    "advanced_algebra",
    "advanced_courses",
    "basic_common",
    "complex_analysis",
    "differential_geometry",
    "discrete_mathematics",
    "functional_analysis",
    "linear_regression",
    "mathematical_analysis",
    "measure_integration",
    "numerical_analysis",
    "operations_research",
    "ordinary_differential_equations",
    "partial_differential_equations",
    "probability_theory",
    "statistical_inference",
    "stochastic_processes",
    "topology",
)
TOOL_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


@dataclass(frozen=True)
class ManifestToolContract:
    name: str
    subject: str
    native_tool: dict[str, Any]
    module: str
    callable_name: str
    exposure: str
    conditions: tuple[str, ...]
    return_type: str
    return_description: str

    @property
    def qualified_name(self) -> str:
        return f"{self.module}.{self.callable_name}"


class ToolManifestError(ValueError):
    """Raised when a subject tool manifest violates its Python contract."""


@lru_cache(maxsize=1)
def load_tool_manifests() -> dict[str, ManifestToolContract]:
    contracts: dict[str, ManifestToolContract] = {}
    qualified_names: set[str] = set()
    for subject in SUBJECT_PACKAGES:
        path = TOOLS_ROOT / subject / "tools.json"
        payload = _read_manifest(path)
        _validate_subject_header(payload, subject, path)
        tools = payload.get("tools")
        raw_contracts = payload.get("contracts")
        if not isinstance(tools, list) or not isinstance(raw_contracts, dict):
            raise ToolManifestError(f"{path}: tools must be an array and contracts must be an object")

        tool_names: set[str] = set()
        for native_tool in tools:
            name = _validate_native_tool(native_tool, path)
            if name in tool_names or name in contracts:
                raise ToolManifestError(f"{path}: duplicate tool name {name!r}")
            tool_names.add(name)
            raw_contract = raw_contracts.get(name)
            contract = _validate_contract(subject, name, native_tool, raw_contract, path)
            if contract.qualified_name in qualified_names:
                raise ToolManifestError(
                    f"{path}: Python callable {contract.qualified_name!r} is bound more than once"
                )
            qualified_names.add(contract.qualified_name)
            contracts[name] = contract

        extra_contracts = sorted(set(raw_contracts).difference(tool_names))
        if extra_contracts:
            raise ToolManifestError(f"{path}: contracts without native tools: {extra_contracts}")
    return contracts


def native_tool_for(name: str) -> dict[str, Any] | None:
    contract = load_tool_manifests().get(str(name))
    return deepcopy(contract.native_tool) if contract is not None else None


def manifest_contract_for_tool(name: str) -> ManifestToolContract | None:
    return load_tool_manifests().get(str(name))


def manifest_contract_for_binding(
    module: str,
    callable_name: str,
) -> ManifestToolContract | None:
    qualified_name = f"{module}.{callable_name}"
    for contract in load_tool_manifests().values():
        if contract.qualified_name == qualified_name:
            return contract
    return None


def validate_registry_bindings(registry: Mapping[str, Any]) -> None:
    manifests = load_tool_manifests()
    for name, contract in manifests.items():
        spec = registry.get(name)
        if spec is None:
            raise ToolManifestError(f"Manifest tool {name!r} is absent from the dispatcher registry")
        actual = f"{spec.func.__module__}.{spec.func.__name__}"
        if actual != contract.qualified_name:
            raise ToolManifestError(
                f"Manifest tool {name!r} binds {contract.qualified_name!r}, "
                f"but the dispatcher binds {actual!r}"
            )

    missing = sorted(
        name
        for name, spec in registry.items()
        if getattr(spec, "exposure", "") == "reasoning"
        and name not in {"solve_local_goal", "solve_code_agent", "plan_solution_steps"}
        and name not in manifests
    )
    if missing:
        raise ToolManifestError(f"Reasoning tools missing from subject manifests: {missing}")


def _read_manifest(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ToolManifestError(f"Missing subject tool manifest: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ToolManifestError(f"Cannot read {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ToolManifestError(f"{path}: manifest root must be an object")
    return payload


def _validate_subject_header(payload: dict[str, Any], subject: str, path: Path) -> None:
    if payload.get("schema_version") != "1.0":
        raise ToolManifestError(f"{path}: schema_version must be '1.0'")
    subject_data = payload.get("subject")
    if not isinstance(subject_data, dict) or subject_data.get("key") != subject:
        raise ToolManifestError(f"{path}: subject.key must equal {subject!r}")
    for key in ("name_zh", "name_en"):
        if not isinstance(subject_data.get(key), str) or not subject_data[key].strip():
            raise ToolManifestError(f"{path}: subject.{key} must be a non-empty string")


def _validate_native_tool(native_tool: Any, path: Path) -> str:
    if not isinstance(native_tool, dict) or set(native_tool) != {"type", "function"}:
        raise ToolManifestError(f"{path}: each tools item must contain only type and function")
    if native_tool.get("type") != "function":
        raise ToolManifestError(f"{path}: native tool type must be 'function'")
    function = native_tool.get("function")
    if not isinstance(function, dict) or set(function) != {"name", "description", "parameters"}:
        raise ToolManifestError(
            f"{path}: function must contain exactly name, description, and parameters"
        )
    name = function.get("name")
    description = function.get("description")
    if not isinstance(name, str) or not TOOL_NAME_PATTERN.fullmatch(name):
        raise ToolManifestError(f"{path}: invalid native tool name {name!r}")
    if not isinstance(description, str) or not description.strip() or not description.isascii():
        raise ToolManifestError(f"{path}: {name}.description must be non-empty English ASCII text")
    if "Conditions:" not in description or "Returns:" not in description:
        raise ToolManifestError(
            f"{path}: {name}.description must include Conditions and Returns descriptions"
        )
    _validate_parameters(name, function.get("parameters"), path)
    return name


def _validate_parameters(name: str, parameters: Any, path: Path) -> None:
    if not isinstance(parameters, dict) or parameters.get("type") != "object":
        raise ToolManifestError(f"{path}: {name}.parameters must be an object JSON Schema")
    if parameters.get("additionalProperties") is not False:
        raise ToolManifestError(f"{path}: {name}.parameters.additionalProperties must be false")
    properties = parameters.get("properties")
    required = parameters.get("required")
    if not isinstance(properties, dict) or not isinstance(required, list):
        raise ToolManifestError(f"{path}: {name}.properties and required have invalid types")
    if len(required) != len(set(required)) or not set(required).issubset(properties):
        raise ToolManifestError(f"{path}: {name}.required must contain unique property names")
    for parameter_name, schema in properties.items():
        if not isinstance(schema, dict):
            raise ToolManifestError(f"{path}: {name}.{parameter_name} schema must be an object")
        description = schema.get("description")
        if not isinstance(description, str) or not description.strip() or not description.isascii():
            raise ToolManifestError(
                f"{path}: {name}.{parameter_name}.description must be non-empty English ASCII text"
            )


def _validate_contract(
    subject: str,
    name: str,
    native_tool: dict[str, Any],
    raw_contract: Any,
    path: Path,
) -> ManifestToolContract:
    if not isinstance(raw_contract, dict):
        raise ToolManifestError(f"{path}: missing contract for {name!r}")
    binding = raw_contract.get("binding")
    if not isinstance(binding, dict):
        raise ToolManifestError(f"{path}: {name}.binding must be an object")
    module_name = binding.get("module")
    callable_name = binding.get("callable")
    expected_prefix = f"math_agent.math_tools.{subject}."
    if not isinstance(module_name, str) or not module_name.startswith(expected_prefix):
        raise ToolManifestError(f"{path}: {name}.binding.module must start with {expected_prefix!r}")
    if not isinstance(callable_name, str) or not callable_name:
        raise ToolManifestError(f"{path}: {name}.binding.callable must be a non-empty string")

    conditions = raw_contract.get("conditions")
    if not isinstance(conditions, list) or not conditions or not all(
        isinstance(item, str) and item.strip() and item.isascii() for item in conditions
    ):
        raise ToolManifestError(f"{path}: {name}.conditions must contain English descriptions")
    returns = raw_contract.get("returns")
    if not isinstance(returns, dict):
        raise ToolManifestError(f"{path}: {name}.returns must be an object")
    return_type = returns.get("type")
    return_description = returns.get("description")
    if not isinstance(return_type, str) or not return_type.strip():
        raise ToolManifestError(f"{path}: {name}.returns.type must be a non-empty string")
    if not isinstance(return_description, str) or not return_description.strip() or not return_description.isascii():
        raise ToolManifestError(f"{path}: {name}.returns.description must be English text")
    if raw_contract.get("exposure") != "reasoning":
        raise ToolManifestError(f"{path}: {name}.exposure must be 'reasoning'")
    function_description = native_tool["function"]["description"]
    missing_conditions = [item for item in conditions if item not in function_description]
    if missing_conditions:
        raise ToolManifestError(
            f"{path}: {name}.function.description omits contract conditions {missing_conditions}"
        )

    try:
        module = importlib.import_module(module_name)
        func = getattr(module, callable_name)
    except (ImportError, AttributeError) as exc:
        raise ToolManifestError(f"{path}: cannot resolve {module_name}.{callable_name}") from exc
    if not callable(func):
        raise ToolManifestError(f"{path}: binding for {name!r} is not callable")
    _validate_signature(name, func, native_tool["function"]["parameters"], path)

    return ManifestToolContract(
        name=name,
        subject=subject,
        native_tool=deepcopy(native_tool),
        module=module_name,
        callable_name=callable_name,
        exposure="reasoning",
        conditions=tuple(conditions),
        return_type=return_type,
        return_description=return_description,
    )


def _validate_signature(name: str, func: Any, parameters: dict[str, Any], path: Path) -> None:
    signature = inspect.signature(func)
    python_parameters = {
        parameter_name: parameter
        for parameter_name, parameter in signature.parameters.items()
        if parameter.kind not in {inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD}
    }
    schema_parameters = parameters["properties"]
    if set(python_parameters) != set(schema_parameters):
        raise ToolManifestError(
            f"{path}: {name} parameters differ from Python signature; "
            f"JSON={sorted(schema_parameters)}, Python={sorted(python_parameters)}"
        )
    expected_required = {
        parameter_name
        for parameter_name, parameter in python_parameters.items()
        if parameter.default is inspect._empty
    }
    if set(parameters["required"]) != expected_required:
        raise ToolManifestError(
            f"{path}: {name}.required differs from Python signature; "
            f"JSON={sorted(parameters['required'])}, Python={sorted(expected_required)}"
        )


__all__ = [
    "ManifestToolContract",
    "SUBJECT_PACKAGES",
    "ToolManifestError",
    "load_tool_manifests",
    "manifest_contract_for_binding",
    "manifest_contract_for_tool",
    "native_tool_for",
    "validate_registry_bindings",
]
