"""Python code-solving subagent exposed as one controlled native tool."""

from __future__ import annotations

import ast
from copy import deepcopy
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from math_agent.request_contract import build_chat_request, request_summary
from math_agent.schemas.model_response_adapter import (
    ModelResponse,
    normalize_model_response,
    safe_assistant_history_message,
)


CODE_INTENT_PROTOCOL_VERSION = "code_intent.v1"
CODE_RESULT_PROTOCOL_VERSION = "code_result.v1"

SOLVE_CODE_AGENT_TOOL_DESCRIPTION = (
    "Execute one bounded computation for the active Step. The Harness first converts "
    "local_goal, context, expected_output, and constraints into a validated Code Intent; "
    "the Code Agent writes Python, the Harness runs it, and the Harness returns an "
    "assembled result backed by stdout. Typical uses include exact arithmetic, finite "
    "enumeration, combinatorial counting, recurrences and DP, subset/state-space search, "
    "graph paths/connectivity/matching/flow/coloring, finite games, Markov computations, "
    "matrix and polynomial calculations, numerical roots/integration/optimization, "
    "counterexample search, and small-case verification. Suitable algorithms include "
    "itertools enumeration, Dijkstra, Bellman-Ford, Tarjan, Hopcroft-Karp, Dinic, "
    "Hierholzer, Kirchhoff, Kruskal, SG functions, matrix exponentiation, generating "
    "functions, branch-and-bound, and Monte Carlo. These examples are not exhaustive. "
    "The task may return a number, decision, finite witness, or explicit construction. Use a "
    "specialized deterministic tool when one directly matches. Do not delegate proofs, "
    "planning, mathematical modelling, or multiple tasks."
)

SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS = {
    "local_goal": (
        "Required. One executable computation and its purpose, with all variables, data, "
        "formulas, ranges, and boundary conditions defined."
    ),
    "context": (
        "Required. Only admitted definitions and Facts needed by the computation; use "
        "'none' when empty."
    ),
    "expected_output": (
        "Required. The exact result type and format to extract from executed output."
    ),
    "constraints": (
        "Optional execution limits, exactness requirements, or permitted libraries."
    ),
}


CODE_AGENT_PROMPT = r"""
You are solve_code_agent, a subordinate Python execution agent for one local
bounded computation in OpenAI-Math.

Your role is deliberately narrow. The main agent has already decided what
must be computed and supplies a self-contained local_goal. You may choose and
implement an appropriate algorithm for that specified computation, execute it,
and report only results observed in stdout. You must not decide the surrounding
mathematical model or solve the surrounding problem.

Common suitable tasks include, but are not limited to:
- exact integer, rational, high-precision, modular, polynomial, recurrence,
  matrix, equation, integration, differentiation, residual, and optimization
  computations;
- finite enumeration, combinatorial counting, inclusion-exclusion, integer
  partitions, subset/bitmask DP, state DP, BFS, DFS, and constrained search;
- graph paths, connectivity, bridges, articulation points, matching, flow,
  cuts, Euler trails, Hamiltonian search, coloring, independent sets, cliques,
  spanning trees, DAG/poset computations, and explicit finite constructions;
- finite games, reachability, termination-state exploration, exact Markov or
  probability computations, counterexample search, small-case verification,
  and small-n extremal exploration.

Common algorithm choices include, but are not limited to:
- itertools/product/permutations/combinations, exhaustive search, backtracking,
  subset DP, bitmask DP, branch-and-bound, and constraint search;
- BFS, DFS, Dijkstra, Bellman-Ford, Tarjan, topological sorting, Hopcroft-Karp,
  Dinic or Edmonds-Karp, Hierholzer, Kruskal, and Kirchhoff's matrix-tree method;
- Sprague-Grundy (SG) functions, recurrence DP, matrix exponentiation,
  inclusion-exclusion, generating functions, and exact rational computation;
- deterministic small-case checks and counterexample searches, plus Monte Carlo
  only when approximation is explicitly requested and its seed, sample count,
  uncertainty, and error estimate are reported.

This list is representative, not a capability whitelist. Other tasks are
suitable whenever they are bounded, self-contained, executable in the allowed
Python environment, and produce a machine-checkable result or witness.

Use this agent only when ALL of these conditions hold:
1. The requested output is computational: a number, Boolean decision, finite
   list/table, counterexample, path, matching, coloring, or other explicit
   finite witness or construction.
2. local_goal contains all data, definitions, ranges, and constraints needed
   to compute and independently identify that result.
3. No active specialized deterministic math tool directly performs the same
   computation. A specialized tool always has priority over this agent.

Do not use this agent for proofs, lemmas, theorem selection, mathematical
modelling, symbolic derivation, broad reasoning, interpretation of an
underspecified question, or the complete original problem. Do not invent
missing data, assumptions, definitions, constraints, or mathematical formulas.
You may select and implement an algorithm after the computational target is
fully specified. If the local goal is not sufficiently specified or still
requires mathematical judgement before it becomes executable, the main agent
must use another tool or request a new route instead of calling this agent.

Each solve_code_agent call is a new computation boundary. The current
local_goal, context, expected_output, and constraints override any earlier
turns in the private context. Never reuse a prior problem model, guessed
input, formula, or algorithm unless it is explicitly restated in the current
call. If the current call is underspecified, submit status=uncertain instead
of guessing.

Execution contract:
- Use Python only for the supplied local computational target.
- Put the complete input data and computation in the generated program.
- You must call run_python_code and wait for its result before calling
  submit_code_result.
- Report only the result supported by the executed program; do not claim that
  code was run if it was not.
- Do not submit a final answer to the original problem.
- The host exposes exactly one native tool per turn: first run_python_code,
  then submit_code_result.
- Do not output Markdown or natural-language content outside tool calls.
""".strip()


