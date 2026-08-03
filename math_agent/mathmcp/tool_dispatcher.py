from __future__ import annotations

from dataclasses import dataclass
import inspect
import json
import re
from copy import deepcopy
from typing import Any, Callable

from math_agent.math_tools.abstract_algebra import number_theory_tools
from math_agent.math_tools.advanced_algebra import linear_algebra_tools
from math_agent.math_tools.basic_common import equation_tools, expression_tools, trig_exp_log_tools
from math_agent.math_tools.complex_analysis import complex_tools
from math_agent.math_tools.discrete_mathematics import discrete_tools
from math_agent.math_tools.linear_regression import regression_tools
from math_agent.math_tools.mathematical_analysis import calculus_tools, fourier_tools
from math_agent.math_tools.probability_theory import probability_tools
from math_agent.math_tools.statistical_inference import statistics_tools
from math_agent.math_tools.tool_catalog import (
    build_formula_catalog,
    native_tool_description,
    native_parameter_schema,
    parameter_description,
)
from math_agent.math_tools.tool_manifests import native_tool_for, validate_registry_bindings
from math_agent.math_tools.basic_common.runtime import run_with_timeout
from math_agent.mathmcp.code_agent import CodeAgentLLM
from math_agent.mathmcp.helper_llm import LocalGoalLLM


JsonDict = dict[str, Any]

@dataclass(frozen=True)
class ToolSpec:
    name: str
    func: Callable[..., Any]
    description: str
    tags: tuple[str, ...] = ()
    domains: tuple[str, ...] = ()
    subfields: tuple[str, ...] = ()
    operations: tuple[str, ...] = ()
    input_schema: dict[str, Any] | None = None
    output_type: str = "json_serializable"
    exposure: str = "reasoning"
    reliability: str = "stable"
    timeout_seconds: float = 8.0
    cost_level: str = "low"


@dataclass
class ToolExecutionResult:
    request_id: str
    tool_name: str
    status: str
    result: Any = None
    error: str = ""
    result_type: str = ""
    evidence: str = ""
    retryable: bool = False
    error_type: str = ""
    message: str = ""
    cached: bool = False
    cache_key: str = ""

    def to_dict(self) -> JsonDict:
        return {
            "request_id": self.request_id,
            "tool_name": self.tool_name,
            "status": self.status,
            "result": self.result,
            "error": self.error,
            "result_type": self.result_type,
            "evidence": self.evidence,
            "retryable": self.retryable,
            "error_type": self.error_type,
            "message": self.message,
            "cached": self.cached,
            "cache_key": self.cache_key,
        }


