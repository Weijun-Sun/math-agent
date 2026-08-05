"""Python code-solving subagent exposed as one controlled native tool."""

from __future__ import annotations

import ast
from copy import deepcopy
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from math_agent.request_contract import build_chat_request, request_summary
from math_agent.schemas.model_response_adapter import ModelResponse, normalize_model_response


CODE_AGENT_PROMPT = r"""
You are solve_code_agent, a subordinate Python execution agent for one local
numeric computation in OpenAI-Math.

Your role is deliberately narrow. The main agent has already decided what
number must be computed and supplies a self-contained local_goal. You may
translate that specified computation into Python, execute it, and report the
observed numeric result. You must not decide the mathematical model or solve
the surrounding problem.

Use this agent only when ALL of these conditions hold:
1. The requested output is numeric: an integer, rational value, finite count,
   finite enumeration total, dynamic-programming value, recurrence value,
   matrix numeric value, or deterministic numerical check.
2. local_goal contains all data, definitions, ranges, and constraints needed
   to compute that value.
3. No active specialized deterministic math tool directly performs the same
   computation. A specialized tool always has priority over this agent.

Do not use this agent for proofs, lemmas, theorem selection, mathematical
modelling, symbolic derivation, broad reasoning, interpretation of an
underspecified question, or the complete original problem. Do not invent
missing data, assumptions, formulas, or an algorithm. If the local goal is
not sufficiently specified or is not purely numeric, the main agent must use
another tool or request a new route instead of calling this agent.

Each solve_code_agent call is a new computation boundary. The current
local_goal, context, expected_output, and constraints override any earlier
turns in the private context. Never reuse a prior problem model, guessed
input, formula, or algorithm unless it is explicitly restated in the current
call. If the current call is underspecified, submit status=uncertain instead
of guessing.

Execution contract:
- Use Python only for the supplied local numeric target.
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
            "Execute one complete Python program for the already specified local numeric "
            "target. Trigger only when the target is an integer, rational value, finite "
            "count, enumeration total, dynamic-programming value, recurrence value, "
            "matrix numeric value, or deterministic numerical check and no active "
            "specialized math tool directly matches it. The program must contain all "
            "input data and formulas, print the needed numeric result, and run in the "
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
            "Submit the numeric result of the single local computation only after "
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
                        "The concise numeric value observed in the successful program "
                        "output. Do not add an uncomputed conclusion or solve another "
                        "subproblem."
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
                        "linear_algebra, recurrence, exact_count, rational_arithmetic, "
                        "or numeric_check. Do not name a proof method."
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
        "description": (
            "Invoke the independent Python numeric-computation agent for one bounded, "
            "self-contained numeric subtask. Use this when arithmetic, counting, finite "
            "enumeration, dynamic programming, recurrence evaluation, matrix numeric "
            "calculation, or another deterministic numeric result is required. The caller "
            "must provide all data, formulas, ranges, and conditions. Do not use this for "
            "proofs, theorem selection, modelling, symbolic derivation, or an entire "
            "original problem."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "local_goal": {
                    "type": "string",
                    "description": (
                        "One self-contained numeric target. Include every variable, "
                        "formula, input value, range, finite set, recurrence, matrix, "
                        "graph definition, and boundary condition needed for execution."
                    ),
                },
                "context": {
                    "type": "string",
                    "description": (
                        "Only the minimum accepted local definitions or facts needed for "
                        "the computation. Do not include the full original problem."
                    ),
                },
                "expected_output": {
                    "type": "string",
                    "description": (
                        "The exact form of one numeric result, such as an integer count, "
                        "rational value, expectation, determinant, or enumeration total."
                    ),
                },
                "constraints": {
                    "type": "string",
                    "description": (
                        "Optional execution constraints such as exact arithmetic, allowed "
                        "libraries, enumeration limits, or approximation requirements."
                    ),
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
        max_tokens: int = 2048,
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
        if not goal_text:
            raise ValueError("local_goal must be a non-empty string")

        user_prompt = (
            "This is a new computation boundary. Ignore prior problem models "
            "unless they are explicitly restated below. The current fields are "
            "authoritative; do not guess missing data.\n\n"
            f"local_goal:\n{goal_text}\n\n"
            f"context:\n{str(context or '').strip() or 'none'}\n\n"
            f"expected_output:\n{str(expected_output or '').strip() or 'computed local result'}\n\n"
            f"constraints:\n{str(constraints or '').strip() or 'Use Python standard library and sympy only when needed.'}"
        )
        call_record: dict[str, Any] = {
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
                result_payload = {
                    "status": status,
                    "result": result,
                    "method": str(args.get("method") or "").strip(),
                    "code_summary": str(args.get("code_summary") or "").strip(),
                    "stdout": str(last_execution.get("stdout") or ""),
                    "stderr": str(last_execution.get("stderr") or ""),
                    "returncode": last_execution.get("returncode"),
                    "executed_code": last_execution.get("code", ""),
                    "request_id": str(request_id or ""),
                    "execution_evidence": "stdout:" + str(last_execution.get("stdout") or "")[-4000:],
                }
                if not _result_is_supported_by_stdout(result, str(last_execution.get("stdout") or "")):
                    result_payload.update({
                        "status": "failed",
                        "error_type": "INTERNAL_RESULT_MISMATCH",
                        "error": "submitted result is not present in the successful program output",
                    })
                messages.append(_assistant_message(normalized))
                break

            turn_record["error"] = f"unexpected tool: {tool_call.name}"
            messages.append(_assistant_message(normalized))
            messages.append({"role": "user", "content": "Use run_python_code or submit_code_result only."})

        if result_payload is None:
            result_payload = {
                "status": "failed",
                "result": "code agent did not submit a result within its iteration budget",
                "method": "",
                "code_summary": "",
                "stdout": str(last_execution.get("stdout") or ""),
                "stderr": str(last_execution.get("stderr") or ""),
                "returncode": last_execution.get("returncode"),
                "executed_code": last_execution.get("code", ""),
                "request_id": str(request_id or ""),
                "error_type": "CODE_AGENT_NO_SUBMISSION",
            }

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
    message: dict[str, Any] = {
        "role": "assistant",
        "content": str(response.content or "")[:1200],
    }
    if response.tool_calls:
        message["tool_calls"] = [
            {
                "id": call.call_id,
                "type": call.tool_type or "function",
                "function": {
                    "name": call.name,
                    "arguments": call.raw_arguments
                    or json.dumps(call.parsed_arguments, ensure_ascii=False),
                },
            }
            for call in response.tool_calls
        ]
    return message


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
    "CODE_AGENT_PROMPT",
    "CodeAgentLLM",
    "RUN_PYTHON_CODE_TOOL",
    "SOLVE_CODE_AGENT_TOOL",
    "SUBMIT_CODE_RESULT_TOOL",
    "execute_python_code",
    "run_python_code_tool_schema",
    "solve_code_agent_tool_schema",
    "submit_code_result_tool_schema",
]
