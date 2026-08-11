from __future__ import annotations

from dataclasses import dataclass, field
import importlib
import inspect
from typing import Any, Callable


MATH_TOOL_MODULES = (
    "math_agent.math_tools.expression_tools",
    "math_agent.math_tools.trig_exp_log_tools",
    "math_agent.math_tools.equation_tools",
    "math_agent.math_tools.calculus_tools",
    "math_agent.math_tools.fourier_tools",
    "math_agent.math_tools.linear_algebra_tools",
    "math_agent.math_tools.probability_tools",
    "math_agent.math_tools.statistics_tools",
    "math_agent.math_tools.discrete_tools",
    "math_agent.math_tools.ode_numeric_tools",
    "math_agent.math_tools.advanced_math_tools",
    "math_agent.math_tools.sympy_tools",
    "math_agent.math_tools.common.formatter",
    "math_agent.math_tools.common.parser",
    "math_agent.math_tools.common.runtime",
    "math_agent.math_tools.common.sympy_backend",
    "math_agent.math_tools.common.validator",
)


MODULE_PREFIXES = {
    "math_agent.math_tools.expression_tools": "expression",
    "math_agent.math_tools.trig_exp_log_tools": "trig",
    "math_agent.math_tools.equation_tools": "equation",
    "math_agent.math_tools.calculus_tools": "calculus",
    "math_agent.math_tools.fourier_tools": "fourier",
    "math_agent.math_tools.linear_algebra_tools": "linear_algebra",
    "math_agent.math_tools.probability_tools": "probability",
    "math_agent.math_tools.statistics_tools": "statistics",
    "math_agent.math_tools.discrete_tools": "discrete",
    "math_agent.math_tools.ode_numeric_tools": "ode_numeric",
    "math_agent.math_tools.advanced_math_tools": "advanced",
    "math_agent.math_tools.sympy_tools": "sympy_compat",
    "math_agent.math_tools.common.formatter": "internal_formatter",
    "math_agent.math_tools.common.parser": "internal_parser",
    "math_agent.math_tools.common.runtime": "internal_runtime",
    "math_agent.math_tools.common.sympy_backend": "internal_sympy_backend",
    "math_agent.math_tools.common.validator": "internal_validator",
}


MODULE_DOMAINS = {
    "math_agent.math_tools.expression_tools": ("通用表达式", "代数"),
    "math_agent.math_tools.trig_exp_log_tools": ("三角指数对数",),
    "math_agent.math_tools.equation_tools": ("方程与代数",),
    "math_agent.math_tools.calculus_tools": ("微积分",),
    "math_agent.math_tools.fourier_tools": ("微积分", "傅里叶分析"),
    "math_agent.math_tools.linear_algebra_tools": ("线性代数",),
    "math_agent.math_tools.probability_tools": ("概率论",),
    "math_agent.math_tools.statistics_tools": ("统计推断",),
    "math_agent.math_tools.discrete_tools": ("离散数学",),
    "math_agent.math_tools.ode_numeric_tools": ("微分方程", "数值分析"),
    "math_agent.math_tools.advanced_math_tools": ("进阶数学",),
    "math_agent.math_tools.sympy_tools": ("兼容接口",),
}


INTERNAL_NAME_PARTS = (
    "parse",
    "format",
    "normalize",
    "validate",
    "timeout",
    "extract",
    "clean",
    "preprocess",
    "sort_key",
    "report",
    "template",
    "note",
    "identity",
)


VERIFICATION_NAMES = {
    "sympy_equivalent",
}


REASONING_RULE_NAMES = {
    "trapezoidal_rule",
    "simpson_rule",
    "lhopital_once",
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
            description=_description(func, function_name),
            domains=MODULE_DOMAINS.get(module_name, ("内部基础设施",)),
            subfields=_subfields_for_name(function_name),
            operations=_operations_for_name(function_name),
            input_schema=_signature_schema(func),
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


def _description(func: Callable[..., Any], function_name: str) -> str:
    doc = inspect.getdoc(func)
    if doc:
        return doc.splitlines()[0].strip()
    return function_name.replace("_", " ")


def _signature_schema(func: Callable[..., Any]) -> dict[str, Any]:
    schema: dict[str, Any] = {}
    try:
        signature = inspect.signature(func)
    except (TypeError, ValueError):
        return schema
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
        if parameter.annotation is not inspect._empty:
            item["annotation"] = _annotation_name(parameter.annotation)
        schema[name] = item
    return schema


def _annotation_name(annotation: Any) -> str:
    if isinstance(annotation, str):
        return annotation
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
    if function_name in REASONING_RULE_NAMES:
        return "reasoning"
    if module_name.startswith("math_agent.math_tools.common."):
        return "internal"
    if module_name == "math_agent.math_tools.sympy_tools":
        return "internal"
    lowered = function_name.lower()
    if any(part in lowered for part in INTERNAL_NAME_PARTS):
        return "internal"
    return "reasoning"


def _reliability_for(module_name: str, function_name: str) -> str:
    if _exposure_for(module_name, function_name) == "internal":
        return "internal"
    if module_name == "math_agent.math_tools.advanced_math_tools":
        return "experimental"
    return "stable"


def _timeout_for(module_name: str, function_name: str) -> float:
    heavy_markers = ("integral", "series", "fourier", "ode", "jordan", "diagonalize")
    if module_name == "math_agent.math_tools.ode_numeric_tools":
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
    "FormulaFunctionSpec",
    "build_formula_catalog",
    "reasoning_formula_catalog",
    "verification_formula_catalog",
    "internal_formula_catalog",
]


