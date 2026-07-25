from __future__ import annotations

"""Competition entrypoint and solver assembly.

The official runner imports ``ReasoningAgent`` from this file. Keep that
external contract stable; place the real parsing, routing, tool execution,
MathMCP state control, verification, and answer compilation inside
``math_agent``.
"""

import importlib
import json
import os
import traceback
from dataclasses import dataclass, replace
from typing import Any, Mapping

from math_agent.agent_algorithms.drt_math.config import AgentConfig


DEFAULT_ALGORITHM = "drt_math"
ENV_ALGORITHM = "MATH_AGENT_ALGORITHM"


@dataclass(frozen=True)
class _SolverSpec:
    """Declarative description of an available online solving algorithm."""

    name: str
    version: str
    target: str
    description: str = ""
    config_overrides: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class _EntryConfig:
    """Settings for the competition entry layer only."""

    algorithm: str = DEFAULT_ALGORITHM
    fail_softly: bool = True
    emit_algorithm_info: bool = True


_ALGORITHM_REGISTRY: dict[str, _SolverSpec] = {
    "drt_math": _SolverSpec(
        name="drt_math",
        version="1.0",
        target="math_agent.agent_algorithms.drt_math.solver:ReasoningAgent",
        description="Dynamic Routing and Tool-augmented Math reasoning workflow.",
    ),
    "baseline": _SolverSpec(
        name="baseline",
        version="1.0",
        target="math_agent.agent_algorithms.drt_math.solver:ReasoningAgent",
        description="Minimal fallback mode with rules, dynamic tools, and verifier disabled.",
        config_overrides={
            "enable_rules": False,
            "enable_dynamic_tools": False,
            "enable_verifier": False,
            "policy_sample_times": 1,
            "max_rounds": 1,
            "max_tool_rounds": 0,
            "max_tool_calls_per_round": 1,
        },
    ),
    "drt_solver": _SolverSpec(
        name="drt_solver",
        version="1.0",
        target="math_agent.agent_algorithms.drt_math.solver:DRTMathSolver",
        description="Compatibility wrapper around the DRT-Math solver object.",
    ),
}

_ALGORITHM_ALIASES: dict[str, str] = {
    "default": "drt_math",
    "drt": "drt_math",
    "drtmath": "drt_math",
    "mathmcp": "drt_math",
    "mcp": "drt_math",
    "solver": "drt_solver",
    "simple": "baseline",
    "base": "baseline",
}

_COMPAT_EXPORTS: dict[str, tuple[str, str]] = {
    "DRTMathSolver": ("math_agent.agent_algorithms.drt_math.solver", "DRTMathSolver"),
    "SimpleAgent": ("math_agent.agent_algorithms.drt_math.solver", "SimpleAgent"),
    "MathGraphState": ("math_agent.schemas", "MathGraphState"),
    "MathState": ("math_agent.schemas", "MathState"),
    "ParsedProblem": ("math_agent.schemas", "ParsedProblem"),
    "ProblemPart": ("math_agent.schemas", "ProblemPart"),
    "RouteDecision": ("math_agent.schemas", "RouteDecision"),
    "SolveState": ("math_agent.schemas", "SolveState"),
    "VerificationResult": ("math_agent.schemas", "VerificationResult"),
}


def _load_object(target: str) -> Any:
    module_name, _, object_name = target.partition(":")
    if not module_name or not object_name:
        raise ValueError(f"Invalid solver target: {target}")
    module = importlib.import_module(module_name)
    return getattr(module, object_name)


def _as_config(config: AgentConfig | Mapping[str, Any] | None) -> AgentConfig:
    if config is None:
        return AgentConfig()
    if isinstance(config, AgentConfig):
        return config
    if isinstance(config, Mapping):
        allowed = set(AgentConfig.__dataclass_fields__)
        filtered = {key: value for key, value in config.items() if key in allowed}
        return AgentConfig(**filtered)
    raise TypeError("config must be AgentConfig, mapping, or None")


def _normalize_algorithm_name(value: str | None) -> str:
    cleaned = (value or DEFAULT_ALGORITHM).strip().lower().replace("-", "_")
    return _ALGORITHM_ALIASES.get(cleaned, cleaned)


def _select_algorithm(requested: str | None, entry_config: _EntryConfig) -> str:
    return _normalize_algorithm_name(requested or os.environ.get(ENV_ALGORITHM) or entry_config.algorithm)


def _build_solver(client: Any, config: AgentConfig, spec: _SolverSpec) -> Any:
    solver_class = _load_object(spec.target)
    solver_config = config
    if spec.config_overrides:
        solver_config = replace(config, **dict(spec.config_overrides))
    return solver_class(client=client, config=solver_config)


def _json_safe(value: Any) -> Any:
    try:
        return json.loads(json.dumps(value, ensure_ascii=False, default=str))
    except Exception:  # noqa: BLE001 - final output must stay serializable.
        return str(value)


