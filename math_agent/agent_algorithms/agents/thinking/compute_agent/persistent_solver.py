"""Direct Thinking-mode coding with one conversation and one deadline."""

from __future__ import annotations

import ast
from contextlib import nullcontext
from contextvars import copy_context
from copy import deepcopy
from dataclasses import dataclass, field
import hashlib
import json
import math
import queue
import re
import threading
import time
from typing import Any

from ...model_response import normalize_model_response
from ....state import emit_runtime_event
from .sandbox import ALLOWED_MODULES, CodeSandbox


SYSTEM_PROMPT = """You are the CodeAgent for one complete finite computation.
Thinking mode is enabled. Do only the coding job: write code immediately, run it
through the caller, and repair execution failures in this same conversation.
Do not produce a separate model, plan, proof, tutorial, or verification review.

Preserve every object, range, endpoint, ordering, multiplicity, direction,
precision requirement, and requested target scale. Print the requested result;
when no format is specified, print ``RESULT = <Python literal>``. Never guess or
hard-code an expected answer. Use only these import roots: {modules}. Do not use
files, network, input, eval/exec, dynamic imports, or dunder access.

Emit exactly one wrapper and no prose outside it:
- First code: <python_code>complete executable Python source</python_code>
- Repair current code: <patch>{{"reason":"root cause", "edits":[
  {{"old":"unique exact current text", "new":"replacement text"}}]}}</patch>
- Replace an unusable structure only when patching cannot work:
  <replace>{{"reason":"why replacement is necessary", "code":"complete source"}}</replace>
- Unable to complete: <unresolved>specific obstacle</unresolved>

After sandbox feedback, patch the actual root cause in CURRENT SOURCE. Keep
working code and interfaces. Do not repeat the same failed edit. The 4096-token
limit is a ceiling: finish the executable action as quickly as possible.
""".format(modules=", ".join(sorted(ALLOWED_MODULES)))

_ACTION = re.compile(
    r"\A<(python_code|patch|replace|unresolved)>([\s\S]*)</\1>\Z"
)
_LEADING_MUTATION = re.compile(
    r"\A<(python_code|patch|replace)>([\s\S]*?)</\1>"
)
_TRAILING_UNRESOLVED = re.compile(r"<unresolved>([\s\S]*?)</unresolved>\Z")


def _json_object(payload: str) -> dict[str, Any]:
    """Parse an object, repairing only omitted final container delimiters."""

    try:
        value = json.loads(payload)
    except json.JSONDecodeError as original:
        stack: list[str] = []
        in_string = False
        escaped = False
        valid = True
        for char in payload:
            if in_string:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    in_string = False
                continue
            if char == '"':
                in_string = True
            elif char == "{":
                stack.append("}")
            elif char == "[":
                stack.append("]")
            elif char in "}]":
                if not stack or stack.pop() != char:
                    valid = False
                    break
        if not valid or in_string or not stack:
            raise original
        try:
            value = json.loads(payload + "".join(reversed(stack)))
        except json.JSONDecodeError:
            raise original
    if not isinstance(value, dict):
        raise ValueError("Action payload must be a JSON object")
    return value


def parse_action(content: str) -> tuple[str, Any]:
    """Read one coding action while tolerating trailing provider markers."""

    stripped = str(content or "").strip()
    match = _ACTION.fullmatch(stripped)
    kind: str | None = None
    payload: str | None = None
    if match:
        kind, payload = match.groups()
    else:
        leading = _LEADING_MUTATION.match(stripped)
        if leading:
            kind, payload = leading.groups()
        else:
            for candidate in ("patch", "replace"):
                prefix = f"<{candidate}>"
                if stripped.startswith(prefix):
                    raw = stripped[len(prefix) :]
                    payload = (
                        raw.split("<|", 1)[0]
                        .split(f"</{candidate}>", 1)[0]
                        .strip()
                    )
                    kind = candidate
                    break
            if kind is None:
                trailing = _TRAILING_UNRESOLVED.search(stripped)
                if trailing:
                    kind = "unresolved"
                    payload = trailing.group(1)
    if kind is None or payload is None:
        raise ValueError(
            "Expected one complete coding action wrapper; no fences or prose"
        )
    if kind in {"patch", "replace"}:
        return kind, _json_object(payload)
    if not payload.strip():
        raise ValueError("Action payload is empty")
    return kind, payload.strip()


