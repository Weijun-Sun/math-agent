from __future__ import annotations

from dataclasses import dataclass
import inspect
import json
import re
from copy import deepcopy
from typing import Any, Callable

<<<<<<< HEAD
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
from math_agent.mathmcp.code_agent import (
    CodeAgentLLM,
    SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS,
    SOLVE_CODE_AGENT_TOOL_DESCRIPTION,
)
from math_agent.mathmcp.helper_llm import (
    LocalGoalLLM,
    SOLVE_LOCAL_GOAL_PARAMETER_DESCRIPTIONS,
    SOLVE_LOCAL_GOAL_TOOL_DESCRIPTION,
)
=======
from math_agent.math_tools import (
    advanced_math_tools,
    calculus_tools,
    discrete_tools,
    equation_tools,
    expression_tools,
    fourier_tools,
    linear_algebra_tools,
    probability_tools,
    statistics_tools,
    trig_exp_log_tools,
)
from math_agent.math_tools.tool_catalog import build_formula_catalog
from math_agent.rule_tools import rule_solvers
from math_agent.math_tools.common.runtime import run_with_timeout
from math_agent.mathmcp.helper_llm import LocalGoalLLM
from math_agent.verification.discrete import verify_discrete_tool_result
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)


JsonDict = dict[str, Any]


def _set_union_from_json(sets: list[list[Any]]) -> set[Any]:
    return discrete_tools.set_union(*sets)


def _set_intersection_from_json(sets: list[list[Any]]) -> set[Any]:
    return discrete_tools.set_intersection(*sets)


def _gcd_lcm_from_json(numbers: list[int]) -> dict[str, int]:
    return discrete_tools.gcd_lcm(*numbers)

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
    error_code: str = ""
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
            "error_code": self.error_code,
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
    ) -> None:
        self.timeout = timeout
        self.helper_llm = helper_llm
        self.registry = self._build_registry(
            helper_llm=helper_llm,
            helper_timeout=helper_timeout,
        )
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
            self._validate_signature(spec.func, arguments)
        except TypeError as exc:
            return self._failure(
                request_id,
                tool_name,
                "invalid_arguments",
                f"invalid arguments: {exc}",
                cache_key=cache_key,
            )

        result = run_with_timeout(spec.func, kwargs=arguments, timeout=min(self.timeout, spec.timeout_seconds))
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
        verification = verify_discrete_tool_result(tool_name, arguments, normalized_result)
        if verification.get("applicable") and not verification.get("valid"):
            return self._failure(
                request_id,
                tool_name,
                "invalid_tool_result",
                str(verification.get("reason") or "discrete-tool invariant check failed"),
                cache_key=cache_key,
            )
        result_status = "llm_returned" if spec.reliability == "model_assisted" else "success"
        evidence = f"executed:{tool_name}"
        if verification.get("applicable"):
            evidence += ";verified:discrete"
        execution_result = ToolExecutionResult(
            request_id=request_id,
            tool_name=tool_name,
            status=result_status,
            result=normalized_result,
            error="",
            result_type=self._infer_result_type(normalized_result),
            evidence=evidence,
            retryable=False,
            error_type="",
            message="",
            cached=False,
            cache_key=cache_key,
        )
<<<<<<< HEAD
        # Do not cache failed model-assisted calls. A planner/helper/code
        # agent must be able to make a fresh request after a timeout or an
        # unparsable response; caching that failure would make retry useless.
        # Model-assisted idempotency is scoped by problem/Step/Attempt in the
        # harness transaction layer. A dispatcher-global cache could leak a
        # Helper answer across independent solving contexts.
        if spec.reliability != "model_assisted":
            self._result_cache[cache_key] = deepcopy(execution_result)
