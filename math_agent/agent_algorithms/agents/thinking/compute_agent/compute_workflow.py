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
Execute a bounded and verifiable Python-based mathematical computation
for a local subproblem during mathematical reasoning.

This tool is designed for situations where the mathematical reasoning
requires an actual computation, enumeration, search, dynamic program,
or exact numerical verification that is inefficient, error-prone,
or impractical to perform manually.

IMPORTANT:
This tool does NOT replace mathematical reasoning or proof.
The output is computational evidence only.
A successful computation does not automatically prove a general theorem.
The caller must interpret the result and integrate it into the proof.

WHEN TO USE THIS TOOL DURING REASONING

This tool may be used at two different stages of mathematical reasoning:

1. Exploration stage

Use the tool during exploration when computation can help discover, test, or reject a promising mathematical direction before a proof is established.

Typical exploratory uses include:

- compute small cases to reveal a possible pattern;
- test a conjectured formula on bounded instances;
- search for counterexamples to a tentative claim;
- compare several candidate constructions or bounds;
- inspect extremal or boundary cases;
- enumerate small structures to understand what valid objects look like;
- generate numerical evidence that may suggest an invariant, recurrence, threshold, parity phenomenon, or structural lemma;
- determine whether a proposed proof direction is plausible before spending further reasoning effort on it.

Exploratory computation is allowed even when the exact mathematical claim is not yet known.

However, the caller must still formulate a concrete finite computational question such as:

- "Compute the optimum for n = 3,...,12 and report the sequence."
- "Search all cases up to n = 10 for a counterexample to this candidate inequality."
- "Enumerate all extremal configurations for this small instance and summarize the observed structure."

The result of exploratory computation is evidence for guiding subsequent reasoning. It must not be treated as a proof of a general statement.

2. Solution stage

Use the tool during an active solution when the reasoning has reached a specific bounded computational obligation whose result is needed to continue or verify the argument.

Typical solution-stage uses include:

- evaluate an explicitly defined recurrence or finite sum;
- carry out an exact enumeration required by the current argument;
- solve a finite-state dynamic program derived from the reasoning;
- check a proposed construction against all required finite conditions;
- verify boundary or exceptional cases left by a general proof;
- calculate an exact constant, count, residue, optimum, or finite table;
- independently check an intermediate result that is error-prone to calculate manually.

At this stage, the computation should serve the current proof state directly. The caller should specify what mathematical uncertainty or obligation the result is intended to resolve.

Choosing whether to call ComputeAgent

Before calling the tool, ask:

1. Is there a concrete finite computation whose result would materially help exploration or advance the current solution?
2. Would executing code be more reliable or efficient than performing the same calculation manually?
3. Can the computational objective be stated independently of the entire proof?

If yes, call ComputeAgent.

Do not postpone useful computation until the end of the solution. If a bounded computation can cheaply reject a false conjecture, expose a pattern, verify a difficult intermediate calculation, or choose between competing approaches, it is appropriate to use the tool immediately.

Do not call ComputeAgent merely because computation is possible. Use direct reasoning when computation would not meaningfully reduce uncertainty, advance the proof, or improve reliability.

USE THIS TOOL WHEN:

1. Exact finite enumeration is required:
   - counting valid configurations;
   - counting permutations or combinations;
   - counting graph structures;
   - counting arrangements under constraints;
   - enumerating subsets, tuples, sequences, partitions;
   - exhaustive search over a finite state space;
   - checking all cases for a small parameter range;
   - verifying boundary cases.

2. Dynamic programming or state-based computation is needed:
   - finite-state DP;
   - digit DP;
   - interval DP;
   - tree DP;
   - graph DP;
   - bitmask DP;
   - memoized recursive search;
   - shortest/longest path over finite states;
   - counting paths or transitions.

3. Algorithmic recurrence calculation is needed:
   - evaluating recursively defined sequences;
   - computing recurrence values for large indices;
   - testing conjectured formulas on initial cases;
   - matrix recurrence or transition-based computation.

4. Graph and combinatorial search is needed:
   - graph traversal;
   - connectivity checking;
   - matching/search problems;
   - Hamiltonian path/cycle search for small instances;
   - clique or independent set search for bounded graphs;
   - constraint satisfaction problems.

5. Modular arithmetic or exact arithmetic computation is needed:
   - computing large integers modulo m;
   - checking divisibility patterns;
   - Chinese remainder calculations;
   - exact rational arithmetic;
   - symbolic finite verification.

6. Counterexample or conjecture testing is needed:
   - searching for counterexamples within a finite range;
   - testing whether a conjectured statement fails;
   - checking small cases before attempting a proof;
   - validating a proposed construction.

