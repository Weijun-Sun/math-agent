"""Workflow entry point for one bounded compute task."""

from __future__ import annotations

from dataclasses import dataclass
import re
import time
from collections.abc import Mapping
from typing import Any

from math_agent.agent_algorithms.state import emit_runtime_event

COMPUTE_AGENT_TOOL = {
    "type": "function",
    "function": {
        "name": "compute_agent",
        "description": """
Use this tool only for one already-defined, finite, deterministic computation
whose result is needed by the current solution: exact arithmetic, exhaustive
enumeration, recursion, dynamic programming, recurrence evaluation, or finite
graph/state search. The Reasoner owns the mathematics and must provide the
object, scope, and required output before calling. CodeAgent only writes and
runs Python in one persistent Thinking context, then repairs code after failure.

Do not call it to solve the original problem, discover a pattern, make a
conjecture, prove a claim, choose a mathematical method, explain meaning, or
run a second sanity check after an exact result already exists. Do not use Monte
Carlo or random simulation as a substitute for an exact contest answer. A finite
check is allowed only when that check itself is the explicit computational target.
Never paste the full contest statement. All four fields must be non-empty and
`task` must be directly executable. Preserve scope, ranges, boundaries, order,
multiplicity, direction, precision, and output format. Use NONE only when
context or constraints genuinely do not apply. For a finite search, state the
candidate, finite range, predicate, and required output explicitly.
""".strip(),
        "parameters": {
            "type": "object",
            "description": "Describe exactly one standalone finite computation. No code is run when a field is missing, empty, copied from the full problem, or asks for reasoning rather than computation; the request is returned to the Reasoner for repair.",
            "properties": {
                "problem": {
                    "type": "string",
                    "minLength": 1,
                    "description": "A short standalone specification of the computational object and input data only. Include definitions, domains, boundaries, direction/order, repetition rules, modulus, and target scale. Do not include the full contest statement or a proof request.",
                    "maxLength": 4000,
                },
                "task": {
                    "type": "string",
                    "minLength": 1,
                    "description": "The required coding task: state the exact object to enumerate, count, recurse, search, or evaluate; the full size/range; and the exact output. Do not say merely verify/check/solve, and do not replace the target with a small experiment.",
                    "maxLength": 6000,
                },
                "context": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Only local facts needed to interpret the computation and why its result is needed. Do not ask CodeAgent to judge a proof or conjecture. Mark unproved claims as hypotheses; use NONE only when no background is needed.",
                },
                "constraints": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Execution contract: exact versus approximate arithmetic, ranges/endpoints, ordered versus unordered counting, repetition, directed versus undirected relations, precision, and output limits. For a contest answer, state exact arithmetic. Use NONE only when no extra constraint applies.",
                },
            },
            "required": ["problem", "task", "context", "constraints"],
            "additionalProperties": False,
        },
    },
}


_EMPTY_TASK_MARKERS = {
    "none", "n/a", "na", "null", "unknown", "tbd", "待定", "无",
}
_NON_EXECUTABLE_TASK = re.compile(
    r"(?:找|寻找|发现|看看|观察|归纳).{0,24}(?:规律|模式)|"
    r"(?:提出|生成|猜测).{0,20}(?:猜想|公式)|"
    r"(?:选择|决定).{0,20}(?:算法|方法|路线)|"
    r"(?:证明|给出证明)(?:题目|结论|命题|原命题|该命题)?|"
    r"(?:find|discover|look\s+for|infer).{0,32}(?:pattern|conjecture)|"
    r"(?:propose|make|generate).{0,24}(?:conjecture|formula)|"
    r"(?:choose|decide).{0,24}(?:algorithm|method|approach)|"
    r"\bprove\s+(?:the|this|that)\b",
    re.IGNORECASE | re.DOTALL,
)
_VALIDATION_ONLY_TASK = re.compile(
    r"\A\s*(?:verify|validate|confirm|check|test|sanity[- ]check)\b",
    re.IGNORECASE,
)
_STOCHASTIC_CHECK_TASK = re.compile(
    r"\b(?:monte\s*[- ]?carlo|random\s+simulation|stochastic\s+estimate)\b",
    re.IGNORECASE,
)


def _request_contract_issue(fields: Mapping[str, str]) -> str:
    """Reject requests that are nonempty but still not compute contracts."""

    problem = str(fields.get("problem") or "").strip()
    task = str(fields.get("task") or "").strip()
    if problem.casefold() in _EMPTY_TASK_MARKERS:
        return "problem_is_placeholder"
    if task.casefold() in _EMPTY_TASK_MARKERS:
        return "task_is_placeholder"
    if _NON_EXECUTABLE_TASK.search(task):
        return "task_requests_reasoning_instead_of_computation"
    if task.casefold() in {
        "compute", "calculate", "check", "verify", "solve", "run code",
        "计算", "算一下", "检查", "验证", "求解", "写代码",
    }:
        return "task_has_no_executable_target"
    if _VALIDATION_ONLY_TASK.search(task) and not re.search(
        r"\b(?:enumerate|count|calculate|compute|evaluate|return|print|list|find)\b",
        task,
        flags=re.IGNORECASE,
    ):
        return "task_is_validation_not_computation"
    if _STOCHASTIC_CHECK_TASK.search(task) and re.search(
        r"\b(?:verify|validate|confirm|check|sanity|candidate|derived|exact)\b",
        f"{task}\n{fields.get('context', '')}\n{fields.get('constraints', '')}",
        flags=re.IGNORECASE,
    ):
        return "stochastic_validation_not_exact_computation"
    return ""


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
        from .compute_solver import PersistentComputeSolver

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
            any(
                value.lower().startswith(("we need solve", "let's solve", "let us solve"))
                and value.count("\n") >= 8
                for value in (problem, task)
            )
        )
        try:
            problem_limit = max(
                256, int(getattr(self.config, "compute_problem_max_chars", 4000))
            )
        except (TypeError, ValueError):
            problem_limit = 4000
        if len(problem) > problem_limit or len(task) > task_limit or transcript_like:
            payload = _error_payload(
                "compute_task_not_atomic",
                stderr=(
                    f"problem_chars={len(problem)} problem_limit={problem_limit}; "
                    f"task_chars={len(task)} task_limit={task_limit}; provide one "
                    "concise standalone finite computation through a new tool call"
                ),
            )
            emit_runtime_event("compute_tool_failed", {"stage": "compute", **payload})
            return payload
        contract_issue = _request_contract_issue(fields)
        if contract_issue:
            payload = _error_payload(
                "compute_task_not_executable",
                stderr=(
                    f"{contract_issue}; no code was executed. Return one complete "
                    "finite computation with explicit data, scope, method when "
                    "required, and output."
                ),
                remaining_obligations=[contract_issue],
            )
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