=======
        self._result_cache[cache_key] = deepcopy(execution_result)
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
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
                "arguments": spec.input_schema or self._signature_hint(spec.func),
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

    def local_tool_registry(self):
        """Return the MCP-inspired in-process registry for this dispatcher.

        The existing dispatcher remains the execution implementation used by
        the solver.  This adapter exposes the same registered callables through
        the standardized local Definition/Request/Result boundary, so callers
        do not need to maintain a second tool catalog.
        """

        from math_agent.tool_protocol.adapters import registry_from_math_dispatcher

        return registry_from_math_dispatcher(self)

    def local_tool_definitions(self) -> list[JsonDict]:
        """List tool definitions using the local protocol's MCP-shaped form."""

        return self.local_tool_registry().list_tools()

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
            error_code=MathToolDispatcher._canonical_error_code(error_type),
            message=message,
            cached=False,
            cache_key=cache_key,
        )

    @staticmethod
    def _canonical_error_code(error_type: str) -> str:
        return {
            "tool_not_allowed": "TOOL_NOT_FOUND",
            "tool_not_active": "TOOL_NOT_ACTIVE",
            "tool_is_internal": "ACTION_NOT_ALLOWED",
            "arguments_must_be_object": "INVALID_ARGUMENTS",
            "arguments_must_be_json_serializable": "INVALID_ARGUMENTS",
            "invalid_arguments": "INVALID_ARGUMENTS",
            "tool_failed_or_timed_out": "TOOL_EXECUTION_FAILED",
        }.get(str(error_type or "").strip().lower(), "TOOL_EXECUTION_FAILED")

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

    @staticmethod
    def _signature_hint(func: Callable[..., Any]) -> JsonDict:
        hint = {}
        for name, param in inspect.signature(func).parameters.items():
            if param.default is inspect._empty:
                hint[name] = "required"
            else:
                hint[name] = MathToolDispatcher._json_safe_value(param.default)
        return hint

    @classmethod
    def _openai_tool(cls, spec: ToolSpec) -> JsonDict:
        return {
            "type": "function",
            "function": {
                "name": spec.name,
                "description": spec.description,
                "parameters": cls._openai_parameters(spec),
            },
        }

    @classmethod
    def _openai_parameters(cls, spec: ToolSpec) -> JsonDict:
        raw_schema = spec.input_schema or cls._signature_hint(spec.func)
        if not isinstance(raw_schema, dict):
            raw_schema = {}
        properties: dict[str, Any] = {}
        required: list[str] = []
        for name, info in raw_schema.items():
            if isinstance(info, dict):
                prop_type = cls._openai_type_from_annotation(info.get("annotation"), info.get("default"))
                prop: dict[str, Any] = {"type": prop_type}
                if info.get("description"):
                    prop["description"] = str(info["description"])
                if info.get("default") is not None:
                    prop["default"] = cls._json_safe_value(info.get("default"))
                if prop_type == "array":
                    prop.setdefault("items", {"type": "string"})
                properties[str(name)] = prop
                if info.get("required", False):
                    required.append(str(name))
            else:
                properties[str(name)] = {"type": "string"}
                required.append(str(name))
        return {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        }

    @staticmethod
    def _openai_type_from_annotation(annotation: Any, default: Any = None) -> str:
        annotation_text = str(annotation or "").lower()
        if isinstance(default, bool) or "bool" in annotation_text:
            return "boolean"
        if isinstance(default, int) and not isinstance(default, bool):
            return "integer"
        if isinstance(default, float):
            return "number"
        if isinstance(default, (list, tuple, set)) or any(token in annotation_text for token in ("list", "tuple", "set", "array")):
            return "array"
        if isinstance(default, dict) or any(token in annotation_text for token in ("dict", "mapping", "object")):
            return "object"
        if isinstance(default, (int, float)) or any(token in annotation_text for token in ("int", "float", "decimal", "fraction", "number")):
            return "number" if "float" in annotation_text or "number" in annotation_text or isinstance(default, float) else "integer"
        return "string"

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
    ) -> dict[str, ToolSpec]:
        specs = [
            ToolSpec("rule_solve_by_priority", rule_solvers.solve_problem_by_priority, "Run deterministic rule solvers in a given priority order. Use only when the problem is a direct standard computation.", ("rule_solver", "deterministic", "simple_residue", "elementary_calculus", "linear_algebra_symbolic", "number_theory_arithmetic", "combinatorics_counting")),
            ToolSpec("rule_simple_residue", lambda problem, subject="complex_analysis": rule_solvers.solve_problem_by_rule(problem, "simple_residue", subject), "Direct residue solver for parseable complex-analysis residue questions.", ("rule_solver", "simple_residue", "residue", "complex", "sympy_residue")),
            ToolSpec("rule_elementary_calculus", lambda problem, subject="calculus": rule_solvers.solve_problem_by_rule(problem, "elementary_calculus", subject), "Direct solver for parseable elementary derivative, integral, or limit questions.", ("rule_solver", "elementary_calculus", "calculus", "limit", "derivative", "integral")),
            ToolSpec("rule_linear_algebra_symbolic", lambda problem, subject="linear_algebra": rule_solvers.solve_problem_by_rule(problem, "linear_algebra_symbolic", subject), "Direct solver for parseable determinant, rank, trace, or eigenvalue questions.", ("rule_solver", "linear_algebra_symbolic", "matrix", "linear_algebra", "sympy_matrix")),
            ToolSpec("rule_number_theory_arithmetic", lambda problem, subject="number_theory": rule_solvers.solve_problem_by_rule(problem, "number_theory_arithmetic", subject), "Direct solver for parseable gcd, modular inverse, CRT, phi, and modular powers.", ("rule_solver", "number_theory_arithmetic", "number_theory", "modular", "crt")),
            ToolSpec("rule_combinatorics_counting", lambda problem, subject="combinatorics": rule_solvers.solve_problem_by_rule(problem, "combinatorics_counting", subject), "Direct solver for parseable combinations, permutations, simple probability, and expectation.", ("rule_solver", "combinatorics_counting", "combinatorics", "probability")),
            ToolSpec("rule_finite_field_generator_count", lambda problem, subject="abstract_algebra": rule_solvers.solve_problem_by_rule(problem, "finite_field_generator_count", subject), "Direct solver for finite-field extension generator counts.", ("rule_solver", "finite_field_generator_count", "abstract_algebra", "finite_field")),
            ToolSpec("rule_cyclic_group_generator_count", lambda problem, subject="abstract_algebra": rule_solvers.solve_problem_by_rule(problem, "cyclic_group_generator_count", subject), "Direct solver for cyclic group generator counts.", ("rule_solver", "cyclic_group_generator_count", "abstract_algebra", "group")),
            ToolSpec("rule_zn_unit_count", lambda problem, subject="abstract_algebra": rule_solvers.solve_problem_by_rule(problem, "zn_unit_count", subject), "Direct solver for unit counts in Z/nZ.", ("rule_solver", "zn_unit_count", "abstract_algebra", "ring")),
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
<<<<<<< HEAD
            ToolSpec(
                "graph_spanning_tree_count",
                discrete_tools.graph_spanning_tree_count,
                "Compute an exact Matrix-Tree report for K_n with deleted edges.",
                ("graph", "spanning_tree", "matrix_tree", "discrete"),
            ),
            ToolSpec("gcd_lcm", number_theory_tools.gcd_lcm, "Compute gcd and lcm.", ("number_theory", "abstract_algebra", "sympy_number_theory")),
            ToolSpec("modular_inverse", number_theory_tools.modular_inverse, "Compute modular inverse.", ("number_theory", "modular", "sympy_number_theory")),
            ToolSpec("solve_linear_congruence", number_theory_tools.solve_linear_congruence, "Solve a linear congruence.", ("number_theory", "modular")),
=======
            ToolSpec("gcd_lcm", discrete_tools.gcd_lcm, "Compute gcd and lcm.", ("number_theory", "discrete", "sympy_number_theory")),
            ToolSpec("modular_inverse", discrete_tools.modular_inverse, "Compute modular inverse.", ("number_theory", "modular", "sympy_number_theory")),
            ToolSpec("solve_linear_congruence", discrete_tools.solve_linear_congruence, "Solve a linear congruence.", ("number_theory", "modular")),
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
            ToolSpec("conditional_probability", probability_tools.conditional_probability, "Compute P(A|B).", ("probability", "probability_statistics")),
            ToolSpec("expectation_discrete", probability_tools.expectation_discrete, "Compute discrete expectation.", ("probability", "expectation")),
            ToolSpec("variance_discrete", probability_tools.variance_discrete, "Compute discrete variance.", ("probability", "variance")),
            ToolSpec("binomial_pmf", probability_tools.binomial_pmf, "Compute binomial probability mass.", ("probability", "distribution")),
            ToolSpec("poisson_pmf", probability_tools.poisson_pmf, "Compute Poisson probability mass.", ("probability", "distribution")),
            ToolSpec("sample_mean", statistics_tools.sample_mean, "Compute sample mean.", ("statistics", "regression")),
            ToolSpec("z_test_statistic", statistics_tools.z_test_statistic, "Compute one-sample z statistic.", ("statistics", "test")),
            ToolSpec("ols_coefficients", statistics_tools.ols_coefficients, "Compute OLS coefficients.", ("statistics", "regression", "linear_algebra")),
            ToolSpec("residue_at", advanced_math_tools.residue_at, "Compute a complex residue.", ("complex", "residue", "sympy_residue")),
        ]
        registry = {spec.name: spec for spec in specs}
        discrete_adapters: dict[str, Callable[..., Any]] = {
            "set_union": _set_union_from_json,
            "set_intersection": _set_intersection_from_json,
            "gcd_lcm": _gcd_lcm_from_json,
        }
        for name in discrete_tools.__all__:
            if name in registry and name not in discrete_adapters:
                continue
            function = discrete_adapters.get(name, getattr(discrete_tools, name))
            registry[name] = ToolSpec(
                name=name,
                func=function,
                description=f"Deterministic discrete-mathematics tool: {name}.",
                tags=("discrete", "discrete_math", name),
                domains=("discrete_math",),
                operations=(name,),
            )
        if helper_llm is not None:
            registry["solve_local_goal"] = ToolSpec(
                name="solve_local_goal",
                func=helper_llm.solve_local_goal,
<<<<<<< HEAD
                description=SOLVE_LOCAL_GOAL_TOOL_DESCRIPTION,
=======
                description=(
                    "Solve one bounded, self-contained local mathematical subproblem "
                    "with a helper LLM. Do not pass the full original problem."
                ),
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
                tags=("helper_llm", "local_reasoning", "subproblem", "fallback"),
                domains=("mathematics",),
                operations=("local_reasoning",),
                input_schema={
                    "local_goal": {
                        "annotation": "str",
                        "required": True,
<<<<<<< HEAD
                        "description": SOLVE_LOCAL_GOAL_PARAMETER_DESCRIPTIONS["local_goal"],
                    },
                    "context": {
                        "annotation": "str",
                        "required": True,
                        "description": SOLVE_LOCAL_GOAL_PARAMETER_DESCRIPTIONS["context"],
                    },
                    "expected_output": {
                        "annotation": "str",
                        "required": True,
                        "description": SOLVE_LOCAL_GOAL_PARAMETER_DESCRIPTIONS["expected_output"],
=======
                        "description": "A self-contained local mathematical subproblem with all needed expressions and conditions.",
                    },
                    "context": {
                        "annotation": "str",
                        "default": "",
                        "description": "Only minimal local background; never the full original problem.",
                    },
                    "expected_output": {
                        "annotation": "str",
                        "default": "local mathematical conclusion",
                        "description": "The desired form of the local conclusion.",
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
                    },
                },
                output_type="local_mathematical_result",
                reliability="model_assisted",
                timeout_seconds=max(1.0, float(helper_timeout)),
                cost_level="high",
            )
