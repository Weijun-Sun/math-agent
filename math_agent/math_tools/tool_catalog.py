from __future__ import annotations

from dataclasses import dataclass, field
from collections import abc as collections_abc
import importlib
import inspect
import re
import types
from typing import Any, Callable, get_args, get_origin, get_type_hints

from .tool_manifests import manifest_contract_for_binding


MATH_TOOL_MODULES = (
    "math_agent.math_tools.basic_common.expression_tools",
    "math_agent.math_tools.basic_common.trig_exp_log_tools",
    "math_agent.math_tools.basic_common.equation_tools",
    "math_agent.math_tools.basic_common.rule_tools",
    "math_agent.math_tools.discrete_mathematics.discrete_tools",
    "math_agent.math_tools.discrete_mathematics.discovery_tools",
    "math_agent.math_tools.discrete_mathematics.rule_tools",
    "math_agent.math_tools.numerical_analysis.numeric_tools",
    "math_agent.math_tools.measure_integration.measure_tools",
    "math_agent.math_tools.differential_geometry.geometry_tools",
    "math_agent.math_tools.probability_theory.probability_tools",
    "math_agent.math_tools.abstract_algebra.number_theory_tools",
    "math_agent.math_tools.abstract_algebra.rule_tools",
    "math_agent.math_tools.complex_analysis.complex_tools",
    "math_agent.math_tools.complex_analysis.rule_tools",
    "math_agent.math_tools.ordinary_differential_equations.ode_tools",
    "math_agent.math_tools.statistical_inference.statistics_tools",
    "math_agent.math_tools.functional_analysis.functional_tools",
    "math_agent.math_tools.linear_regression.regression_tools",
    "math_agent.math_tools.advanced_algebra.linear_algebra_tools",
    "math_agent.math_tools.advanced_algebra.rule_tools",
    "math_agent.math_tools.mathematical_analysis.calculus_tools",
    "math_agent.math_tools.mathematical_analysis.fourier_tools",
    "math_agent.math_tools.mathematical_analysis.rule_tools",
    "math_agent.math_tools.sympy_tools",
    "math_agent.math_tools.basic_common.formatter",
    "math_agent.math_tools.basic_common.parser",
    "math_agent.math_tools.basic_common.runtime",
    "math_agent.math_tools.basic_common.sympy_backend",
    "math_agent.math_tools.basic_common.validator",
)


MODULE_PREFIXES = {
    "math_agent.math_tools.basic_common.expression_tools": "expression",
    "math_agent.math_tools.basic_common.trig_exp_log_tools": "trig",
    "math_agent.math_tools.basic_common.equation_tools": "equation",
    "math_agent.math_tools.basic_common.rule_tools": "common_rule",
    "math_agent.math_tools.discrete_mathematics.discrete_tools": "discrete",
    "math_agent.math_tools.discrete_mathematics.discovery_tools": "discovery",
    "math_agent.math_tools.discrete_mathematics.rule_tools": "discrete_rule",
    "math_agent.math_tools.numerical_analysis.numeric_tools": "numerical",
    "math_agent.math_tools.measure_integration.measure_tools": "measure",
    "math_agent.math_tools.differential_geometry.geometry_tools": "geometry",
    "math_agent.math_tools.probability_theory.probability_tools": "probability",
    "math_agent.math_tools.abstract_algebra.number_theory_tools": "abstract_algebra",
    "math_agent.math_tools.abstract_algebra.rule_tools": "abstract_algebra_rule",
    "math_agent.math_tools.complex_analysis.complex_tools": "complex",
    "math_agent.math_tools.complex_analysis.rule_tools": "complex_rule",
    "math_agent.math_tools.ordinary_differential_equations.ode_tools": "ode",
    "math_agent.math_tools.statistical_inference.statistics_tools": "statistics",
    "math_agent.math_tools.functional_analysis.functional_tools": "functional",
    "math_agent.math_tools.linear_regression.regression_tools": "regression",
    "math_agent.math_tools.advanced_algebra.linear_algebra_tools": "linear_algebra",
    "math_agent.math_tools.advanced_algebra.rule_tools": "linear_algebra_rule",
    "math_agent.math_tools.mathematical_analysis.calculus_tools": "calculus",
    "math_agent.math_tools.mathematical_analysis.fourier_tools": "fourier",
    "math_agent.math_tools.mathematical_analysis.rule_tools": "calculus_rule",
    "math_agent.math_tools.sympy_tools": "sympy_compat",
    "math_agent.math_tools.basic_common.formatter": "internal_formatter",
    "math_agent.math_tools.basic_common.parser": "internal_parser",
    "math_agent.math_tools.basic_common.runtime": "internal_runtime",
    "math_agent.math_tools.basic_common.sympy_backend": "internal_sympy_backend",
    "math_agent.math_tools.basic_common.validator": "internal_validator",
}