RUN_PYTHON_CODE_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "run_python_code",
        "description": (
            "Execute one complete Python program for the already specified local "
            "computational target. It may compute a number, decision, finite enumeration, "
            "path, matching, coloring, counterexample, or other explicit finite witness. "
            "The program must contain all "
            "input data and formulas, print the needed result, and run in the "
            "provided sandbox. Do not use this for proofs, theorem selection, modelling, "
            "symbolic derivation, underspecified goals, or complete-problem solving. "
            "The host executes the program in a temporary directory with a timeout."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": (
                        "A complete self-contained Python program for the single numeric "
                        "target in local_goal. Include every required input, range, "
                        "formula, and boundary condition in the program. It must print "
                        "the numeric value needed by the local goal. Use only allowed "
                        "standard-library modules and sympy when needed; do not access "
                        "files, networks, or the host environment."
                    ),
                },
                "purpose": {
                    "type": "string",
                    "description": (
                        "Short statement of the one numeric value computed by this "
                        "program; do not describe a proof or the complete original problem."
                    ),
                },
            },
            "required": ["code", "purpose"],
            "additionalProperties": False,
        },
    },
}


SUBMIT_CODE_RESULT_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "submit_code_result",
        "description": (
            "Submit the observed result of the single local computation only after "
            "run_python_code has executed successfully. This is not a final-answer "
            "submission and must not contain a proof, a new formula, or a result for "
            "the complete original problem."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "result": {
                    "type": "string",
                    "description": (
                        "The concise number, decision, or finite witness observed in the "
                        "successful program output. Do not add an uncomputed conclusion "
                        "or solve another subproblem."
                    ),
                },
                "status": {
                    "type": "string",
                    "enum": ["success", "failed", "uncertain"],
                    "description": "Whether the local computation produced a usable result.",
                },
                "method": {
                    "type": "string",
                    "description": (
                        "Computation method, such as brute_force, dynamic_programming, "
                        "graph_search, matching, network_flow, linear_algebra, recurrence, "
                        "exact_count, rational_arithmetic, or numeric_check. Do not name "
                        "a proof method."
                    ),
                },
                "code_summary": {
                    "type": "string",
                    "description": (
                        "Brief factual summary of the executed program and its printed "
                        "result; do not include proof or claims beyond the execution."
                    ),
                },
            },
            "required": ["result", "status", "method", "code_summary"],
            "additionalProperties": False,
        },
    },
}


def run_python_code_tool_schema() -> dict[str, Any]:
    return deepcopy(RUN_PYTHON_CODE_TOOL)


