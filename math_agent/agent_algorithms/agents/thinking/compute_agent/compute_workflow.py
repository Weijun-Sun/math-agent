"""Workflow entry point for one bounded compute task."""

from __future__ import annotations

from dataclasses import dataclass
import time
from collections.abc import Mapping
from typing import Any

from math_agent.agent_algorithms.state import emit_runtime_event

COMPUTE_AGENT_TOOL = {
    "type": "function",
    "function": {
        "name": "compute_agent",
        "description": """
Use this tool for one concrete finite computation that materially advances the
current solution: exact enumeration/counting, optimization, finite graph/path
search, DP, recurrence, digit search, or bounded counterexample search. Give the
complete executable target, not a guessed answer, arbitrary smaller substitute,
proof request, plan, or reasoning transcript. The CodeAgent directly writes and
runs Python in one persistent Thinking context; it patches only if execution
fails, then returns the executed stdout. Fill all four fields with non-empty
strings and write NONE when context or extra constraints do not apply.

Do not use it for definitions, short arithmetic, or unbounded claims. Preserve
the original target scale, ranges, boundaries, direction/order, repetition rules
and exactness requirements. Keep `task` as a concise executable imperative.
""".strip(),
        "parameters": {
            "type": "object",
            "description": "Describe one concrete finite computation, not the whole solution. All four strings must be non-empty; write NONE when no extra context or constraints apply.",
            "properties": {
                "problem": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Original problem or exact relevant fragment. Preserve definitions, variables, domains, quantifiers, open/closed boundaries, direction/order, repetition rules, modulus, and full target scale. Never replace the instance with a guessed smaller one.",
                },
                "task": {
                    "type": "string",
                    "minLength": 1,
                    "description": "The single finite obligation to execute. State exactly what to enumerate, count, optimize, search, recurse, or evaluate, including the complete size/range, desired output, and unresolved reasoning step. A small case is supplementary and cannot replace the original target.",
                    "maxLength": 6000,
                },
                "context": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Local background needed to interpret the task: definitions, derived formulas, candidate claims, and the uncertainty being checked. Mark unproved claims as hypotheses; write NONE only when no local background is needed.",
                },
                "constraints": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Extra execution requirements: exact/approximate arithmetic, ranges, endpoints, ordered/unordered counting, directed/undirected relations, repetition, and time/output limits. Write NONE only when there are no extra constraints.",
                },
            },
            "required": ["problem", "task", "context", "constraints"],
            "additionalProperties": False,
        },
    },
}


def _error_payload(
    reason: str,
    *,
    stderr: str = "",
    execution_time: float = 0.0,
    result: str = "",
    stdout: str = "",
    returncode: int | None = None,
    validation_summary: str = "",
    remaining_obligations: list[str] | None = None,
) -> dict[str, Any]:
    """Return the stable external protocol for every failed tool request."""

    reason_text = str(reason or "compute_tool_failed")
    diagnostic = str(result or "").strip() or f"COMPUTE_ERROR: {reason_text}"
    return {
        "status": "error",
        "result": diagnostic,
        "stdout": str(stdout or ""),
        "stderr": str(stderr or ""),
        "execution_time": float(execution_time or 0.0),
        "returncode": returncode,
        "rejection_reason": reason_text,
        "validation_summary": str(validation_summary or reason_text),
        "remaining_obligations": list(remaining_obligations or [reason_text]),
    }


def _as_obligations(value: Any, fallback: str) -> list[str]:
    if isinstance(value, (list, tuple, set)):
        return [str(item) for item in value if str(item).strip()]
    if value is None or not str(value).strip():
        return [fallback]
    return [str(value)]


def _as_elapsed(value: Any, fallback: float) -> float:
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return max(0.0, float(fallback))


def _normalize_workflow_result(
    value: Any,
    *,
    max_output_chars: int,
    fallback_elapsed: float,
) -> dict[str, Any]:
    """Convert internal solver output into the public tool response contract."""

    if not isinstance(value, Mapping):
        return _error_payload(
            "compute_workflow_returned_invalid_result",
            stderr=f"expected mapping, got {type(value).__name__}",
            execution_time=fallback_elapsed,
        )

    reason = str(value.get("rejection_reason") or "").strip()
    internal_status = str(value.get("status") or "").strip().lower()
    status = (
        "success"
        if internal_status in {"executed", "validated"}
        else "error"
    )
    stdout = str(value.get("stdout") or "")[:max_output_chars]
    stderr = str(value.get("stderr") or "")[:max_output_chars]
    result = str(value.get("result") or "").strip()[:max_output_chars]
    if status == "success":
        validation = value.get("validation")
        validation_status = (
            str(validation.get("status", "")).upper()
            if isinstance(validation, Mapping)
            else ""
        )
        contradictory = (
            bool(reason) or bool(value.get("timed_out"))
            or value.get("returncode") not in (None, 0)
            or (
                internal_status == "executed"
                and value.get("execution_ok") is not True
            )
            or value.get("execution_ok") is False
            or bool(value.get("remaining_obligations"))
            or (
                internal_status == "validated"
                and validation_status not in ("", "PASS")
            )
            or result.upper() in {"UNRESOLVED", "COMPUTE_ERROR", "FAILED"}
        )
        if contradictory:
            status = "error"
            reason = reason or "compute_workflow_contradictory_success"
    if status == "error" and not reason:
        reason = "compute_workflow_unresolved"
    if status == "success" and not result and not stdout.strip():
        status = "error"
        reason = "compute_workflow_success_without_result"
    if status == "error":
        return _error_payload(
            reason,
            stderr=stderr,
            execution_time=_as_elapsed(value.get("elapsed_seconds"), fallback_elapsed),
            result="",
            stdout=stdout,
            returncode=value.get("returncode"),
            validation_summary=str(value.get("validation_summary") or reason),
            remaining_obligations=_as_obligations(
                value.get("remaining_obligations"), reason
            ),
        )
    return {
        "status": "success",
        "result": result or stdout.strip(),
        "stdout": stdout,
        "stderr": stderr,
        "execution_time": _as_elapsed(
            value.get("elapsed_seconds"), fallback_elapsed
        ),
        "returncode": value.get("returncode"),
        "rejection_reason": "",
        "validation_summary": str(value.get("validation_summary") or ""),
        "remaining_obligations": _as_obligations(
            value.get("remaining_obligations"), ""
        ) if value.get("remaining_obligations") else [],
    }


