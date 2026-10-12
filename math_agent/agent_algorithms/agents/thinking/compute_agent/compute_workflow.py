"""Workflow entry point for one bounded compute task."""

from __future__ import annotations

from dataclasses import dataclass
import time
from collections.abc import Mapping
from typing import Any

from math_agent.agent_algorithms.state import emit_runtime_event

COMPUTE_TOOL_FIELDS = ("problem", "task", "output_spec", "constraints")

COMPUTE_AGENT_TOOL = {
    "type": "function",
    "function": {
        "name": "compute_agent",
        "description": """
compute_agent writes and runs Python code for you.

Call compute_agent whenever writing and running code can obtain useful information or
perform a computation more efficiently, reliably, or at larger scale than
continued reasoning. You may call it at any stage of solving. The reason for
calling may be exploration, verification, pattern investigation, proof
assistance, candidate checking, simulation, search, or final calculation.

However, before calling compute_agent, you must translate your need into one
self-contained computational task that can be directly implemented and executed
in Python.

The request sent to compute_agent must be understandable and executable using only
the current request itself. Do not rely on the original problem statement,
previous reasoning steps, conversation history, or hidden context. Include all
necessary definitions, formulas, input data, variables, initial values, domains,
ranges, and conditions required for execution.

Do not send your high-level purpose as the task. Convert it into a concrete
computation first.

Do not call compute_agent for conceptual, definitional, semantic, or proof-level
verification. Verification is suitable only after it has been converted into
an explicit executable check over defined data, formulas, predicates, or a
bounded domain.

Invalid task examples:
- "Explore the pattern of this sequence."
- "Discover the formula."
- "Verify whether this conjecture is true."
- "Verify whether these two mathematical concepts are equivalent."
- "Check whether this proof is logically valid."
- "Find a good method."
- "Prove this statement."

Valid task examples:
- "Compute the first 1000 terms of the sequence defined by ... and return the values."
- "Enumerate all integers n in [1,10000] satisfying ... and return all matches."
- "For every n in [1,10000], compute L(n) and R(n), and return all n where they differ."
- "For every x in the finite set S, evaluate the defined predicates P(x) and Q(x), and return all mismatches."
- "Run 200000 simulations of the specified random process and return the sample mean and variance."

Use exactly four non-empty fields:

- `problem`: The complete computational object, including all definitions,
  input data, parameters, and initial conditions needed to execute the task.
- `task`: The specific computation, enumeration, search, simulation, or numerical
  operation to perform.
- `output_spec`: The exact values, records, counts, tables, solutions, or other
  data you want returned.
- `constraints`: Required bounds, precision, exactness, termination conditions,
  ordering, randomness settings, or execution restrictions.

The four fields together must define a complete executable task. A programmer
who sees only these four fields should be able to write the code without asking
for missing information.

You do not need to specify the implementation algorithm. compute_agent may choose
an appropriate method, such as brute force, recursion, dynamic programming,
graph search, numerical computation, symbolic computation, optimization, or
simulation.

compute_agent returns computational results only. You interpret the results and
decide how they affect the solution.

If any field is missing, ambiguous, depends on hidden context, or describes a
reasoning goal instead of an executable computation, do not call compute_agent.
""".strip(),
        "parameters": {
            "type": "object",
            "description": "Four non-empty fields for one compute_agent request.",
            "properties": {
                "problem": {
                    "type": "string",
                    "minLength": 1,
                    "description": (
                        "The complete computational object, including all definitions, "
                        "input data, parameters, and initial conditions needed to "
                        "execute the task."
                    ),
                },
                "task": {
                    "type": "string",
                    "minLength": 1,
                    "description": (
                        "The specific computation, enumeration, search, simulation, "
                        "or numerical operation to perform."
                    ),
                },
                "output_spec": {
                    "type": "string",
                    "minLength": 1,
                    "description": (
                        "The exact values, records, counts, tables, solutions, or "
                        "other data to return."
                    ),
                },
                "constraints": {
                    "type": "string",
                    "minLength": 1,
                    "description": (
                        "Required bounds, precision, exactness, termination conditions, "
                        "ordering, randomness settings, or execution restrictions."
                    ),
                },
            },
            "required": ["problem", "task", "output_spec", "constraints"],
        },
    },
}

def _request_contract_issue(fields: Mapping[str, str]) -> str:
    """Return an issue only when a required field is empty."""

    for name in COMPUTE_TOOL_FIELDS:
        if not str(fields.get(name) or "").strip():
            return f"{name}_is_empty"
    return ""


def _canonical_request_fields(request: Mapping[str, Any]) -> dict[str, str]:
    """Normalize the four fields used by compute_agent and ignore everything else."""

    return {
        name: str(request.get(name) or "").strip()
        for name in COMPUTE_TOOL_FIELDS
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


def _workflow_timing(value: Mapping[str, Any]) -> dict[str, Any]:
    """Keep the atomic-task timing from the internal solver in the public result."""

    return {
        "parent_remaining_seconds": value.get("parent_remaining_seconds"),
        "task_budget_seconds": value.get("task_budget_seconds"),
        "completed_after_parent_deadline": bool(
            value.get("completed_after_parent_deadline")
        ),
    }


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
        payload = _error_payload(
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
        tool_message = str(value.get("tool_message") or "").strip()
        if tool_message:
            payload["tool_message"] = tool_message
        payload.update(_workflow_timing(value))
        return payload
    payload = {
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
    payload.update(_workflow_timing(value))
    return payload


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
        output_spec: str = "",
        known_context: str = "",
        round_number: int = 0,
        remaining_seconds: float | None = None,
    ) -> dict[str, Any]:
        # One production path: direct coding, sandbox execution, and repair in
        # the same Thinking context. There is no modeling or verifier stage.
        from .compute_solver import PersistentComputeSolver

        return PersistentComputeSolver(client=self.client, config=self.config).solve(
            problem=problem,
            task=task,
            done_when=done_when,
            output_spec=output_spec,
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
        fields = _canonical_request_fields(request)
        problem = fields["problem"]
        task = fields["task"]
        contract_issue = _request_contract_issue(fields)
        if contract_issue:
            missing = [name for name, value in fields.items() if not value]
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
        if self.client is None or self.config is None:
            payload = _error_payload("compute_client_not_configured")
            emit_runtime_event("compute_tool_failed", {"stage": "compute", **payload})
            return payload
        emit_runtime_event(
            "compute_tool_started",
            {
                "stage": "compute",
                "mode": "task",
                "problem": problem,
                "task": task,
                "output_spec": fields["output_spec"],
                "constraints": fields["constraints"],
            },
        )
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
                output_spec=fields["output_spec"],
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