MODULE_DOMAINS = {
    "math_agent.math_tools.basic_common.expression_tools": ("basic common tools", "symbolic algebra", "expressions"),
    "math_agent.math_tools.basic_common.trig_exp_log_tools": ("basic common tools", "trigonometry", "logarithms"),
    "math_agent.math_tools.basic_common.equation_tools": ("basic common tools", "equations", "algebra"),
    "math_agent.math_tools.basic_common.rule_tools": ("basic common tools", "deterministic rules"),
    "math_agent.math_tools.discrete_mathematics.discrete_tools": ("discrete mathematics",),
    "math_agent.math_tools.discrete_mathematics.discovery_tools": ("discrete mathematics", "exact sequence discovery"),
    "math_agent.math_tools.discrete_mathematics.rule_tools": ("discrete mathematics", "deterministic rules"),
    "math_agent.math_tools.numerical_analysis.numeric_tools": ("numerical analysis",),
    "math_agent.math_tools.measure_integration.measure_tools": ("measure theory and integration",),
    "math_agent.math_tools.differential_geometry.geometry_tools": ("differential geometry",),
    "math_agent.math_tools.probability_theory.probability_tools": ("probability theory",),
    "math_agent.math_tools.abstract_algebra.number_theory_tools": ("abstract algebra", "number theory"),
    "math_agent.math_tools.abstract_algebra.rule_tools": ("abstract algebra", "deterministic rules"),
    "math_agent.math_tools.complex_analysis.complex_tools": ("complex analysis",),
    "math_agent.math_tools.complex_analysis.rule_tools": ("complex analysis", "deterministic rules"),
    "math_agent.math_tools.ordinary_differential_equations.ode_tools": ("ordinary differential equations",),
    "math_agent.math_tools.statistical_inference.statistics_tools": ("statistical inference",),
    "math_agent.math_tools.functional_analysis.functional_tools": ("functional analysis",),
    "math_agent.math_tools.linear_regression.regression_tools": ("linear regression",),
    "math_agent.math_tools.advanced_algebra.linear_algebra_tools": ("advanced algebra", "linear algebra"),
    "math_agent.math_tools.advanced_algebra.rule_tools": ("advanced algebra", "linear algebra", "deterministic rules"),
    "math_agent.math_tools.mathematical_analysis.calculus_tools": ("mathematical analysis", "calculus"),
    "math_agent.math_tools.mathematical_analysis.fourier_tools": ("mathematical analysis", "Fourier analysis"),
    "math_agent.math_tools.mathematical_analysis.rule_tools": ("mathematical analysis", "calculus", "deterministic rules"),
    "math_agent.math_tools.sympy_tools": ("SymPy compatibility",),
}


MODULE_CONTEXTS = {
    module: ", ".join(domains)
    for module, domains in MODULE_DOMAINS.items()
}








VERIFICATION_NAMES = {
    "sympy_equivalent",
}