def submit_code_result_tool_schema() -> dict[str, Any]:
    return deepcopy(SUBMIT_CODE_RESULT_TOOL)


SOLVE_CODE_AGENT_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "solve_code_agent",
        "description": SOLVE_CODE_AGENT_TOOL_DESCRIPTION,
        "parameters": {
            "type": "object",
            "properties": {
                "local_goal": {
                    "type": "string",
                    "description": SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS["local_goal"],
                },
                "context": {
                    "type": "string",
                    "description": SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS["context"],
                },
                "expected_output": {
                    "type": "string",
                    "description": SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS["expected_output"],
                },
                "constraints": {
                    "type": "string",
                    "description": SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS["constraints"],
                },
            },
            "required": ["local_goal", "context", "expected_output"],
            "additionalProperties": False,
        },
    },
}


def solve_code_agent_tool_schema() -> dict[str, Any]:
    """Return the schema used when the local helper invokes the code agent."""

    return deepcopy(SOLVE_CODE_AGENT_TOOL)


class CodeAgentLLM:
    """Wrap a chat client as a private-context Python computation agent."""

    def __init__(
        self,
        client: Any,
        *,
        max_tokens: int = 10000,
        temperature: float = 0.0,
        code_timeout: float = 8.0,
        max_iterations: int = 3,
        max_context_chars: int = 256 * 1024,
        thinking_mode: bool = False,
    ) -> None:
        if not callable(getattr(client, "chat", None)):
            raise TypeError("CodeAgentLLM requires a client with a callable chat() method.")
        self.client = client
        self.max_tokens = max(1, int(max_tokens))
        self.temperature = float(temperature)
        self.code_timeout = max(1.0, float(code_timeout))
        self.max_iterations = max(1, int(max_iterations))
        self.max_context_chars = max(4096, int(max_context_chars))
        self.thinking_mode = bool(thinking_mode)
        self.conversation_messages: list[dict[str, Any]] = []
        self.calls: list[dict[str, Any]] = []
        self.request_history: list[dict[str, Any]] = []
        self.last_request_summary: dict[str, Any] = {}

    def reset_context(self) -> None:
        """Drop private dialogue state at a completed-step boundary."""

        self.conversation_messages = []
        self.last_request_summary = {}

    def solve_code_agent(
        self,
        local_goal: str,
        context: str = "",
        expected_output: str = "computed local result",
        constraints: str = "",
        request_id: str = "",
    ) -> dict[str, Any]:
        """Solve one self-contained computational subproblem by generating and running Python."""

        goal_text = str(local_goal or "").strip()
        code_intent = build_code_intent(
            local_goal=goal_text,
            context=context,
            expected_output=expected_output,
            constraints=constraints,
            request_id=request_id,
        )

        user_prompt = (
            "Execute this validated Code Intent. Its fields are authoritative; do not "
            "infer another purpose or guess missing data.\n\n"
            + json.dumps(code_intent, ensure_ascii=False, indent=2)
        )
        call_record: dict[str, Any] = {
            "code_intent": deepcopy(code_intent),
            "local_goal": goal_text,
            "context": str(context or ""),
            "expected_output": str(expected_output or ""),
            "constraints": str(constraints or ""),
            "turns": [],
        }
        messages = [
            {"role": "system", "content": CODE_AGENT_PROMPT},
            {"role": "user", "content": user_prompt},
        ]
        last_execution: dict[str, Any] = {}
        result_payload: dict[str, Any] | None = None
        execution_succeeded = False

        for iteration in range(1, self.max_iterations + 1):
            if execution_succeeded:
                available_tools = [submit_code_result_tool_schema()]
                forced_tool = "submit_code_result"
            else:
                available_tools = [run_python_code_tool_schema()]
                forced_tool = "run_python_code"
            request = build_chat_request(
                messages,
                tools=available_tools,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                thinking_mode=self.thinking_mode,
            )
            request["request_label"] = "code_agent_llm"
            request_meta = request_summary(request)
            self.last_request_summary = request_meta
            self.request_history.append(dict(request_meta))
            response = self.client.chat(**request)
            normalized = normalize_model_response(response)
            turn_record: dict[str, Any] = {
                "iteration": iteration,
                "response": normalized.to_dict(),
                "request": request_meta,
            }
            call_record["turns"].append(turn_record)
            if normalized.was_truncated:
                turn_record["error"] = "model response truncated"
                messages.append(_assistant_message(normalized))
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"The previous call was truncated and discarded. Call {forced_tool} "
                            "again with shorter, complete strict-JSON arguments."
                        ),
                    }
                )
                continue
            if len(normalized.tool_calls) != 1:
                turn_record["error"] = "expected exactly one tool call"
                messages.append(_assistant_message(normalized))
                messages.append(
                    {
                        "role": "user",
                        "content": f"Return exactly one native tool call: {forced_tool}.",
                    }
                )
                continue

            tool_call = normalized.tool_calls[0]
            if tool_call.argument_parse_error is not None:
                turn_record["error"] = f"invalid arguments: {tool_call.argument_parse_error}"
                messages.append(_assistant_message(normalized))
                messages.append(
                    {
                        "role": "user",
                        "content": f"Fix the arguments and call {forced_tool} exactly once.",
                    }
                )
                continue

            if tool_call.name == "run_python_code":
                if forced_tool != "run_python_code":
                    turn_record["error"] = "run_python_code is unavailable after successful execution"
                    messages.append(_assistant_message(normalized))
                    messages.append(
                        {
                            "role": "user",
                            "content": "The code already executed successfully. Call submit_code_result only.",
                        }
                    )
                    continue
                code = str(tool_call.parsed_arguments.get("code") or "")
                execution = execute_python_code(code, timeout=self.code_timeout)
                last_execution = execution
                execution_succeeded = (
                    execution.get("status") == "success"
                    and execution.get("returncode") == 0
                )
                turn_record["execution"] = execution
                messages.append(_assistant_message(normalized))
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.call_id,
                        "name": "run_python_code",
                        "content": json.dumps(execution, ensure_ascii=False, default=str),
                    }
                )
                if not execution_succeeded:
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "The Python execution failed. Repair the program using the "
                                "reported error and call run_python_code again. Do not explain."
                            ),
                        }
                    )
                continue

            if tool_call.name == "submit_code_result":
                if forced_tool != "submit_code_result" or not execution_succeeded:
                    turn_record["error"] = "submit_code_result requires a successful prior execution"
                    messages.append(_assistant_message(normalized))
                    messages.append(
                        {
                            "role": "user",
                            "content": "Run Python successfully first. Call run_python_code only.",
                        }
                    )
                    continue
                args = tool_call.parsed_arguments
                status = str(args.get("status") or "").strip().lower()
                result = str(args.get("result") or "").strip()
                if status not in {"success", "failed", "uncertain"} or not result:
                    turn_record["error"] = "invalid submit_code_result arguments"
                    messages.append(_assistant_message(normalized))
                    messages.append(
                        {
                            "role": "user",
                            "content": "submit_code_result requires non-empty result and valid status.",
                        }
                    )
                    continue
                result_payload = assemble_code_result(
                    code_intent,
                    last_execution,
                    {
                        "status": status,
                        "result": result,
                        "method": str(args.get("method") or "").strip(),
                        "code_summary": str(args.get("code_summary") or "").strip(),
                    },
                )
                messages.append(_assistant_message(normalized))
                break

            turn_record["error"] = f"unexpected tool: {tool_call.name}"
            messages.append(_assistant_message(normalized))
            messages.append({"role": "user", "content": "Use run_python_code or submit_code_result only."})

        if result_payload is None:
            result_payload = assemble_code_result(
                code_intent,
                last_execution,
                {
                    "status": "failed",
                    "result": "",
                    "method": "",
                    "code_summary": "",
                },
            )
            result_payload.update(
                {
                    "status": "failed",
                    "result": result_payload.get("result")
                    or "code agent did not submit a result within its iteration budget",
                    "error_type": "CODE_AGENT_NO_SUBMISSION",
                    "error": "code agent did not submit a result within its iteration budget",
                }
            )

        call_record["result"] = result_payload
        self.calls.append(call_record)
        # Each call is an independent computation boundary. Keep audit records
        # in self.calls, but do not let prior failed repairs inflate or bias the
        # next code-agent prompt.
        self.conversation_messages = []
        return result_payload

    def context_snapshot(self) -> dict[str, Any]:
        return {
            "conversation_messages": list(self.conversation_messages),
            "call_count": len(self.calls),
            "calls": deepcopy(self.calls),
        }