class MathToolDispatcher:
    """Whitelist-based dispatcher for deterministic math tool calls.

    The LLM may request a tool by name, but only this dispatcher executes local
    code. This keeps tool use auditable and prevents fabricated tool results.
    """

    def __init__(
        self,
        timeout: float = 8.0,
        *,
        helper_llm: LocalGoalLLM | None = None,
        helper_timeout: float = 30.0,
        code_agent_llm: CodeAgentLLM | None = None,
        code_agent_timeout: float = 30.0,
        planner_tool: Any | None = None,
    ) -> None:
        self.timeout = timeout
        self.helper_llm = helper_llm
        self.code_agent_llm = code_agent_llm
        self.registry = self._build_registry(
            helper_llm=helper_llm,
            helper_timeout=helper_timeout,
            code_agent_llm=code_agent_llm,
            code_agent_timeout=code_agent_timeout,
            planner_tool=planner_tool,
        )
        validate_registry_bindings(self.registry)
        self._result_cache: dict[str, ToolExecutionResult] = {}

    def execute_many(
        self,
        requests: list[JsonDict],
        max_calls: int | None = None,
        active_tools: list[str] | set[str] | tuple[str, ...] | None = None,
    ) -> list[JsonDict]:
        results = []
        selected_requests = requests if max_calls is None else requests[:max(0, int(max_calls))]
        for index, request in enumerate(selected_requests, start=1):
            results.append(self.execute(request, fallback_id=f"tool_{index}", active_tools=active_tools).to_dict())
        return results

    def execute(
        self,
        request: JsonDict,
        fallback_id: str = "tool_1",
        active_tools: list[str] | set[str] | tuple[str, ...] | None = None,
    ) -> ToolExecutionResult:
        request_id = str(request.get("id") or request.get("request_id") or fallback_id)
        tool_name = str(request.get("tool_name") or request.get("name") or "").strip()
        arguments = request.get("arguments") or {}
        cache_key = self._cache_key(tool_name, arguments)
        if tool_name not in self.registry:
            return self._failure(request_id, tool_name, "tool_not_allowed", "tool is not registered", cache_key=cache_key)
        if active_tools is not None and tool_name not in set(active_tools):
            return self._failure(request_id, tool_name, "tool_not_active", "tool is not active for this problem", cache_key=cache_key)
        if not isinstance(arguments, dict):
            return self._failure(request_id, tool_name, "arguments_must_be_object", "arguments must be an object", cache_key=cache_key)
        if not self._json_safe(arguments):
            return self._failure(request_id, tool_name, "arguments_must_be_json_serializable", "arguments must be JSON serializable", cache_key=cache_key)

        spec = self.registry[tool_name]
        if spec.exposure == "internal":
            return self._failure(request_id, tool_name, "tool_is_internal", "tool is internal and cannot be called directly", cache_key=cache_key)

        if cache_key in self._result_cache:
            cached_result = deepcopy(self._result_cache[cache_key])
            cached_result.request_id = request_id
            cached_result.cached = True
            cached_result.cache_key = cache_key
            cached_result.evidence = cached_result.evidence or f"cached_result:{tool_name}"
            return cached_result

        try:
            self._validate_native_arguments(spec, arguments)
            self._validate_signature(spec.func, arguments)
        except (TypeError, ValueError) as exc:
            return self._failure(
                request_id,
                tool_name,
                "invalid_arguments",
                f"invalid arguments: {exc}",
                cache_key=cache_key,
            )

        if spec.reliability == "model_assisted":
            # Model-assisted tools already own transport timeouts, iteration
            # budgets, and (for CodeAgent) sandbox execution timeouts. The
            # SymPy signal/thread timeout wrapper is intended for deterministic
            # CPU work and can interrupt or hide nested model-call exceptions.
            try:
                result = spec.func(**arguments)
            except Exception as exc:
                return self._failure(
                    request_id,
                    tool_name,
                    "tool_failed_or_timed_out",
                    f"model-assisted tool failed: {type(exc).__name__}: {exc}",
                    retryable=True,
                    cache_key=cache_key,
                )
        else:
            result = run_with_timeout(
                spec.func,
                kwargs=arguments,
                timeout=min(self.timeout, spec.timeout_seconds),
            )
        if result is None:
            return self._failure(
                request_id,
                tool_name,
                "tool_failed_or_timed_out",
                "tool execution failed or timed out",
                retryable=True,
                cache_key=cache_key,
            )

        normalized_result = self._normalize_result(result)
        result_status = "llm_returned" if spec.reliability == "model_assisted" else "success"
        execution_result = ToolExecutionResult(
            request_id=request_id,
            tool_name=tool_name,
            status=result_status,
            result=normalized_result,
            error="",
            result_type=self._infer_result_type(normalized_result),
            evidence=f"executed:{tool_name}",
            retryable=False,
            error_type="",
            message="",
            cached=False,
            cache_key=cache_key,
        )
        # Do not cache failed model-assisted calls. A planner/helper/code
        # agent must be able to make a fresh request after a timeout or an
        # unparsable response; caching that failure would make retry useless.
        inner_status = (
            str(normalized_result.get("status") or "").strip().lower()
            if isinstance(normalized_result, dict)
            else ""
        )
        if spec.reliability != "model_assisted" or inner_status not in {"failed", "uncertain", "blocked"}:
            self._result_cache[cache_key] = deepcopy(execution_result)
        return execution_result

    def manual_for(self, tool_hints: list[str] | None = None, limit: int = 8) -> list[JsonDict]:
        selected = self._select_tools(tool_hints or [], limit=limit)
        return [
            {
                "tool_name": spec.name,
                "description": spec.description,
                "domains": list(spec.domains),
                "subfields": list(spec.subfields),
                "operations": list(spec.operations),
                "arguments": spec.input_schema or self._signature_hint(spec.func, spec.name),
            }
            for spec in selected
        ]

    def openai_tools(self, tool_hints: list[str] | None = None, limit: int = 8) -> list[JsonDict]:
        """Return OpenAI-compatible function-tool definitions for the active tools."""

        selected = self._select_tools(tool_hints or [], limit=limit)
        return [self._openai_tool(spec) for spec in selected]

    def active_tool_names(self, tool_hints: list[str] | None = None, limit: int = 8) -> list[str]:
        return [spec.name for spec in self._select_tools(tool_hints or [], limit=limit)]

    def matching_tool_names(self, tool_hints: list[str] | None = None, limit: int = 8) -> list[str]:
        """Return positive catalog matches without falling back to default tools."""

        hint_text = " ".join(tool_hints or []).lower()
        hint_terms = set(re.findall(r"[\w\u4e00-\u9fff]+", hint_text))
        scored: list[tuple[int, ToolSpec]] = []
        for spec in self.registry.values():
            if spec.exposure != "reasoning":
                continue
            score = sum(
                3
                for tag in spec.tags + spec.domains + spec.subfields + spec.operations
                if self._tag_matches_hint(tag, hint_text, hint_terms)
            )
            if spec.name.lower() in hint_text:
                score += 5
            if score > 0:
                scored.append((score, spec))
        scored.sort(key=lambda item: (item[0], item[1].name), reverse=True)
        return [spec.name for _, spec in scored[:limit]]

    def available_tool_names(self) -> list[str]:
        """Return every model-callable tool registered by the host."""

        return sorted(
            spec.name
            for spec in self.registry.values()
            if spec.exposure == "reasoning"
        )

    def has_available_tool(self, tool_name: str) -> bool:
        spec = self.registry.get(str(tool_name or "").strip())
        return spec is not None and spec.exposure == "reasoning"

    def openai_tools_for_names(self, tool_names: list[str]) -> list[JsonDict]:
        """Export exactly the active whitelist in OpenAI tool format."""

        selected: list[ToolSpec] = []
        seen: set[str] = set()
        for raw_name in tool_names:
            name = str(raw_name or "").strip()
            spec = self.registry.get(name)
            if not name or name in seen or spec is None or spec.exposure != "reasoning":
                continue
            seen.add(name)
            selected.append(spec)
        return [self._openai_tool(spec) for spec in selected]

    @staticmethod
    def _failure(
        request_id: str,
        tool_name: str,
        error_type: str,
        message: str,
        *,
        retryable: bool = False,
        cache_key: str = "",
    ) -> ToolExecutionResult:
        return ToolExecutionResult(
            request_id=request_id,
            tool_name=tool_name,
            status="failed",
            result=None,
            error=error_type,
            result_type="error",
            evidence="",
            retryable=retryable,
            error_type=error_type,
            message=message,
            cached=False,
            cache_key=cache_key,
        )

    def _select_tools(self, hints: list[str], limit: int) -> list[ToolSpec]:
        hint_text = " ".join(hints).lower()
        hint_terms = set(re.findall(r"[\w\u4e00-\u9fff]+", hint_text))
        scored: list[tuple[int, ToolSpec]] = []
        for spec in self.registry.values():
            if spec.exposure != "reasoning":
                continue
            score = 0
            haystack = spec.tags + spec.domains + spec.subfields + spec.operations
            for tag in haystack:
                if self._tag_matches_hint(tag, hint_text, hint_terms):
                    score += 3
            if spec.name.lower() in hint_text:
                score += 5
            scored.append((score, spec))
        scored.sort(key=lambda item: (item[0], item[1].name), reverse=True)
        picked = [spec for score, spec in scored if score > 0][:limit]
        if picked:
            return picked
        default_names = [
            "simplify_expression",
            "factor_expression",
            "solve_equation_expr",
            "limit_expr",
            "derivative",
            "definite_integral",
            "determinant",
            "matrix_rank",
        ]
        return [self.registry[name] for name in default_names if name in self.registry and self.registry[name].exposure == "reasoning"][:limit]

    @staticmethod
    def _tag_matches_hint(tag: str, hint_text: str, hint_terms: set[str]) -> bool:
        normalized = tag.lower().strip()
        if not normalized:
            return False
        if normalized in hint_terms:
            return True
        return len(normalized) >= 3 and normalized in hint_text

    @staticmethod
    def _validate_signature(func: Callable[..., Any], arguments: JsonDict) -> None:
        signature = inspect.signature(func)
        signature.bind(**arguments)

    @classmethod
    def _validate_native_arguments(cls, spec: ToolSpec, arguments: JsonDict) -> None:
        schema = cls._openai_parameters(spec)
        cls._validate_json_value(arguments, schema, "arguments")

    @classmethod
    def _validate_json_value(cls, value: Any, schema: JsonDict, path: str) -> None:
        alternatives = schema.get("anyOf")
        if isinstance(alternatives, list):
            for option in alternatives:
                try:
                    cls._validate_json_value(value, option, path)
                    return
                except ValueError:
                    continue
            raise ValueError(f"{path} does not match any allowed JSON type")

        expected = schema.get("type")
        valid = {
            "null": value is None,
            "boolean": isinstance(value, bool),
            "integer": isinstance(value, int) and not isinstance(value, bool),
            "number": isinstance(value, (int, float)) and not isinstance(value, bool),
            "string": isinstance(value, str),
            "array": isinstance(value, (list, tuple)),
            "object": isinstance(value, dict),
        }.get(str(expected), True)
        if not valid:
            raise ValueError(f"{path} must be {expected}")

        if "enum" in schema and value not in schema["enum"]:
            allowed = ", ".join(str(item) for item in schema["enum"])
            raise ValueError(f"{path} must be one of: {allowed}")

        if expected == "object":
            properties = schema.get("properties", {})
            missing = [name for name in schema.get("required", []) if name not in value]
            if missing:
                raise ValueError(f"{path} is missing required fields: {', '.join(missing)}")
            if schema.get("additionalProperties") is False:
                extras = sorted(set(value).difference(properties))
                if extras:
                    raise ValueError(f"{path} contains unknown fields: {', '.join(extras)}")
            for name, item in value.items():
                child_schema = properties.get(name)
                if child_schema is None:
                    child_schema = schema.get("additionalProperties")
                if isinstance(child_schema, dict):
                    cls._validate_json_value(item, child_schema, f"{path}.{name}")

        if expected == "array":
            if len(value) < int(schema.get("minItems", 0)):
                raise ValueError(f"{path} contains too few items")
            if "maxItems" in schema and len(value) > int(schema["maxItems"]):
                raise ValueError(f"{path} contains too many items")
            item_schema = schema.get("items")
            if isinstance(item_schema, dict):
                for index, item in enumerate(value):
                    cls._validate_json_value(item, item_schema, f"{path}[{index}]")

        if expected in {"integer", "number"}:
            if "minimum" in schema and value < schema["minimum"]:
                raise ValueError(f"{path} must be at least {schema['minimum']}")
            if "maximum" in schema and value > schema["maximum"]:
                raise ValueError(f"{path} must be at most {schema['maximum']}")
            if "exclusiveMinimum" in schema and value <= schema["exclusiveMinimum"]:
                raise ValueError(f"{path} must be greater than {schema['exclusiveMinimum']}")
            if "exclusiveMaximum" in schema and value >= schema["exclusiveMaximum"]:
                raise ValueError(f"{path} must be less than {schema['exclusiveMaximum']}")
            if "multipleOf" in schema and value % schema["multipleOf"] != 0:
                raise ValueError(f"{path} must be a multiple of {schema['multipleOf']}")

    @staticmethod
    def _signature_hint(func: Callable[..., Any], tool_name: str = "") -> JsonDict:
        hint = {}
        for name, param in inspect.signature(func).parameters.items():
            annotation = (
                "Any"
                if param.annotation is inspect._empty
                else getattr(param.annotation, "__name__", "") or str(param.annotation)
            )
            info: JsonDict = {
                "annotation": annotation,
                "required": param.default is inspect._empty,
                "description": parameter_description(
                    name,
                    annotation,
                    function_name=tool_name or getattr(func, "__name__", ""),
                    module_name=getattr(func, "__module__", ""),
                ),
            }
            if param.default is not inspect._empty:
                info["default"] = MathToolDispatcher._json_safe_value(param.default)
            hint[name] = info
        return hint

    @classmethod
    def _openai_tool(cls, spec: ToolSpec) -> JsonDict:
        manifest_tool = native_tool_for(spec.name)
        if manifest_tool is not None:
            return manifest_tool
        if spec.name == "plan_solution_steps":
            # This tool has a deliberately narrow natural-language contract;
            # do not append the generic SymPy/calculation hint to it.
            return {
                "type": "function",
                "function": {
                    "name": spec.name,
                    "description": spec.description,
                    "parameters": cls._openai_parameters(spec),
                },
            }
        description = native_tool_description(
            spec.name,
            spec.description,
            module_name=getattr(spec.func, "__module__", ""),
            domains=spec.domains,
        )
        return {
            "type": "function",
            "function": {
                "name": spec.name,
                "description": description,
                "parameters": cls._openai_parameters(spec),
            },
        }

    @classmethod
    def _openai_parameters(cls, spec: ToolSpec) -> JsonDict:
        manifest_tool = native_tool_for(spec.name)
        if manifest_tool is not None:
            return deepcopy(manifest_tool["function"]["parameters"])
        raw_schema = spec.input_schema or cls._signature_hint(spec.func, spec.name)
        if not isinstance(raw_schema, dict):
            raw_schema = {}
        properties: dict[str, Any] = {}
        required: list[str] = []
        for name, info in raw_schema.items():
            if isinstance(info, dict):
                annotation = info.get("annotation")
                defined_schema = info.get("json_schema")
                if isinstance(defined_schema, dict) and defined_schema:
                    prop = deepcopy(defined_schema)
                else:
                    prop = cls._openai_schema_from_annotation(
                        annotation,
                        info.get("default"),
                        parameter_name=str(name),
                        function_name=spec.name,
                    )
                prop["description"] = str(
                    info.get("description")
                    or parameter_description(
                        str(name),
                        annotation,
                        function_name=spec.name,
                        module_name=getattr(spec.func, "__module__", ""),
                    )
                )
                if info.get("default") is not None:
                    prop["default"] = cls._json_safe_value(info.get("default"))
                properties[str(name)] = prop
                if info.get("required", False):
                    required.append(str(name))
            else:
                properties[str(name)] = {
                    "type": "string",
                    "description": parameter_description(
                        str(name),
                        "Any",
                        function_name=spec.name,
                        module_name=getattr(spec.func, "__module__", ""),
                    ),
                }
                required.append(str(name))
        return {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        }

    @staticmethod
    def _openai_type_from_annotation(annotation: Any, default: Any = None) -> str:
        schema = MathToolDispatcher._openai_schema_from_annotation(annotation, default)
        return str(schema.get("type") or "string")

    @staticmethod
    def _openai_schema_from_annotation(
        annotation: Any,
        default: Any = None,
        *,
        parameter_name: str = "",
        function_name: str = "",
    ) -> JsonDict:
        """Map a Python annotation to the catalog's native JSON Schema."""

        return native_parameter_schema(
            annotation,
            default,
            parameter_name=parameter_name,
            function_name=function_name,
        )

    @staticmethod
    def _json_safe(value: Any) -> bool:
        try:
            json.dumps(value, ensure_ascii=False)
            return True
        except TypeError:
            return False

    @staticmethod
    def _json_safe_value(value: Any) -> Any:
        if isinstance(value, (str, int, float, bool)) or value is None:
            if isinstance(value, float) and not (float("-inf") < value < float("inf")):
                return str(value)
            return value
        if isinstance(value, dict):
            return {str(k): MathToolDispatcher._json_safe_value(v) for k, v in value.items()}
        if isinstance(value, (list, tuple, set)):
            return [MathToolDispatcher._json_safe_value(item) for item in value]
        if hasattr(value, "is_infinite") and getattr(value, "is_infinite", False):
            return str(value)
        if hasattr(value, "__float__"):
            try:
                number = float(value)
                if float("-inf") < number < float("inf"):
                    return number
            except Exception:
                pass
        return str(value)

    @staticmethod
    def _cache_key(tool_name: str, arguments: JsonDict) -> str:
        payload = {"tool_name": tool_name, "arguments": arguments}
        return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    @staticmethod
    def _normalize_result(value: Any) -> Any:
        if isinstance(value, (str, int, float, bool)) or value is None:
            if isinstance(value, float) and not (float("-inf") < value < float("inf")):
                return str(value)
            return value
        if isinstance(value, dict):
            return {str(k): MathToolDispatcher._normalize_result(v) for k, v in value.items()}
        if isinstance(value, (list, tuple, set)):
            return [MathToolDispatcher._normalize_result(item) for item in value]
        if hasattr(value, "is_infinite") and getattr(value, "is_infinite", False):
            return str(value)
        return str(value)

    @staticmethod
    def _infer_result_type(value: Any) -> str:
        if isinstance(value, bool):
            return "boolean"
        if isinstance(value, int):
            return "integer"
        if isinstance(value, float):
            return "number"
        if isinstance(value, str):
            return "symbolic_expression"
        if isinstance(value, list):
            return "list"
        if isinstance(value, dict):
            return "structured_result"
        if value is None:
            return "empty"
        return type(value).__name__

    @staticmethod
    def _build_registry(
        *,
        helper_llm: LocalGoalLLM | None = None,
        helper_timeout: float = 30.0,
        code_agent_llm: CodeAgentLLM | None = None,
        code_agent_timeout: float = 30.0,
        planner_tool: Any | None = None,
    ) -> dict[str, ToolSpec]:
        specs = [
            ToolSpec("compute_arithmetic", expression_tools.compute_arithmetic, "Exact arithmetic and power calculation.", ("expression", "arithmetic", "sympy_calculus")),
            ToolSpec("simplify_expression", expression_tools.simplify_expression, "Simplify one symbolic expression.", ("expression", "simplify", "sympy_calculus")),
            ToolSpec("expand_expression", expression_tools.expand_expression, "Expand products and powers.", ("expression", "expand", "polynomial")),
            ToolSpec("factor_expression", expression_tools.factor_expression, "Factor a symbolic expression.", ("expression", "factor", "polynomial", "sympy_polynomial")),
            ToolSpec("cancel_fraction", expression_tools.cancel_fraction, "Cancel common factors in a rational expression.", ("expression", "fraction", "rational")),
            ToolSpec("direct_substitution", expression_tools.direct_substitution, "Substitute values into an expression.", ("expression", "substitution")),
            ToolSpec("numeric_evaluate", expression_tools.numeric_evaluate, "Evaluate an expression numerically.", ("expression", "numeric")),
            ToolSpec("trig_value", trig_exp_log_tools.trig_value, "Exact trigonometric value.", ("trig", "sympy_calculus")),
            ToolSpec("expand_log", trig_exp_log_tools.expand_log, "Expand logarithms using log laws.", ("log", "expression")),
            ToolSpec("combine_log", trig_exp_log_tools.combine_log, "Combine logarithms using log laws.", ("log", "expression")),
            ToolSpec("solve_equation_expr", equation_tools.solve_equation_expr, "Solve a single equation left = right.", ("equation", "algebra", "sympy_calculus")),
            ToolSpec("solve_system", equation_tools.solve_system, "Solve a symbolic system of equations.", ("equation", "system", "linear_system")),
            ToolSpec("complete_square", equation_tools.complete_square, "Complete the square for a quadratic expression.", ("quadratic", "algebra")),
            ToolSpec("quadratic_discriminant", equation_tools.quadratic_discriminant, "Compute a quadratic discriminant.", ("quadratic", "algebra")),
            ToolSpec("limit_expr", calculus_tools.limit_expr, "Compute a symbolic limit.", ("limit", "calculus", "sympy_calculus")),
            ToolSpec("derivative", calculus_tools.derivative, "Compute an ordinary derivative.", ("derivative", "calculus", "sympy_calculus")),
            ToolSpec("partial_derivative", calculus_tools.partial_derivative, "Compute a partial derivative.", ("partial", "derivative", "calculus")),
            ToolSpec("hessian_matrix", calculus_tools.hessian_matrix, "Compute a Hessian matrix.", ("hessian", "extrema", "calculus")),
            ToolSpec("hessian_determinant", calculus_tools.hessian_determinant, "Compute the 2D Hessian determinant.", ("hessian", "extrema", "calculus")),
            ToolSpec("critical_points", calculus_tools.critical_points, "Solve first-order critical point equations.", ("critical", "extrema", "calculus")),
            ToolSpec("taylor_expand", calculus_tools.taylor_expand, "Taylor expansion around a point.", ("taylor", "series", "calculus")),
            ToolSpec("indefinite_integral", calculus_tools.indefinite_integral, "Compute an indefinite integral.", ("integral", "calculus", "sympy_calculus")),
            ToolSpec("definite_integral", calculus_tools.definite_integral, "Compute a definite integral.", ("integral", "calculus", "sympy_calculus")),
            ToolSpec("multiple_integral", calculus_tools.multiple_integral, "Compute an iterated multiple integral.", ("integral", "fubini", "calculus")),
            ToolSpec("series_sum", calculus_tools.series_sum, "Compute a symbolic series sum.", ("series", "calculus")),
            ToolSpec("lhopital_once", calculus_tools.lhopital_once, "Differentiate numerator and denominator once.", ("limit", "lhopital", "calculus")),
            ToolSpec("fourier_coefficients", fourier_tools.fourier_coefficients, "Compute Fourier coefficients on one period.", ("fourier", "series", "calculus")),
            ToolSpec("cosine_product_to_sum", fourier_tools.cosine_product_to_sum, "Apply cos(A)cos(B) product-to-sum.", ("fourier", "trig")),
            ToolSpec("determinant", linear_algebra_tools.determinant, "Compute determinant of a matrix.", ("matrix", "linear_algebra", "sympy_matrix")),
            ToolSpec("matrix_rank", linear_algebra_tools.matrix_rank, "Compute rank of a matrix.", ("matrix", "linear_algebra", "sympy_matrix")),
            ToolSpec("trace", linear_algebra_tools.trace, "Compute trace of a matrix.", ("matrix", "linear_algebra")),
            ToolSpec("inverse_matrix", linear_algebra_tools.inverse_matrix, "Compute inverse of a matrix.", ("matrix", "linear_algebra")),
            ToolSpec("rref", linear_algebra_tools.rref, "Compute reduced row echelon form.", ("matrix", "linear_system", "linear_algebra")),
            ToolSpec("eigenvalues", linear_algebra_tools.eigenvalues, "Compute eigenvalues.", ("matrix", "eigen", "linear_algebra")),
            ToolSpec("solve_linear_system_matrix", linear_algebra_tools.solve_linear_system_matrix, "Solve Ax=b.", ("matrix", "linear_system", "linear_algebra")),
            ToolSpec("combination_count", discrete_tools.combination_count, "Compute C(n,k).", ("combinatorics", "discrete", "sympy_combinatorics")),
            ToolSpec("permutation_count", discrete_tools.permutation_count, "Compute P(n,k).", ("combinatorics", "discrete")),
            ToolSpec("gcd_lcm", number_theory_tools.gcd_lcm, "Compute gcd and lcm.", ("number_theory", "abstract_algebra", "sympy_number_theory")),
            ToolSpec("modular_inverse", number_theory_tools.modular_inverse, "Compute modular inverse.", ("number_theory", "modular", "sympy_number_theory")),
            ToolSpec("solve_linear_congruence", number_theory_tools.solve_linear_congruence, "Solve a linear congruence.", ("number_theory", "modular")),
            ToolSpec("conditional_probability", probability_tools.conditional_probability, "Compute P(A|B).", ("probability", "probability_statistics")),
            ToolSpec("expectation_discrete", probability_tools.expectation_discrete, "Compute discrete expectation.", ("probability", "expectation")),
            ToolSpec("variance_discrete", probability_tools.variance_discrete, "Compute discrete variance.", ("probability", "variance")),
            ToolSpec("binomial_pmf", probability_tools.binomial_pmf, "Compute binomial probability mass.", ("probability", "distribution")),
            ToolSpec("poisson_pmf", probability_tools.poisson_pmf, "Compute Poisson probability mass.", ("probability", "distribution")),
            ToolSpec("sample_mean", statistics_tools.sample_mean, "Compute sample mean.", ("statistics", "regression")),
            ToolSpec("z_test_statistic", statistics_tools.z_test_statistic, "Compute one-sample z statistic.", ("statistics", "test")),
            ToolSpec("fisher_information", statistics_tools.fisher_information, "Compute observed Fisher information.", ("statistics", "information", "likelihood")),
            ToolSpec("ols_coefficients", regression_tools.ols_coefficients, "Compute OLS coefficients.", ("statistics", "regression", "linear_algebra")),
            ToolSpec("residue_at", complex_tools.residue_at, "Compute a complex residue.", ("complex", "residue", "sympy_residue")),
        ]
        registry = {spec.name: spec for spec in specs}
        if planner_tool is not None:
            registry["plan_solution_steps"] = ToolSpec(
                name="plan_solution_steps",
                func=planner_tool.plan_solution_steps,
                description=(
                    "Planning only. Generate a candidate sequence of unresolved mathematical "
                    "subtasks for the supplied original problem. Use this tool at the start of "
                    "solving or when the current route is blocked and a new complete path is "
                    "needed. Each returned step must be one bounded subtask. This tool does not "
                    "solve any step, calculate values, prove claims, verify results, choose or "
                    "call mathematical tools, or submit a final answer. Every step must include "
                    "a concrete GOAL naming one operation, an INPUT containing the exact "
                    "expressions/variables/conditions, an EXPECTED_OUTPUT naming one checkable "
                    "local result, and DEPENDENCIES containing only earlier step IDs. Vague "
                    "tasks such as analyze the problem, study properties, build a model, or "
                    "verify the result are rejected. Do not ask it to execute the problem or "
                    "return the answer; only request a candidate step plan."
                ),
                tags=("planning", "step_planning", "route_planning"),
                domains=("mathematics",),
                operations=("plan_steps",),
                input_schema={
                    "problem": {
                        "annotation": "str",
                        "required": True,
                        "description": (
                            "The complete original mathematics problem to plan. Preserve all "
                            "conditions, definitions, domains, constraints, and requested output. "
                            "Do not replace it with a vague topic label."
                        ),
                    },
                    "problem_spec": {
                        "annotation": "str",
                        "required": False,
                        "default": "",
                        "description": (
                            "Optional structured problem interpretation as text or a JSON string. "
                            "Use only extracted facts; do not add a solution or conclusion."
                        ),
                    },
                    "completed_steps": {
                        "annotation": "str",
                        "required": False,
                        "default": "",
                        "description": (
                            "Optional JSON string listing reusable completed local steps. Include "
                            "only accepted step_id, goal, input, and result records."
                        ),
                    },
                    "failed_steps": {
                        "annotation": "str",
                        "required": False,
                        "default": "",
                        "description": (
                            "Optional JSON string listing blocked or failed steps and the reason "
                            "they failed. Use this only when requesting a replacement path."
                        ),
                    },
                    "replan_reason": {
                        "annotation": "str",
                        "required": False,
                        "default": "",
                        "description": (
                            "Optional concise reason the previous path is unusable. Leave empty "
                            "for the first plan. Request a new complete path, not a patch to one "
                            "future step."
                        ),
                    },
                    "session_id": {
                        "annotation": "str",
                        "required": False,
                        "default": "",
                        "description": (
                            "Optional solving-session identifier. Reuse the same value for a "
                            "replan so the planner can continue its own isolated conversation."
                        ),
                    },
                },
                output_type="candidate_step_plan",
                reliability="model_assisted",
                timeout_seconds=120.0,
                cost_level="high",
            )
        if helper_llm is not None:
            registry["solve_local_goal"] = ToolSpec(
                name="solve_local_goal",
                func=helper_llm.solve_local_goal,
                description=(
                    "Use an independent math helper to solve one bounded, self-contained "
                    "local subproblem. The helper has exactly two internal tools: it may "
                    "call solve_code_agent for all numerical work, then call "
                    "submit_local_result; or it may submit a genuinely non-numeric local "
                    "conclusion directly. Provide only the single goal needed at the "
                    "current stage. Do not pass the full original problem or ask the "
                    "helper to solve or submit the entire problem."
                ),
                tags=("helper_llm", "local_reasoning", "subproblem", "fallback"),
                domains=("mathematics",),
                operations=("local_reasoning",),
                input_schema={
                    "local_goal": {
                        "annotation": "str",
                        "required": True,
                        "description": (
                            "The one and only local mathematical goal for the helper. It must be "
                            "self-contained and state all required expressions, variables, domains, "
                            "conditions, and the specific task. If any numerical work is needed, "
                            "the helper must delegate that work to its solve_code_agent tool. Do "
                            "not copy the full original problem or combine multiple consecutive "
                            "subproblems."
                        ),
                    },
                    "context": {
                        "annotation": "str",
                        "required": True,
                        "description": (
                            "The minimum local background required to solve the local goal. Include only "
                            "directly relevant known facts, symbol definitions, or prior results. Never copy "
                            "the full original problem. If no additional background is needed, write \"none\"."
                        ),
                    },
                    "expected_output": {
                        "annotation": "str",
                        "required": True,
                        "description": (
                            "The exact form and required contents of the local conclusion. For example: "
                            "\"return the bound and its conditions\", \"return the minimum integer with key "
                            "justification\", or \"return a lemma that can be used in the next step\". "
                            "For numeric goals, request the numeric value produced by the code tool. Do "
                            "not request the final answer to the entire problem."
                        ),
                    },
                },
                output_type="local_mathematical_result",
                reliability="model_assisted",
                timeout_seconds=max(1.0, float(helper_timeout)),
                cost_level="high",
            )
        if code_agent_llm is not None:
            registry["solve_code_agent"] = ToolSpec(
                name="solve_code_agent",
                func=code_agent_llm.solve_code_agent,
                description=(
                    "Use solve_code_agent only as a narrow numeric execution fallback. "
                    "The main agent must first reduce the current work to one bounded, "
                    "self-contained numeric target with all data, formulas, ranges, and "
                    "conditions supplied. A direct specialized deterministic math tool "
                    "always has priority; do not use this tool when such a tool matches. "
                    "Use this tool only for an integer or rational value, finite count or "
                    "enumeration, dynamic-programming or recurrence value, matrix numeric "
                    "value, graph count, or deterministic numerical check that Python can "
                    "actually compute. It writes and executes Python and returns the "
                    "observed local numeric result. It does not choose a model or method, "
                    "perform proofs, select theorems, derive symbolic formulas, interpret "
                    "underspecified goals, reason broadly, or solve the complete original "
                    "problem."
                ),
                tags=("code_agent", "python", "numeric_computation", "fallback"),
                domains=("mathematics",),
                operations=("numeric_computation", "finite_enumeration", "exact_count"),
                input_schema={
                    "local_goal": {
                        "annotation": "str",
                        "required": True,
                        "description": (
                            "The one local numeric computation to perform. It must be "
                            "self-contained and include all variables, ranges, formulas, "
                            "finite sets, matrices, graph definitions, recurrence data, "
                            "and boundary conditions needed by Python code. State one "
                            "numeric target only. Do not pass a proof task, a modelling "
                            "task, an underspecified request, or the full original problem."
                        ),
                    },
                    "context": {
                        "annotation": "str",
                        "required": True,
                        "description": (
                            "Minimum local background for the numeric computation. Include "
                            "only definitions and already accepted facts required to run "
                            "the computation. Do not ask the code agent to infer missing "
                            "mathematics. If no extra context is needed, write \"none\"."
                        ),
                    },
                    "expected_output": {
                        "annotation": "str",
                        "required": True,
                        "description": (
                            "The exact numeric result format required, such as an integer "
                            "count, rational expectation, determinant, number of spanning "
                            "trees, or finite enumeration total. It must describe one "
                            "local result, not the final answer to the original problem."
                        ),
                    },
                    "constraints": {
                        "annotation": "str",
                        "required": False,
                        "description": (
                            "Optional computational constraints: exact arithmetic, maximum "
                            "enumeration size, allowed libraries, timeout expectation, or "
                            "whether approximate numeric output is acceptable."
                        ),
                    },
                },
                output_type="local_numeric_code_result",
                reliability="model_assisted",
                timeout_seconds=max(1.0, float(code_agent_timeout)),
                cost_level="high",
            )
        for name, formula_spec in build_formula_catalog().items():
            if name in registry:
                current = registry[name]
                registry[name] = ToolSpec(
                    name=current.name,
                    func=current.func,
                    description=formula_spec.description,
                    tags=current.tags,
                    domains=current.domains or formula_spec.domains,
                    subfields=current.subfields or formula_spec.subfields,
                    operations=current.operations or formula_spec.operations,
                    input_schema=current.input_schema or formula_spec.input_schema,
                    output_type=current.output_type or formula_spec.output_type,
                    exposure=current.exposure,
                    reliability=current.reliability or formula_spec.reliability,
                    timeout_seconds=min(current.timeout_seconds, formula_spec.timeout_seconds),
                    cost_level=current.cost_level or formula_spec.cost_level,
                )
                continue
            registry[name] = ToolSpec(
                name=formula_spec.registry_name,
                func=formula_spec.func,
                description=formula_spec.description,
                tags=formula_spec.operations + formula_spec.domains + formula_spec.subfields,
                domains=formula_spec.domains,
                subfields=formula_spec.subfields,
                operations=formula_spec.operations,
                input_schema=formula_spec.input_schema,
                output_type=formula_spec.output_type,
                exposure=formula_spec.exposure,
                reliability=formula_spec.reliability,
                timeout_seconds=formula_spec.timeout_seconds,
                cost_level=formula_spec.cost_level,
            )
        return registry