@dataclass(frozen=True)
class FormulaFunctionSpec:
    registry_name: str
    function_name: str
    qualified_name: str
    module: str
    func: Callable[..., Any]
    description: str
    domains: tuple[str, ...] = field(default_factory=tuple)
    subfields: tuple[str, ...] = field(default_factory=tuple)
    operations: tuple[str, ...] = field(default_factory=tuple)
    input_schema: dict[str, Any] = field(default_factory=dict)
    output_type: str = "json_serializable"
    exposure: str = "internal"
    reliability: str = "stable"
    timeout_seconds: float = 8.0
    cost_level: str = "low"

    def to_tool_manual(self) -> dict[str, Any]:
        return {
            "tool_name": self.registry_name,
            "description": self.description,
            "domains": list(self.domains),
            "subfields": list(self.subfields),
            "operations": list(self.operations),
            "arguments": _json_safe_value(self.input_schema),
        }


@dataclass(frozen=True)
class FunctionToolContract:
    description: str = ""
    parameters: dict[str, str] = field(default_factory=dict)
    returns: str = ""

    @property
    def complete(self) -> bool:
        return bool(self.description and self.returns)


def build_formula_catalog() -> dict[str, FormulaFunctionSpec]:
    raw_functions = _load_public_functions()
    duplicate_names = _duplicate_public_names(raw_functions)
    catalog: dict[str, FormulaFunctionSpec] = {}
    for module_name, function_name, func in raw_functions:
        registry_name = _registry_name(module_name, function_name, duplicate_names)
        spec = FormulaFunctionSpec(
            registry_name=registry_name,
            function_name=function_name,
            qualified_name=f"{module_name}.{function_name}",
            module=module_name,
            func=func,
            description=_description(func, function_name, module_name),
            domains=MODULE_DOMAINS.get(module_name, ("internal infrastructure",)),
            subfields=_subfields_for_name(function_name),
            operations=_operations_for_name(function_name),
            input_schema=_signature_schema(func, function_name, module_name),
            exposure=_exposure_for(module_name, function_name),
            reliability=_reliability_for(module_name, function_name),
            timeout_seconds=_timeout_for(module_name, function_name),
            cost_level=_cost_level_for(function_name),
        )
        catalog[registry_name] = spec
    return catalog


def reasoning_formula_catalog() -> dict[str, FormulaFunctionSpec]:
    return {
        name: spec
        for name, spec in build_formula_catalog().items()
        if spec.exposure == "reasoning"
    }


def verification_formula_catalog() -> dict[str, FormulaFunctionSpec]:
    return {
        name: spec
        for name, spec in build_formula_catalog().items()
        if spec.exposure == "verification"
    }


def internal_formula_catalog() -> dict[str, FormulaFunctionSpec]:
    return {
        name: spec
        for name, spec in build_formula_catalog().items()
        if spec.exposure == "internal"
    }


def _load_public_functions() -> list[tuple[str, str, Callable[..., Any]]]:
    functions: list[tuple[str, str, Callable[..., Any]]] = []
    for module_name in MATH_TOOL_MODULES:
        module = importlib.import_module(module_name)
        for function_name, func in inspect.getmembers(module, inspect.isfunction):
            if getattr(func, "__module__", "") != module_name:
                continue
            if function_name.startswith("_"):
                continue
            functions.append((module_name, function_name, func))
    return functions


def _duplicate_public_names(
    functions: list[tuple[str, str, Callable[..., Any]]],
) -> set[str]:
    counts: dict[str, int] = {}
    for _, function_name, _ in functions:
        counts[function_name] = counts.get(function_name, 0) + 1
    return {function_name for function_name, count in counts.items() if count > 1}


def _registry_name(module_name: str, function_name: str, duplicate_names: set[str]) -> str:
    if function_name not in duplicate_names:
        return function_name
    prefix = MODULE_PREFIXES.get(module_name, module_name.rsplit(".", 1)[-1])
    return f"{prefix}_{function_name}"


