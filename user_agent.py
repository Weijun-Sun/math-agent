"""Official solver entrypoint for the competition platform."""

from __future__ import annotations

import os
from typing import Any
from uuid import uuid4

from math_agent.agent_algorithms.agents.summarizer_agent import SummarizerAgent
from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.presentation import build_public_result_summary
from math_agent.agent_algorithms.state import (
    InternGraphState,
    initial_solve_state,
    render_trace,
)
from math_agent.agent_algorithms.workflow import build_workflow


class ReasoningAgent:
    """Public solver class used by the platform."""

    def __init__(
        self,
        client: Any,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        del args
        if not callable(getattr(client, "chat", None)):
            raise TypeError("ReasoningAgent requires a callable client.chat() method.")

        self.client = client
        self.config = kwargs.get("config") or AgentConfig()
        self.summarizer_agent = SummarizerAgent(
            client,
            max_tokens=int(self.config.summarizer_max_tokens),
            temperature=float(self.config.summarizer_temperature),
            thinking_mode=bool(self.config.summarizer_thinking_mode),
        )
        self.workflow = build_workflow(self)

    def solve(self, problem: str, metadata: dict) -> dict:
        idx = metadata.get("idx") if isinstance(metadata, dict) else None
        try:
            return self._solve(problem, metadata)
        except Exception as exc:  # noqa: BLE001
            return _error_result(
                idx,
                type(exc).__name__,
                str(exc),
                trace=[],
            )

    def _solve(self, problem: str, metadata: dict) -> dict:
        if not isinstance(metadata, dict):
            raise TypeError("metadata must be a dict provided by the platform.")

        graph_state = build_initial_graph_state(
            problem=problem,
            metadata=metadata,
            config=self.config,
        )
        run_id = str(graph_state["solve_state"].get("run_id") or "run_unknown")
        try:
            final_state = self.workflow.invoke(
                graph_state,
                config={
                    "recursion_limit": int(
                        getattr(self.config, "graph_recursion_limit", 200)
                    ),
                    "configurable": {"thread_id": run_id},
                },
            )
        except Exception as exc:  # noqa: BLE001
            return _error_result(
                _extract_idx(graph_state),
                type(exc).__name__,
                str(exc),
                trace=render_trace(graph_state.get("event_log", [])),
            )

        return normalize_final_state(final_state)


def build_initial_graph_state(
    problem: str,
    metadata: dict[str, Any],
    config: AgentConfig,
) -> InternGraphState:
    public_metadata = _sanitize_metadata(metadata)
    session_id = str(public_metadata.get("session_id") or _new_id("session"))
    run_id = str(public_metadata.get("run_id") or _new_id("run"))
    problem_id = str(
        public_metadata.get("problem_id")
        or public_metadata.get("idx")
        or "problem_unknown"
    )

    runtime_limits = dict(public_metadata)
    runtime_limits.setdefault("max_reroutes", 1)
    runtime_limits["max_reasoning_rounds"] = max(
        1,
        min(
            10,
            int(
                runtime_limits.get(
                    "max_reasoning_rounds",
                    config.max_reasoning_rounds,
                )
            ),
        ),
    )
    runtime_limits["problem_timeout_seconds"] = min(
        float(
            runtime_limits.get(
                "problem_timeout_seconds",
                config.problem_timeout_seconds,
            )
        ),
        float(config.problem_timeout_seconds),
    )
    runtime_limits.setdefault(
        "max_model_request_failures",
        config.max_model_request_failures,
    )
    module_switches = _module_switches(public_metadata, config)
    runtime_limits["module_switches"] = module_switches

    solve_state = initial_solve_state(runtime_limits, session_id=session_id)
    solve_state.update(
        {
            "problem": problem,
            "run_id": run_id,
            "problem_id": problem_id,
            "original_problem": problem,
            "identity": {
                "problem_id": problem_id,
                "run_id": run_id,
                "session_id": session_id,
            },
            "graph_version": 1,
        }
    )

    return {
        "problem": problem,
        "metadata": dict(public_metadata),
        "session_id": session_id,
        "solve_state": solve_state,
        "event_log": [
            {
                "event_id": "event_00001",
                "node": "input",
                "stage": "input",
                "event_type": "problem_received",
                "content": {
                    "idx": public_metadata.get("idx", 0),
                    "problem": problem,
                },
            }
        ],
    }


def normalize_final_state(final_state: dict[str, Any]) -> dict[str, Any]:
    idx = _extract_idx(final_state)
    trace = render_trace(final_state.get("event_log", []))
    final_response = str(final_state.get("final_response", "") or "").strip()
    if not final_response or final_response.upper() == "UNKNOWN":
        return _error_result(
            idx,
            "RuntimeError",
            "Workflow finished without a valid final answer.",
            trace=trace,
        )

    structured_result = final_state.get("structured_result")
    if not isinstance(structured_result, dict):
        structured_result = {
            "final_answer": final_response,
            "answer": final_response,
            "source": "workflow",
        }

    return {
        "idx": idx,
        "status": "success",
        "final_response": final_response,
        "trace": trace,
        "result_summary": build_public_result_summary(structured_result),
    }


def _error_result(
    idx: Any,
    error_type: str,
    message: str,
    *,
    trace: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "idx": idx,
        "status": "error",
        "final_response": "求解失败，未能生成有效答案。",
        "error": {
            "type": str(error_type or "RuntimeError"),
            "message": str(message or "Workflow failed."),
        },
        "trace": trace,
    }


def _extract_idx(state: dict[str, Any]) -> Any:
    metadata = state.get("metadata")
    if isinstance(metadata, dict) and "idx" in metadata:
        return metadata.get("idx")

    solve_state = state.get("solve_state")
    if isinstance(solve_state, dict):
        for key in ("idx", "problem_id"):
            if key in solve_state:
                return solve_state.get(key)

    return None


def _sanitize_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    forbidden_keys = {
        "answer",
        "answers",
        "final_answer",
        "gold_answer",
        "ground_truth",
        "judger",
        "judge",
        "solution",
        "reference_solution",
        "standard_answer",
    }
    return {
        str(key): value
        for key, value in dict(metadata).items()
        if str(key).strip().lower() not in forbidden_keys
    }


def _module_switches(metadata: dict[str, Any], config: AgentConfig) -> dict[str, bool]:
    modules = {
        "problem_extraction": "enable_problem_extraction",
        "skill_context": "enable_skill_context",
        "skill_routing": "enable_skill_routing",
        "reasoning": "enable_reasoning",
        "reasoning_verification": "enable_reasoning_verification",
        "coverage_checker": "enable_coverage_checker",
        "answer_formatter": "enable_answer_formatter",
        "summarizer": "enable_summarizer",
        "recover": "enable_recover",
    }
    switches: dict[str, bool] = {}
    for module_name, config_name in modules.items():
        enabled = bool(getattr(config, config_name, True))
        if f"enable_{module_name}" in metadata:
            enabled = _bool_value(metadata.get(f"enable_{module_name}"), enabled)
        if _env_flag(f"DISABLE_{module_name.upper()}"):
            enabled = False
        if _env_flag(f"ENABLE_{module_name.upper()}"):
            enabled = True
        switches[module_name] = enabled
    return switches


def _env_flag(name: str) -> bool:
    return str(os.environ.get(name) or "").strip().lower() in {"1", "true", "yes", "on"}


def _bool_value(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "on"}:
        return True
    if text in {"0", "false", "no", "off"}:
        return False
    return default


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


__all__ = ["ReasoningAgent"]