def apply_edits(source: str, payload: dict[str, Any]) -> str:
    """Apply exact-text edits atomically to the current source."""

    reason = payload.get("reason")
    edits = payload.get("edits")
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("A patch needs a root-cause reason")
    if not isinstance(edits, list) or not edits:
        raise ValueError("A patch needs a nonempty edits list")
    candidate = source
    for edit in edits:
        if not isinstance(edit, dict):
            raise ValueError("Each edit must be an object")
        old = edit.get("old")
        new = edit.get("new")
        if not isinstance(old, str) or not old or not isinstance(new, str):
            raise ValueError("Each edit needs nonempty old text and a new string")
        if candidate.count(old) != 1:
            raise ValueError("Patch anchor must match CURRENT source exactly once")
        candidate = candidate.replace(old, new, 1)
    if candidate == source:
        raise ValueError("Patch made no change")
    return candidate


class MaintenanceError(ValueError):
    """A local patch violated interfaces in caller-supplied source."""


class _Functions(ast.NodeVisitor):
    def __init__(self) -> None:
        self.scope: list[str] = []
        self.nodes: dict[tuple[str, ...], Any] = {}

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self.scope.append(node.name)
        self.nodes[tuple(self.scope)] = node
        self.generic_visit(node)
        self.scope.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()


class _DirectCalls(ast.NodeVisitor):
    def __init__(self) -> None:
        self.names: set[str] = set()

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name):
            self.names.add(node.func.id)
        self.generic_visit(node)

    def visit_FunctionDef(self, _node: ast.FunctionDef) -> None:
        return

    visit_AsyncFunctionDef = visit_FunctionDef
    visit_ClassDef = visit_FunctionDef
    visit_Lambda = visit_FunctionDef


def _function_contract(source: str) -> tuple[dict[Any, str], set[Any]]:
    inventory = _Functions()
    inventory.visit(ast.parse(source))
    interfaces = {
        key: ast.dump(node.args) for key, node in inventory.nodes.items()
    }
    edges: set[Any] = set()
    for caller, node in inventory.nodes.items():
        calls = _DirectCalls()
        for statement in node.body:
            calls.visit(statement)
        for name in calls.names:
            for depth in range(len(caller), -1, -1):
                callee = (*caller[:depth], name)
                if callee in interfaces:
                    edges.add((caller, callee))
                    break
    return interfaces, edges


def validate_patch_contract(previous: str, candidate: str) -> None:
    """Reject silent interface loss or helper bypass in supplied code."""

    try:
        old_interfaces, old_edges = _function_contract(previous)
        new_interfaces, new_edges = _function_contract(candidate)
    except SyntaxError:
        return
    changed = [
        ".".join(key)
        for key, value in old_interfaces.items()
        if new_interfaces.get(key) != value
    ]
    bypassed = [
        ".".join(caller) + " -> " + ".".join(callee)
        for caller, callee in sorted(old_edges - new_edges)
    ]
    if changed or bypassed:
        raise MaintenanceError(
            "Local patch changed function interfaces "
            + repr(sorted(changed))
            + " or bypassed existing helper calls "
            + repr(bypassed)
            + ". Repair the helper in place, or use <replace> with a reason."
        )


def _hash(source: str) -> str:
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def _number(config: Any, name: str, default: float) -> float:
    try:
        value = float(getattr(config, name, default))
        return value if math.isfinite(value) else default
    except (TypeError, ValueError):
        return default


def _request_category(exc: Exception) -> str:
    explicit = str(getattr(exc, "error_category", "") or "")
    if explicit:
        return explicit
    if isinstance(exc, (TimeoutError, queue.Empty)):
        return "timeout"
    return "transport"


class PendingRequestTimeout(TimeoutError):
    error_category = "timeout"
    pending_request = True


def _chat(
    client: Any,
    deadline: float,
    *,
    timeout_seconds: float,
    **kwargs: Any,
) -> Any:
    """Bound a provider request without allowing an overlapping retry."""

    request_scope = getattr(client, "request_scope", None)
    if not callable(request_scope):
        deadline = min(deadline, time.monotonic() + timeout_seconds)
    margin = min(
        0.5,
        timeout_seconds * 0.1,
        max(0.0, deadline - time.monotonic()) * 0.1,
    )
    guard_deadline = max(time.monotonic() + 0.001, deadline - margin)
    if callable(request_scope):
        guard = request_scope(
            deadline=guard_deadline,
            timeout_seconds=timeout_seconds,
        )
    else:
        runtime_scope = getattr(client, "runtime_scope", None)
        guard = (
            runtime_scope(deadline=guard_deadline)
            if callable(runtime_scope)
            else nullcontext()
        )
    replies: queue.Queue = queue.Queue(maxsize=1)

    def request() -> None:
        try:
            with guard:
                response = client.chat(**kwargs)
            replies.put((True, response))
        except Exception as exc:
            replies.put((False, exc))

    context = copy_context()
    threading.Thread(
        target=lambda: context.run(request),
        daemon=True,
        name="codeagent-request",
    ).start()
    try:
        ok, response = replies.get(
            timeout=max(0.001, deadline - time.monotonic())
        )
    except queue.Empty as exc:
        raise PendingRequestTimeout(
            "Request exceeded the wall deadline; late reply discarded"
        ) from exc
    if not ok:
        raise response
    return response