def native_tool_description(
    function_name: str,
    description: str = "",
    *,
    module_name: str = "",
    domains: tuple[str, ...] = (),
) -> str:
    """Return an English model-facing description for a deterministic tool."""

    original = str(description or "").strip().rstrip(".")
    if "Use only for this local operation" in original:
        return f"{original}."
    if original and original.isascii():
        summary = original
    else:
        words = function_name.replace("_", " ").strip()
        if function_name.startswith(("is_", "are_")):
            predicate = re.sub(r"^(is|are)\s+", "", words)
            summary = f"Check whether {predicate}"
        elif function_name.startswith("classify_"):
            summary = f"Classify {words.removeprefix('classify ')}"
        elif function_name.startswith("solve_"):
            summary = f"Solve {words.removeprefix('solve ')}"
        elif function_name.startswith("simplify_"):
            summary = f"Simplify {words.removeprefix('simplify ')}"
        elif function_name.startswith("compute_"):
            summary = f"Compute {words.removeprefix('compute ')}"
        elif function_name.startswith("expand_"):
            summary = f"Expand {words.removeprefix('expand ')}"
        elif function_name.startswith("factor_"):
            summary = f"Factor {words.removeprefix('factor ')}"
        elif function_name.startswith("convert_"):
            summary = f"Convert {words.removeprefix('convert ')}"
        elif function_name.endswith("_report"):
            summary = f"Return a structured {words.removesuffix(' report')} report"
        elif function_name.endswith("_note"):
            summary = f"Return the {words.removesuffix(' note')} prerequisites and formula"
        elif function_name.endswith("_properties"):
            summary = f"Determine {words.removesuffix(' properties')} properties"
        elif function_name.endswith("_count"):
            summary = f"Count {words.removesuffix(' count')} outcomes"
        elif function_name.endswith(("_pmf", "_pdf", "_cdf")):
            summary = f"Evaluate the {words}"
        elif function_name.endswith("_stats"):
            summary = f"Compute the mean and variance for {words.removesuffix(' stats')}"
        elif function_name.endswith(("_iteration", "_method")):
            summary = f"Run the numerical {words}"
        elif "_to_" in function_name:
            summary = f"Rewrite {words}"
        elif "_from_" in function_name:
            summary = f"Derive {words}"
        elif function_name.endswith(("_rule", "_identity")):
            summary = f"Apply the {words}"
        elif any(token in function_name for token in ("limit", "value", "evaluate")):
            summary = f"Evaluate {words}"
        elif any(token in function_name for token in ("derivative", "gradient", "hessian", "laplacian")):
            summary = f"Differentiate to obtain {words}"
        elif "integral" in function_name:
            summary = f"Integrate using {words}"
        else:
            summary = f"Compute {words}"

    context = ", ".join(domains) or MODULE_CONTEXTS.get(module_name, "mathematics")
    return (
        f"{summary}. Domain: {context}. "
        "Use only for this local operation; pass symbolic expressions as SymPy-compatible strings."
    )