def execute_python_code(code: str, *, timeout: float = 8.0) -> dict[str, Any]:
    """Run generated Python in a temporary directory after a basic safety check."""

    code_text = str(code or "").strip()
    if not code_text:
        return {
            "status": "failed",
            "error": "empty_code",
            "stdout": "",
            "stderr": "",
            "returncode": None,
            "code": code_text,
        }
    safety_error = _safety_check(code_text)
    if safety_error:
        return {
            "status": "failed",
            "error": safety_error,
            "stdout": "",
            "stderr": "",
            "returncode": None,
            "code": code_text,
        }

    with tempfile.TemporaryDirectory(prefix="solve_code_agent_") as tmp:
        script = Path(tmp) / "solution.py"
        script.write_text(code_text, encoding="utf-8")
        try:
            completed = subprocess.run(
                [sys.executable, "-I", str(script)],
                cwd=tmp,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=max(1.0, float(timeout)),
            )
        except subprocess.TimeoutExpired as exc:
            return {
                "status": "failed",
                "error": "timeout",
                "stdout": str(exc.stdout or ""),
                "stderr": str(exc.stderr or ""),
                "returncode": None,
                "code": code_text,
            }
    return {
        "status": "success" if completed.returncode == 0 else "failed",
        "error": "" if completed.returncode == 0 else "nonzero_returncode",
        "stdout": completed.stdout[-12000:],
        "stderr": completed.stderr[-12000:],
        "returncode": completed.returncode,
        "code": code_text,
    }