@dataclass
class PersistentComputeSolver:
    """Write, run, and repair one computation without a verifier round."""

    client: Any
    config: Any
    messages: list[dict[str, Any]] = field(default_factory=list, init=False)

    def solve(
        self,
        *,
        problem: str,
        task: str,
        done_when: str = "",
        known_context: str = "",
        round_number: int = 0,
        remaining_seconds: float | None = None,
    ) -> dict[str, Any]:
        started = time.monotonic()
        budget = min(
            300.0,
            max(0.0, _number(self.config, "compute_task_budget_seconds", 300)),
        )
        if remaining_seconds is not None:
            try:
                parent_budget = float(remaining_seconds)
                budget = (
                    min(budget, max(0.0, parent_budget))
                    if math.isfinite(parent_budget)
                    else 0.0
                )
            except (TypeError, ValueError):
                budget = 0.0
        deadline = started + budget

        attempts: list[dict[str, Any]] = []
        events: list[dict[str, Any]] = []
        patches: list[dict[str, Any]] = []
        usage = {
            key: 0
            for key in ("prompt_tokens", "completion_tokens", "total_tokens")
        }
        requests = 0
        code = ""
        completed = False
        last_execution: dict[str, Any] = {}
        last_error = ""
        active_failure = ""
        same_failures = 0
        failed_signatures: dict[str, int] = {}

        try:
            parsed_context = json.loads(known_context) if known_context else None
            if isinstance(parsed_context, dict) and isinstance(
                parsed_context.get("current_code"), str
            ):
                code = parsed_context["current_code"].strip()
        except (TypeError, ValueError):
            pass
        protect_supplied_contract = bool(code)

        self.messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "problem": problem,
                        "task": task,
                        "context": known_context,
                        "constraints": done_when,
                        "total_budget_seconds": budget,
                        "instruction": (
                            "Patch CURRENT SOURCE only if its sandbox execution fails."
                            if code
                            else "Write the smallest complete executable program now."
                        ),
                        "response": (
                            "Return one <patch> action only."
                            if code
                            else "Return one <python_code> action only."
                        ),
                    },
                    ensure_ascii=False,
                ),
            },
        ]

        def left() -> float:
            return max(0.0, deadline - time.monotonic())

        def event(kind: str, **data: Any) -> None:
            item = {"event_type": kind, **data}
            events.append(item)
            emit_runtime_event(
                kind,
                {"stage": "compute", "round": round_number, **data},
            )

        def record_failure(category: str, detail: str) -> None:
            nonlocal active_failure, last_error, same_failures
            clean_detail = str(detail or category).strip()
            signature = f"{category}:{clean_detail.splitlines()[-1][:240]}"
            failed_signatures[signature] = failed_signatures.get(signature, 0) + 1
            same_failures = (
                same_failures + 1 if signature == active_failure else 1
            )
            active_failure = signature
            last_error = f"{category}: {clean_detail}"
            expected_action = (
                "Return one complete <python_code> action now."
                if not code
                else "Patch CURRENT SOURCE with one <patch> action."
            )
            self.messages.append(
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "sandbox_failure": {
                                "category": category,
                                "detail": clean_detail,
                                "repeat_count": failed_signatures[signature],
                            },
                            "remaining_seconds": round(left(), 3),
                            "current_source": code,
                            "next_action": expected_action,
                            "prohibited": (
                                "No analysis, planning, model revision, "
                                "verification review, or repeated failed edit."
                            ),
                        },
                        ensure_ascii=False,
                    ),
                }
            )
            event(
                "compute_failure",
                category=category,
                detail=clean_detail,
                repeat_count=failed_signatures[signature],
            )

        def execute_current() -> bool:
            nonlocal active_failure, completed, last_execution, same_failures
            if left() < 0.15:
                record_failure("deadline", "No time remains for sandbox execution")
                return False
            sandbox = CodeSandbox(
                timeout_seconds=min(
                    max(
                        0.1,
                        _number(self.config, "compute_timeout_seconds", 60),
                    ),
                    max(0.1, left() - 0.02),
                ),
                max_output_chars=int(
                    _number(self.config, "compute_max_output_chars", 20000)
                ),
            )
            try:
                result = sandbox.run(code).to_dict()
            except Exception as exc:
                result = {
                    "accepted": False,
                    "returncode": None,
                    "stdout": "",
                    "stderr": str(exc),
                    "timed_out": False,
                    "elapsed_seconds": 0.0,
                    "rejection_reason": (
                        f"execution_boundary:{type(exc).__name__}"
                    ),
                }
            result["code_sha256"] = _hash(code)
            last_execution = result
            attempts.append(
                {
                    "attempt": len(attempts) + 1,
                    "code": code,
                    "execution": deepcopy(result),
                }
            )
            event("compute_execution", attempt=len(attempts), **result)

            stdout = str(result.get("stdout") or "")
            if not result.get("accepted"):
                rejection = str(
                    result.get("rejection_reason") or "sandbox_rejected"
                )
                category = (
                    "syntax"
                    if rejection.startswith("syntax_error")
                    else "environment"
                )
                record_failure(category, rejection)
                return False
            if result.get("timed_out"):
                record_failure(
                    "timeout",
                    "Sandbox timed out; keep the target and reduce execution cost.",
                )
                return False
            if result.get("returncode") != 0:
                record_failure(
                    "runtime",
                    str(result.get("stderr") or "nonzero exit")[-4000:],
                )
                return False
            if not stdout.strip():
                record_failure(
                    "output",
                    "Execution exited successfully but printed no result.",
                )
                return False

            completed = True
            active_failure = ""
            same_failures = 0
            event(
                "compute_executed",
                attempt=len(attempts),
                elapsed_seconds=round(time.monotonic() - started, 3),
                code_sha256=_hash(code),
            )
            return True

        def retain_reply(text: str, *, accepted: bool) -> None:
            value = str(text or "")
            content = value
            if not accepted and len(value) > 2000:
                content = json.dumps(
                    {
                        "discarded_protocol_reply": True,
                        "chars": len(value),
                        "sha256": hashlib.sha256(
                            value.encode("utf-8")
                        ).hexdigest(),
                    },
                    ensure_ascii=False,
                )
            self.messages.append({"role": "assistant", "content": content})

        event(
            "compute_session_started",
            strategy="direct_execute",
            budget_seconds=budget,
        )
        max_requests = max(
            1,
            int(_number(self.config, "compute_max_total_requests", 4)),
        )
        max_same_failures = max(
            1,
            int(_number(self.config, "compute_max_same_failures", 2)),
        )

        try:
            if code:
                self.messages.append(
                    {"role": "user", "content": "CURRENT SOURCE\n" + code}
                )
                execute_current()

            while (
                not completed
                and left() > 0.15
                and requests < max_requests
                and same_failures < max_same_failures
            ):
                context_chars = sum(
                    len(str(message.get("content", "")))
                    for message in self.messages
                )
                if context_chars > _number(
                    self.config,
                    "compute_session_max_chars",
                    50000,
                ):
                    last_error = (
                        "context_budget_exhausted: current source and history "
                        "were retained; no context reset"
                    )
                    break

                requests += 1
                try:
                    request_timeout = _number(
                        self.config,
                        "compute_request_timeout_seconds",
                        210,
                    )
                    if active_failure.startswith(("protocol:", "patch:")):
                        request_timeout = min(
                            request_timeout,
                            _number(
                                self.config,
                                "compute_recovery_request_timeout_seconds",
                                60,
                            ),
                        )
                    response = normalize_model_response(
                        _chat(
                            self.client,
                            deadline - 0.1,
                            timeout_seconds=max(0.001, request_timeout),
                            messages=deepcopy(self.messages),
                            model=str(getattr(self.config, "intern_model", "")),
                            temperature=0.0,
                            top_p=1.0,
                            thinking_mode=True,
                            max_tokens=min(
                                4096,
                                max(
                                    256,
                                    int(
                                        _number(
                                            self.config,
                                            "compute_agent_max_tokens",
                                            4096,
                                        )
                                    ),
                                ),
                            ),
                            request_label="compute_direct",
                        )
                    )
                    for key in usage:
                        usage[key] += response.usage.get(key, 0)
                    text = response.content or ""
                    if response.was_truncated or left() <= 0:
                        retain_reply(text, accepted=False)
                        record_failure(
                            "protocol",
                            "Reply was truncated or expired before one action.",
                        )
                        continue
                    try:
                        kind, payload = parse_action(text)
                    except (TypeError, ValueError) as exc:
                        retain_reply(text, accepted=False)
                        record_failure("protocol", str(exc))
                        continue
                    retain_reply(text, accepted=True)
                except Exception as exc:
                    category = _request_category(exc)
                    record_failure(category, str(exc))
                    if (
                        category == "context_limit"
                        or getattr(exc, "pending_request", False)
                        or getattr(exc, "retryable", None) is False
                    ):
                        break
                    continue

                if kind == "unresolved":
                    last_error = str(payload)
                    break

                previous = code
                try:
                    if kind == "python_code":
                        if code:
                            raise ValueError(
                                "Current source exists; patch it instead of restarting."
                            )
                        code = str(payload)
                    elif kind == "patch":
                        if not code:
                            raise ValueError(
                                "No current source exists; return <python_code>."
                            )
                        candidate = apply_edits(code, payload)
                        if protect_supplied_contract:
                            validate_patch_contract(code, candidate)
                        code = candidate
                    elif kind == "replace":
                        if not code:
                            raise ValueError(
                                "No current source exists; return <python_code>."
                            )
                        reason = payload.get("reason")
                        replacement = payload.get("code")
                        if not isinstance(reason, str) or not reason.strip():
                            raise ValueError("Replacement needs a structural reason.")
                        if (
                            not isinstance(replacement, str)
                            or not replacement.strip()
                        ):
                            raise ValueError("Replacement needs complete source.")
                        code = replacement
                    else:
                        raise ValueError(f"Unsupported action: {kind}")
                    if previous:
                        patches.append(
                            {
                                "kind": kind,
                                "reason": payload.get("reason", ""),
                                "old_sha256": _hash(previous),
                                "new_sha256": _hash(code),
                            }
                        )
                    self.messages.append(
                        {"role": "user", "content": "CURRENT SOURCE\n" + code}
                    )
                    execute_current()
                except (TypeError, ValueError) as exc:
                    code = previous
                    record_failure(
                        "maintenance_contract"
                        if isinstance(exc, MaintenanceError)
                        else "patch",
                        str(exc),
                    )
        except Exception as exc:
            last_error = f"internal_error:{type(exc).__name__}: {exc}"
            event("compute_internal_error", reason=last_error)

        elapsed = time.monotonic() - started
        if not completed:
            if same_failures >= max_same_failures and last_error:
                last_error = "same_failure_loop: " + last_error
            last_error = last_error or (
                "deadline_exhausted"
                if left() <= 0.15
                else "request_budget_exhausted"
            )
            event(
                "compute_unresolved",
                reason=last_error,
                elapsed_seconds=round(elapsed, 3),
                code_sha256=_hash(code),
            )

        stdout = str(last_execution.get("stdout") or "")
        return {
            "status": "executed" if completed else "unresolved",
            "round": round_number,
            "task": task,
            "done_when": done_when,
            "result": stdout.strip() if completed else "",
            "stdout": stdout,
            "stderr": str(last_execution.get("stderr") or ""),
            "returncode": last_execution.get("returncode"),
            "timed_out": bool(last_execution.get("timed_out")),
            "execution_ok": completed,
            "rejection_reason": "" if completed else last_error,
            "code": code,
            "attempts": attempts,
            "events": events,
            "verification_performed": False,
            "remaining_obligations": [] if completed else [last_error],
            "code_repair_count": len(patches),
            "model_revision_count": sum(
                item.get("kind") == "replace" for item in patches
            ),
            "patch_history": patches,
            "compute_request_count": requests,
            "usage": usage,
            "conversation_message_count": len(self.messages),
            "elapsed_seconds": round(elapsed, 3),
            "task_budget_seconds": budget,
            "deadline_exhausted": left() <= 0.15,
            "workspace_state": {
                "goal": task,
                "current_code_sha256": _hash(code),
                "failure": "" if completed else last_error,
            },
            "traceability": {
                "same_agent_context": True,
                "code_present": bool(code),
                "execution_recorded": bool(attempts),
                "semantic_verification_performed": False,
                "returned_from_successful_execution": completed,
                "code_sha256": _hash(code),
            },
        }


__all__ = [
    "MaintenanceError",
    "PersistentComputeSolver",
    "SYSTEM_PROMPT",
    "apply_edits",
    "parse_action",
    "validate_patch_contract",
]