def parameter_description(
    parameter_name: str,
    annotation: Any = "",
    *,
    function_name: str = "",
    module_name: str = "",
) -> str:
    """Return an English parameter description suitable for native tools."""

    name = str(parameter_name)
    lowered = name.lower()
    annotation_text = str(annotation or "").lower()
    function_words = function_name.replace("_", " ") or "this operation"

    if "callable" in annotation_text or lowered in {"function", "derivative"}:
        variables = "x and y" if function_name in {"euler_method", "runge_kutta_4"} else "x"
        return (
            f"A numerical function expression as a string using {variables}, for example x**2 - 1. "
            "Use SymPy-compatible syntax; do not provide executable code or a lambda expression."
        )
    if lowered.endswith("_bounds") or lowered.endswith("_bound"):
        return (
            f"A JSON array describing the variable and endpoints required by {function_words}; "
            "write symbolic endpoints as SymPy-compatible strings."
        )
    if lowered.endswith("_expr") or lowered.endswith("_expression"):
        return f"A SymPy-compatible symbolic expression used as {lowered.replace('_', ' ')} in {function_words}."
    if lowered.endswith("_values") or lowered.endswith("_data"):
        return f"A JSON array of values required as {lowered.replace('_', ' ')} by {function_words}."
    is_nested_collection = (
        annotation_text.count("sequence[") >= 2
        or annotation_text.count("list[") >= 2
        or "sequence[typing.sequence" in annotation_text
        or "list[typing.list" in annotation_text
    )
    if is_nested_collection:
        return (
            f"A rectangular two-dimensional JSON array used as the matrix input for {function_words}, "
            "for example [[1, 2], [3, 4]]. Never flatten matrix rows into one array."
        )
    if any(token in annotation_text for token in ("sequence", "iterable", "list[", "tuple[", "set[")):
        return f"A JSON array containing the ordered values required by {function_words}."
    if any(token in annotation_text for token in ("dict", "mapping")):
        return f"A JSON object containing the named values required by {function_words}."
    if "bool" in annotation_text:
        return f"Boolean option controlling {lowered.replace('_', ' ')} for {function_words}."
    if "int" in annotation_text and "str" not in annotation_text:
        return f"An integer value for {lowered.replace('_', ' ')} in {function_words}."
    if "float" in annotation_text and "str" not in annotation_text:
        return f"A finite numerical value for {lowered.replace('_', ' ')} in {function_words}."
    if lowered in {"a", "b", "c", "d"}:
        if module_name.endswith("linear_algebra_tools"):
            return f"A matrix, vector, or symbolic linear-algebra operand named {name}."
        if "quadratic" in function_name:
            return f"The {name} coefficient of the quadratic expression a*x**2 + b*x + c."
        return f"The numeric or symbolic operand {name} required by {function_words}."
    return (
        f"The value of {lowered.replace('_', ' ')} required by {function_words}; "
        "use JSON data and SymPy-compatible strings for symbolic mathematics."
    )


def _description(func: Callable[..., Any], function_name: str, module_name: str) -> str:
    manifest_contract = manifest_contract_for_binding(module_name, function_name)
    if manifest_contract is not None:
        return str(manifest_contract.native_tool["function"]["description"])
    contract = function_tool_contract(func)
    if contract.complete:
        return (
            f"{contract.description.rstrip('.')}. "
            f"Returns: {contract.returns.rstrip('.')}."
        )
    if _exposure_for(module_name, function_name) == "reasoning":
        raise ValueError(
            f"Reasoning tool {module_name}.{function_name} must define "
            "Description, Args, and Returns in its local docstring"
        )
    doc = inspect.getdoc(func)
    first_line = doc.splitlines()[0].strip() if doc else ""
    return native_tool_description(
        function_name,
        first_line,
        module_name=module_name,
        domains=MODULE_DOMAINS.get(module_name, ()),
    )


def _signature_schema(
    func: Callable[..., Any],
    function_name: str = "",
    module_name: str = "",
) -> dict[str, Any]:
    schema: dict[str, Any] = {}
    try:
        signature = inspect.signature(func)
    except (TypeError, ValueError):
        return schema
    try:
        resolved_hints = get_type_hints(func)
    except (NameError, TypeError):
        resolved_hints = {}
    contract = function_tool_contract(func)
    manifest_contract = manifest_contract_for_binding(
        module_name or getattr(func, "__module__", ""),
        function_name or getattr(func, "__name__", ""),
    )
    manifest_parameters = (
        manifest_contract.native_tool["function"]["parameters"]
        if manifest_contract is not None
        else {}
    )
    manifest_properties = manifest_parameters.get("properties", {})
    for name, parameter in signature.parameters.items():
        if parameter.kind in {
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        }:
            schema[name] = "object"
            continue
        item: dict[str, Any] = {
            "required": parameter.default is inspect._empty,
            "kind": parameter.kind.name.lower(),
        }
        if parameter.default is not inspect._empty:
            item["default"] = _json_safe_value(parameter.default)
        annotation = resolved_hints.get(name, parameter.annotation)
        if annotation is not inspect._empty:
            item["annotation"] = _annotation_name(annotation)
        item["json_schema"] = native_parameter_schema(
            annotation,
            parameter.default,
            parameter_name=name,
            function_name=function_name or getattr(func, "__name__", ""),
        )
        manifest_property = manifest_properties.get(name)
        if isinstance(manifest_property, dict):
            item["json_schema"] = {
                key: _json_safe_value(value)
                for key, value in manifest_property.items()
                if key not in {"description", "default"}
            }
            local_description = str(manifest_property.get("description") or "").strip()
        else:
            local_description = contract.parameters.get(name)
        if not local_description and _exposure_for(module_name, function_name) == "reasoning":
            raise ValueError(
                f"Reasoning tool parameter {module_name}.{function_name}.{name} "
                "must be described in the function's local Args section"
            )
        item["description"] = local_description or parameter_description(
            name,
            item.get("annotation", ""),
            function_name=function_name or getattr(func, "__name__", ""),
            module_name=module_name or getattr(func, "__module__", ""),
        )
        schema[name] = item
    return schema