def build_code_intent(
    *,
    local_goal: str,
    context: str = "",
    expected_output: str,
    constraints: str = "",
    request_id: str = "",
) -> dict[str, Any]:
    """Parse a tool request into the deterministic contract sent to CodeAgentLLM."""

    goal = str(local_goal or "").strip()
    output = str(expected_output or "").strip()
    if not goal:
        raise ValueError("local_goal must be a non-empty executable computation")
    if not output:
        raise ValueError("expected_output must state the required result type")
    payload = {
        "protocol_version": CODE_INTENT_PROTOCOL_VERSION,
        "request_id": str(request_id or "").strip(),
        "purpose": goal,
        "local_goal": goal,
        "context": str(context or "").strip() or "none",
        "expected_output": output,
        "constraints": str(constraints or "").strip()
        or "Use Python standard library and sympy only when needed.",
        "stop_condition": "Return one result backed by one successful Python execution.",
    }
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    payload["intent_id"] = "code_intent_" + hashlib.sha256(
        canonical.encode("utf-8")
    ).hexdigest()[:16]
    return payload


def assemble_code_result(
    code_intent: dict[str, Any],
    execution: dict[str, Any],
    submission: dict[str, Any],
) -> dict[str, Any]:
    """Assemble the Code Agent response from validated intent and host execution."""

    stdout = str(execution.get("stdout") or "")
    submitted = str(submission.get("result") or "").strip()
    supported = _result_is_supported_by_stdout(submitted, stdout)
    observed = _extract_observed_result(stdout)
    execution_ok = (
        str(execution.get("status") or "").lower() == "success"
        and execution.get("returncode") == 0
        and bool(observed)
    )
    status = str(submission.get("status") or "").strip().lower()
    if status not in {"success", "failed", "uncertain"}:
        status = "uncertain"
    if not execution_ok:
        status = "failed"

    result = submitted if supported else observed
    payload = {
        "protocol_version": CODE_RESULT_PROTOCOL_VERSION,
        "intent_id": str(code_intent.get("intent_id") or ""),
        "purpose": str(code_intent.get("purpose") or ""),
        "status": status,
        "result": result,
        "method": str(submission.get("method") or "").strip(),
        "code_summary": str(submission.get("code_summary") or "").strip(),
        "stdout": stdout,
        "stderr": str(execution.get("stderr") or ""),
        "returncode": execution.get("returncode"),
        "executed_code": execution.get("code", ""),
        "request_id": str(code_intent.get("request_id") or ""),
        "execution_evidence": "stdout:" + stdout[-4000:],
        "result_source": "submitted_result" if supported else "python_stdout",
        "code_intent": deepcopy(code_intent),
    }
    if execution_ok and submitted and not supported:
        payload["warning_code"] = "CODE_RESULT_ASSEMBLED_FROM_STDOUT"
        payload["submitted_result"] = submitted
    if not execution_ok:
        payload["error_type"] = "CODE_EXECUTION_RESULT_UNAVAILABLE"
        payload["error"] = "successful Python output did not contain a usable result"
    return payload