@dataclass(slots=True)
class ComputeWorkflow:
    """Run the compute stages through the concrete solver implementation."""

    client: Any
    config: Any

    def run(
        self,
        *,
        problem: str,
        task: str,
        done_when: str = "",
        known_context: str = "",
        round_number: int = 0,
        remaining_seconds: float | None = None,
    ) -> dict[str, Any]:
        # One production path: direct coding, sandbox execution, and repair in
        # the same Thinking context. There is no modeling or verifier stage.
        from .persistent_solver import PersistentComputeSolver

        return PersistentComputeSolver(client=self.client, config=self.config).solve(
            problem=problem,
            task=task,
            done_when=done_when,
            known_context=known_context,
            round_number=round_number,
            remaining_seconds=remaining_seconds,
        )


class ComputeAgentTool:
    """External adapter that accepts only structured compute tasks."""

    def __init__(
        self,
        *,
        client: Any | None = None,
        config: Any | None = None,
        deadline_at: float | None = None,
    ) -> None:
        self.client = client
        self.config = config
        self.deadline_at = deadline_at

    def execute(self, request: Any) -> dict[str, Any]:
        if not isinstance(request, dict):
            request = {}
        try:
            return self._execute_task(request)
        except Exception as exc:
            payload = _error_payload(
                f"compute_tool_exception:{type(exc).__name__}",
                stderr=str(exc),
            )
            try:
                emit_runtime_event("compute_tool_failed", {"stage": "compute", **payload})
            except Exception:
                pass
            return payload

    def _execute_task(self, request: dict[str, Any]) -> dict[str, Any]:
        fields = {
            name: str(request.get(name) or "").strip()
            for name in ("problem", "task", "context", "constraints")
        }
        problem = fields["problem"]
        task = fields["task"]
        missing = [name for name, value in fields.items() if not value]
        if missing:
            payload = _error_payload(
                "missing_tool_parameters",
                stderr=(
                    f"missing or empty fields: {', '.join(missing)}; "
                    "no code was executed"
                ),
                remaining_obligations=[f"provide non-empty {name}" for name in missing],
            )
            payload["missing_parameters"] = missing
            emit_runtime_event("compute_tool_failed", {"stage": "compute", **payload})
            return payload
        emit_runtime_event(
            "compute_tool_started",
            {
                "stage": "compute",
                "mode": "task",
                "problem": problem,
                "task": task,
                "context": fields["context"],
                "constraints": fields["constraints"],
            },
        )
        if self.client is None or self.config is None:
            payload = _error_payload("compute_client_not_configured")
            emit_runtime_event("compute_tool_failed", {"stage": "compute", **payload})
            return payload
        try:
            task_limit = max(
                256, int(getattr(self.config, "compute_task_max_chars", 6000))
            )
        except (TypeError, ValueError):
            task_limit = 6000
        transcript_like = (
            task.lower().startswith(("we need solve", "let's solve", "let us solve"))
            and task.count("\n") >= 8
        )
        if len(task) > task_limit or transcript_like:
            payload = _error_payload(
                "compute_task_not_atomic",
                stderr=(
                    f"task_chars={len(task)} limit={task_limit}; provide one concise "
                    "finite executable obligation through the native tool call"
                ),
            )
            emit_runtime_event("compute_tool_failed", {"stage": "compute", **payload})
            return payload
        started = time.monotonic()
        remaining_seconds = (
            max(0.0, float(self.deadline_at) - time.monotonic())
            if self.deadline_at is not None
            else None
        )
        try:
            result = ComputeWorkflow(client=self.client, config=self.config).run(
                problem=problem,
                task=task,
                done_when=fields["constraints"],
                known_context=fields["context"],
                round_number=0,
                remaining_seconds=remaining_seconds,
            )
        except Exception as exc:
            payload = _error_payload(
                f"compute_workflow_exception:{type(exc).__name__}",
                stderr=str(exc),
                execution_time=round(time.monotonic() - started, 3),
            )
            emit_runtime_event("compute_tool_failed", {"stage": "compute", **payload})
            return payload
        try:
            max_output_chars = max(
                1, int(getattr(self.config, "compute_max_output_chars", 20000))
            )
        except (TypeError, ValueError):
            max_output_chars = 20000
        payload = _normalize_workflow_result(
            result,
            max_output_chars=max_output_chars,
            fallback_elapsed=round(time.monotonic() - started, 3),
        )
        internal_events = (
            list(result.get("events") or []) if isinstance(result, Mapping) else []
        )
        emit_runtime_event(
            "compute_tool_completed"
            if payload["status"] == "success"
            else "compute_tool_failed",
            {
                "stage": "compute",
                "task": task,
                **payload,
                "internal_events": internal_events,
            },
        )
        return payload


__all__ = ["COMPUTE_AGENT_TOOL", "ComputeAgentTool", "ComputeWorkflow"]