def function_tool_contract(func: Callable[..., Any]) -> FunctionToolContract:
    """Parse a function-owned Description/Args/Returns tool contract."""

    sections: dict[str, list[str]] = {"description": [], "args": [], "returns": []}
    current = "description"
    for raw_line in (inspect.getdoc(func) or "").splitlines():
        line = raw_line.strip()
        lowered = line.lower()
        if lowered in {"description:", "args:", "parameters:", "returns:"}:
            current = "args" if lowered in {"args:", "parameters:"} else lowered[:-1]
            continue
        if line:
            sections[current].append(line)

    parameters: dict[str, str] = {}
    current_name = ""
    for line in sections["args"]:
        match = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.+)$", line)
        if match:
            current_name = match.group(1)
            parameters[current_name] = match.group(2).strip()
        elif current_name:
            parameters[current_name] = f"{parameters[current_name]} {line}".strip()

    return FunctionToolContract(
        description=" ".join(sections["description"]).strip(),
        parameters=parameters,
        returns=" ".join(sections["returns"]).strip(),
    )


def native_parameter_schema(
    annotation: Any,
    default: Any = inspect._empty,
    *,
    parameter_name: str = "",
    function_name: str = "",
) -> dict[str, Any]:
    """Convert a Python annotation into a JSON-callable native-tool schema."""

    schema = _schema_for_annotation(annotation, default)
    _apply_schema_constraints(schema, parameter_name, function_name)
    return schema