7. Numerical verification is needed:
   - checking numerical behavior;
   - comparing candidate formulas;
   - testing optimization candidates;
   - verifying approximate calculations.

DO NOT USE THIS TOOL WHEN:

- The problem can be solved by direct mathematical reasoning;
- The task only requires algebraic manipulation;
- The task only requires explaining a known theorem;
- The computation is infinite or unbounded without a finite reduction;
- The result requires a proof rather than experimental evidence;
- The model can derive the result directly without enumeration or execution;
- The computation would only repeat obvious arithmetic.

The caller should first identify a precise finite computational subtask.
Do not send the entire mathematical proof as a computation task.

The computation should have:
- a clear mathematical objective;
- finite input space or bounded parameters;
- explicit correctness requirements;
- expected output format.

The computation result must be treated as evidence, not as a replacement for proof.
""".strip(),
        "parameters": {
            "type": "object",
            "description": """
A single bounded mathematical computation request.
The request should describe one specific computational subproblem,
not an entire mathematical proof.
""".strip(),
            "properties": {
                "problem": {
                    "type": "string",
                    "description": """
The complete original mathematical problem.

Include the full statement when the computation depends on
the original constraints, definitions, or mathematical objects.

This field provides the global mathematical context.
The computation should remain faithful to this original problem.
""".strip(),
                },
                "task": {
                    "type": "string",
                    "description": """
The specific finite computation that should be executed.

This must be a precise local computational objective.
It should identify the finite range, state space, input data,
or recurrence to be computed and the requested output.

Examples:
- Enumerate all valid permutations for n=10 and count those satisfying the condition.
- Compute the first 100 values of the recurrence and compare with the conjectured formula.
- Search all graphs with at most 8 vertices for a counterexample.
- Run a DP to count all paths satisfying the given constraints.
- Verify whether a proposed construction satisfies all finite conditions.

Do not provide vague requests such as:
'Help solve this problem'
or
'Find the answer'.

The task must specify exactly what should be computed.
""".strip(),
                },
                "context": {
                    "type": "string",
                    "description": """
Relevant mathematical context from the current reasoning.

Include:
- already established formulas;
- current conjectures;
- definitions introduced by the solver;
- candidate constructions;
- expected relationships;
- why this computation is needed.

This helps the computation agent align with the current proof direction.

Do not assume that information in this field is automatically true.
It is contextual guidance, not verified proof.
""".strip(),
                },
                "constraints": {
                    "type": "string",
                    "description": """
Requirements and verification constraints for the computation.

Specify:
- exactness requirements;
- parameter bounds;
- allowed algorithms if necessary;
- required cross-checks;
- expected output format;
- whether brute force, DP, symbolic computation,
  or modular arithmetic should be used.

Examples:
- Use exact integer arithmetic.
- Exhaustively enumerate all cases for n <= 12.
- Compare DP results with brute force on small cases.
- Do not use random sampling.
- Return a counterexample if one exists.
""".strip(),
                },
            },
            "required": ["problem", "task"],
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
    status = "success" if internal_status == "validated" else "error"
    stdout = str(value.get("stdout") or "")[:max_output_chars]
    stderr = str(value.get("stderr") or "")[:max_output_chars]
    result = str(value.get("result") or "").strip()[:max_output_chars]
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
            result=result,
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
        # Import lazily so package initialization stays cycle-free.
        from .compute_solver import ComputeSolver

        return ComputeSolver(client=self.client, config=self.config).solve(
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
    ) -> None:
        self.client = client
        self.config = config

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
        problem = str(request.get("problem") or "").strip()
        task = str(request.get("task") or "").strip()
        emit_runtime_event(
            "compute_tool_started",
            {
                "stage": "compute",
                "mode": "task",
                "problem": problem,
                "task": task,
                "context": str(request.get("context") or ""),
                "constraints": str(request.get("constraints") or ""),
            },
        )
        if not problem or not task:
            payload = _error_payload("problem_and_task_are_required")
            emit_runtime_event("compute_tool_failed", {"stage": "compute", **payload})
            return payload
        if self.client is None or self.config is None:
            payload = _error_payload("compute_client_not_configured")
            emit_runtime_event("compute_tool_failed", {"stage": "compute", **payload})
            return payload
        started = time.monotonic()
        try:
            result = ComputeWorkflow(client=self.client, config=self.config).run(
                problem=problem,
                task=task,
                done_when=str(request.get("constraints") or "").strip(),
                known_context=str(request.get("context") or "").strip(),
                round_number=0,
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