class ReasoningAgent:
    """Official competition-facing agent.

    This class is deliberately only an assembly and safety boundary. It accepts
    the platform ``client``, chooses the configured solver, delegates solving,
    then normalizes the returned record so ``final_response`` is always present.
    """

    def __init__(
        self,
        client: Any,
        config: AgentConfig | Mapping[str, Any] | None = None,
        entry_config: _EntryConfig | Mapping[str, Any] | None = None,
        algorithm: str | None = None,
        **_: Any,
    ) -> None:
        self.client = client
        self.config = _as_config(config)
        self.entry_config = self._as_entry_config(entry_config)
        self.algorithm_name = _select_algorithm(algorithm, self.entry_config)
        self.algorithm_spec = self._get_algorithm_spec(self.algorithm_name)
        self.algorithm_version = self.algorithm_spec.version
        self.algorithm_description = self.algorithm_spec.description
        # The selected algorithm is fixed for this agent instance. ``solve``
        # only delegates to this assembled solver and never reselects one.
        self._solver = _build_solver(self.client, self.config, self.algorithm_spec)

    def solve(self, problem: str, metadata: dict | None = None) -> dict:
        runtime_metadata = dict(metadata or {})
        try:
            result = self._solver.solve(problem, runtime_metadata)
        except Exception as exc:  # noqa: BLE001 - one failed problem must not break the batch.
            if not self.entry_config.fail_softly:
                raise
            result = self._fallback_result(exc)

        normalized = self._normalize_result(result)
        if self.entry_config.emit_algorithm_info:
            normalized["algorithm_name"] = self.algorithm_name
            normalized["algorithm_version"] = self.algorithm_version
            normalized["algorithm_description"] = self.algorithm_description
            normalized["trace"] = self._prepend_entry_trace(normalized.get("trace", []))
        return _json_safe(normalized)

    @classmethod
    def available_algorithms(cls) -> list[str]:
        return sorted(_ALGORITHM_REGISTRY)

    @staticmethod
    def _as_entry_config(config: _EntryConfig | Mapping[str, Any] | None) -> _EntryConfig:
        if config is None:
            return _EntryConfig()
        if isinstance(config, _EntryConfig):
            return config
        if isinstance(config, Mapping):
            allowed = set(_EntryConfig.__dataclass_fields__)
            filtered = {key: value for key, value in config.items() if key in allowed}
            return _EntryConfig(**filtered)
        raise TypeError("entry_config must be EntryConfig, mapping, or None")

    @staticmethod
    def _get_algorithm_spec(algorithm: str) -> _SolverSpec:
        spec = _ALGORITHM_REGISTRY.get(algorithm)
        if spec is None:
            available = ", ".join(sorted(_ALGORITHM_REGISTRY))
            raise ValueError(f"Unsupported algorithm '{algorithm}'. Available: {available}")
        return spec

    @staticmethod
    def _normalize_result(result: Any) -> dict:
        if not isinstance(result, dict):
            return {
                "final_response": str(result).strip() or "UNKNOWN",
                "structured_result": {},
                "trace": [{"step": "entry_normalize", "content": "solver returned a non-dict result"}],
            }

        normalized = dict(result)
        final_response = normalized.get("final_response", "")
        if not isinstance(final_response, str):
            final_response = str(final_response)
        normalized["final_response"] = final_response.strip() or "UNKNOWN"

        trace = normalized.get("trace", [])
        normalized["trace"] = trace if isinstance(trace, list) else [trace]

        structured_result = normalized.get("structured_result", {})
        normalized["structured_result"] = structured_result if isinstance(structured_result, dict) else {}
        return normalized

    def _prepend_entry_trace(self, trace: list[Any]) -> list[Any]:
        return [
            {
                "step": "entry_select_algorithm",
                "content": {
                    "algorithm": self.algorithm_name,
                    "version": self.algorithm_version,
                    "target": self.algorithm_spec.target,
                },
            },
            *trace,
        ]

    def _fallback_result(self, exc: Exception) -> dict:
        return {
            "final_response": "UNKNOWN",
            "structured_result": {
                "source": "entry_fallback",
                "confidence": 0.0,
                "metadata": {
                    "algorithm": self.algorithm_name,
                    "algorithm_version": self.algorithm_version,
                    "error": f"{type(exc).__name__}: {exc}",
                },
            },
            "trace": [
                {
                    "step": "entry_error",
                    "content": {
                        "algorithm": self.algorithm_name,
                        "algorithm_version": self.algorithm_version,
                        "error_type": type(exc).__name__,
                        "message": str(exc),
                        "traceback": traceback.format_exc(limit=8),
                    },
                }
            ],
        }

    def __getattr__(self, name: str) -> Any:
        return getattr(self._solver, name)


def _install_legacy_class_helpers() -> None:
    """Expose old class-level test helpers without wrapping the entry class."""

    implementation_class = _load_object(_ALGORITHM_REGISTRY[DEFAULT_ALGORITHM].target)
    for name, value in implementation_class.__dict__.items():
        if not name.startswith("_") or name.startswith("__"):
            continue
        if hasattr(ReasoningAgent, name):
            continue
        setattr(ReasoningAgent, name, value)


def __getattr__(name: str) -> Any:
    if name in _COMPAT_EXPORTS:
        module_name, object_name = _COMPAT_EXPORTS[name]
        value = getattr(importlib.import_module(module_name), object_name)
        globals()[name] = value
        return value
    raise AttributeError(name)


_install_legacy_class_helpers()


__all__ = [
    "AgentConfig",
    "ReasoningAgent",
]