def _schema_for_annotation(annotation: Any, default: Any = inspect._empty) -> dict[str, Any]:
    if annotation is inspect._empty:
        return _schema_for_default(default)
    if annotation is Any:
        return _symbolic_value_schema()

    origin = get_origin(annotation)
    args = get_args(annotation)

    union_type = getattr(types, "UnionType", None)
    if (union_type is not None and origin is union_type) or (
        origin is not None and str(origin) == "typing.Union"
    ):
        options = [_schema_for_annotation(item) for item in args]
        return _combine_schemas(options)

    if origin in {collections_abc.Callable, Callable}:
        return {"type": "string"}

    if origin in {
        list,
        tuple,
        set,
        frozenset,
        collections_abc.Sequence,
        collections_abc.Iterable,
    }:
        if origin is tuple and args and args[-1] is not Ellipsis:
            item_schema = _combine_schemas([_schema_for_annotation(item) for item in args])
            return {
                "type": "array",
                "items": item_schema,
                "minItems": len(args),
                "maxItems": len(args),
            }
        item_annotation = args[0] if args else Any
        return {"type": "array", "items": _schema_for_annotation(item_annotation)}

    if origin in {dict, collections_abc.Mapping}:
        value_annotation = args[1] if len(args) > 1 else Any
        return {
            "type": "object",
            "additionalProperties": _schema_for_annotation(value_annotation),
        }

    if annotation is bool:
        return {"type": "boolean"}
    if annotation is int:
        return {"type": "integer"}
    if annotation is float:
        return {"type": "number"}
    if annotation is str:
        return {"type": "string"}

    # Keep unresolved forward annotations JSON-callable without pretending that
    # symbolic mathematical values must be strings.
    annotation_text = str(annotation or "").lower()
    if annotation_text in {"any", "typing.any"}:
        return _symbolic_value_schema()
    if annotation_text in {"str", "<class 'str'>"}:
        return {"type": "string"}
    if annotation_text in {"bool", "<class 'bool'>"}:
        return {"type": "boolean"}
    if annotation_text in {"int", "<class 'int'>"}:
        return {"type": "integer"}
    if annotation_text in {"float", "<class 'float'>"}:
        return {"type": "number"}
    if " | " in annotation_text:
        return _combine_schemas(
            [
                {"type": "null"} if item.strip() in {"none", "nonetype"} else _schema_for_annotation(item.strip())
                for item in annotation_text.split(" | ")
            ]
        )
    if "callable" in annotation_text:
        return {"type": "string"}
    collection_match = re.fullmatch(
        r"(?:typing\.)?(?:sequence|iterable|list|set|frozenset)\[(.+)\]",
        annotation_text,
    )
    if collection_match:
        return {
            "type": "array",
            "items": _schema_for_annotation(collection_match.group(1).strip()),
        }
    if any(token in annotation_text for token in ("sequence", "iterable", "list[", "tuple[", "set[")):
        return {"type": "array", "items": _symbolic_value_schema()}
    mapping_match = re.fullmatch(r"(?:typing\.)?(?:dict|mapping)\[[^,]+,(.+)\]", annotation_text)
    if mapping_match:
        return {
            "type": "object",
            "additionalProperties": _schema_for_annotation(mapping_match.group(1).strip()),
        }
    if any(token in annotation_text for token in ("dict", "mapping")):
        return {"type": "object", "additionalProperties": _symbolic_value_schema()}
    return _schema_for_default(default)


def _schema_for_default(default: Any) -> dict[str, Any]:
    if default is inspect._empty or default is None:
        return {"type": "string"}
    if isinstance(default, bool):
        return {"type": "boolean"}
    if isinstance(default, int):
        return {"type": "integer"}
    if isinstance(default, float):
        return {"type": "number"}
    if isinstance(default, dict):
        return {"type": "object", "additionalProperties": _symbolic_value_schema()}
    if isinstance(default, (list, tuple, set, frozenset)):
        return {"type": "array", "items": _symbolic_value_schema()}
    return {"type": "string"}


def _symbolic_value_schema() -> dict[str, Any]:
    return {
        "anyOf": [
            {"type": "number"},
            {"type": "string"},
        ]
    }


def _combine_schemas(schemas: list[dict[str, Any]]) -> dict[str, Any]:
    unique: list[dict[str, Any]] = []
    for schema in schemas:
        if schema not in unique:
            unique.append(schema)
    if not unique:
        return _symbolic_value_schema()
    if len(unique) == 1:
        return unique[0]
    return {"anyOf": unique}


def _apply_schema_constraints(
    schema: dict[str, Any],
    parameter_name: str,
    function_name: str,
) -> None:
    if parameter_name in {"tolerance", "h"} and schema.get("type") == "number":
        schema["exclusiveMinimum"] = 0
    if parameter_name in {"max_iter", "steps", "digits"} and schema.get("type") == "integer":
        schema["minimum"] = 1
    if parameter_name == "direction" and schema.get("type") == "string":
        schema["enum"] = ["+", "-", "+-"]
    if parameter_name in {"numbers", "samples"} and schema.get("type") == "array":
        schema["minItems"] = 1
    if function_name == "simpson_rule" and parameter_name == "n":
        schema.update({"minimum": 2, "multipleOf": 2})
    elif function_name == "trapezoidal_rule" and parameter_name == "n":
        schema["minimum"] = 1