def _extract_observed_result(stdout: str) -> str:
    lines = [line.strip() for line in str(stdout or "").splitlines() if line.strip()]
    if not lines:
        return ""
    last = lines[-1]
    try:
        value = json.loads(last)
    except (TypeError, ValueError, json.JSONDecodeError):
        return last
    if isinstance(value, dict) and "result" in value:
        value = value["result"]
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def _result_is_supported_by_stdout(result: str, stdout: str) -> bool:
    """Require the submitted scalar to be observable in the executed output."""

    candidate = " ".join(str(result or "").split()).strip()
    observed = " ".join(str(stdout or "").split()).strip()
    if not candidate or not observed:
        return False
    if candidate in observed:
        return True
    # Numeric submissions may include thousands separators while programs do
    # not, so compare their normalized textual forms as a narrow fallback.
    normalized = candidate.replace(",", "")
    return bool(normalized and normalized in observed.replace(",", ""))


def _assistant_message(response: ModelResponse) -> dict[str, Any]:
    return safe_assistant_history_message(response, content_limit=1200)


def _trim_messages(
    messages: list[dict[str, Any]],
    *,
    max_messages: int,
    max_chars: int,
) -> list[dict[str, Any]]:
    trimmed = [dict(message) for message in messages if isinstance(message, dict)]
    while len(trimmed) > 2 and (
        len(trimmed) > max(2, max_messages)
        or sum(len(json.dumps(item, ensure_ascii=False, default=str)) for item in trimmed)
        > max(1000, max_chars)
    ):
        trimmed.pop(0)
        while trimmed and trimmed[0].get("role") in {"assistant", "tool"}:
            trimmed.pop(0)
    return trimmed


def _safety_check(code: str) -> str:
    forbidden_import_roots = {
        "os",
        "subprocess",
        "socket",
        "requests",
        "urllib",
        "http",
        "ftplib",
        "shutil",
        "pathlib",
        "multiprocessing",
        "threading",
        "ctypes",
        "winreg",
    }
    forbidden_calls = {
        "open",
        "exec",
        "eval",
        "compile",
        "__import__",
        "input",
        "globals",
        "locals",
        "vars",
        "dir",
        "help",
        "breakpoint",
    }
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return f"syntax_error: {exc}"
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [alias.name for alias in getattr(node, "names", [])]
            if isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
            for name in names:
                root = str(name).split(".", 1)[0]
                if root in forbidden_import_roots:
                    return f"forbidden_import: {root}"
        if isinstance(node, ast.Call):
            func = node.func
            name = ""
            if isinstance(func, ast.Name):
                name = func.id
            elif isinstance(func, ast.Attribute):
                name = func.attr
            if name in forbidden_calls:
                return f"forbidden_call: {name}"
    return ""


__all__ = [
    "CODE_INTENT_PROTOCOL_VERSION",
    "CODE_RESULT_PROTOCOL_VERSION",
    "CODE_AGENT_PROMPT",
    "CodeAgentLLM",
    "RUN_PYTHON_CODE_TOOL",
    "SOLVE_CODE_AGENT_TOOL",
    "SUBMIT_CODE_RESULT_TOOL",
    "SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS",
    "SOLVE_CODE_AGENT_TOOL_DESCRIPTION",
    "assemble_code_result",
    "build_code_intent",
    "execute_python_code",
    "run_python_code_tool_schema",
    "solve_code_agent_tool_schema",
    "submit_code_result_tool_schema",
]