<<<<<<< HEAD
        if code_agent_llm is not None:
            registry["solve_code_agent"] = ToolSpec(
                name="solve_code_agent",
                func=code_agent_llm.solve_code_agent,
                description=SOLVE_CODE_AGENT_TOOL_DESCRIPTION,
                tags=("code_agent", "python", "numeric_computation", "fallback"),
                domains=("mathematics",),
                operations=("numeric_computation", "finite_enumeration", "exact_count"),
                input_schema={
                    "local_goal": {
                        "annotation": "str",
                        "required": True,
                        "description": SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS["local_goal"],
                    },
                    "context": {
                        "annotation": "str",
                        "required": True,
                        "description": SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS["context"],
                    },
                    "expected_output": {
                        "annotation": "str",
                        "required": True,
                        "description": SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS["expected_output"],
                    },
                    "constraints": {
                        "annotation": "str",
                        "required": False,
                        "description": SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS["constraints"],
                    },
                },
                output_type="local_numeric_code_result",
                reliability="model_assisted",
                timeout_seconds=max(1.0, float(code_agent_timeout)),
                cost_level="high",
            )
=======
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
        for name, formula_spec in build_formula_catalog().items():
            if name in registry:
                current = registry[name]
                registry[name] = ToolSpec(
                    name=current.name,
                    func=current.func,
                    description=current.description,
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