def _annotation_name(annotation: Any) -> str:
    if isinstance(annotation, str):
        return annotation
    if get_origin(annotation) is not None:
        return str(annotation)
    name = getattr(annotation, "__name__", "")
    return name or str(annotation)


def _json_safe_value(value: Any) -> Any:
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    if isinstance(value, float):
        if value == float("inf"):
            return "Infinity"
        if value == float("-inf"):
            return "-Infinity"
        if value != value:
            return "NaN"
        return value
    if isinstance(value, dict):
        return {str(k): _json_safe_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe_value(item) for item in value]
    if hasattr(value, "is_infinite") and getattr(value, "is_infinite", False):
        return str(value)
    return str(value)


def _exposure_for(module_name: str, function_name: str) -> str:
    if function_name in VERIFICATION_NAMES:
        return "verification"
    manifest_contract = manifest_contract_for_binding(module_name, function_name)
    return manifest_contract.exposure if manifest_contract is not None else "internal"


def _reliability_for(module_name: str, function_name: str) -> str:
    if _exposure_for(module_name, function_name) == "internal":
        return "internal"
    if module_name in {
        "math_agent.math_tools.measure_integration.measure_tools",
        "math_agent.math_tools.differential_geometry.geometry_tools",
        "math_agent.math_tools.functional_analysis.functional_tools",
        "math_agent.math_tools.complex_analysis.complex_tools",
    }:
        return "experimental"
    return "stable"


def _timeout_for(module_name: str, function_name: str) -> float:
    heavy_markers = ("integral", "series", "fourier", "ode", "jordan", "diagonalize")
    if module_name in {
        "math_agent.math_tools.numerical_analysis.numeric_tools",
        "math_agent.math_tools.ordinary_differential_equations.ode_tools",
    }:
        return 10.0
    if any(marker in function_name for marker in heavy_markers):
        return 10.0
    return 5.0


def _cost_level_for(function_name: str) -> str:
    if any(marker in function_name for marker in ("multiple_integral", "fourier", "jordan", "ode")):
        return "medium"
    return "low"


def _operations_for_name(function_name: str) -> tuple[str, ...]:
    tokens = function_name.split("_")
    operation_markers = (
        "solve",
        "simplify",
        "factor",
        "expand",
        "limit",
        "derivative",
        "integral",
        "matrix",
        "probability",
        "expectation",
        "variance",
        "residue",
        "series",
        "fourier",
        "eigenvalues",
        "rank",
        "determinant",
        "substitution",
        "transform",
        "count",
        "test",
        "check",
        "curvature",
        "frenet",
        "arc_length",
        "tree",
        "recurrence",
    )
    operations = [marker for marker in operation_markers if marker in function_name or marker in tokens]
    return tuple(dict.fromkeys(operations or tokens[:2]))


def _subfields_for_name(function_name: str) -> tuple[str, ...]:
    mapping = {
        "limit": "极限",
        "derivative": "导数",
        "integral": "积分",
        "fourier": "傅里叶级数",
        "series": "级数",
        "matrix": "矩阵",
        "eigen": "特征值",
        "probability": "概率",
        "statistics": "统计",
        "ode": "微分方程",
        "residue": "留数",
        "log": "对数",
        "trig": "三角函数",
        "quadratic": "二次式",
        "congruence": "同余",
        "curve": "微分几何-空间曲线",
        "surface": "微分几何-曲面",
        "curvature": "微分几何-曲率",
        "frenet": "微分几何-Frenet 标架",
        "tree": "图论-树",
        "recurrence": "离散数学-递推",
        "fibonacci": "离散数学-递推",
    }
    subfields = [label for marker, label in mapping.items() if marker in function_name]
    return tuple(dict.fromkeys(subfields))


__all__ = [
    "FunctionToolContract",
    "FormulaFunctionSpec",
    "build_formula_catalog",
    "reasoning_formula_catalog",
    "verification_formula_catalog",
    "internal_formula_catalog",
    "function_tool_contract",
    "native_tool_description",
    "native_parameter_schema",
    "parameter_description",
]
