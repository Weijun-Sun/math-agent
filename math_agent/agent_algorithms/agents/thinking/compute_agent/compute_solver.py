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
from .sandbox import CodeSandbox, FORBIDDEN_CALLS, FORBIDDEN_MODULES, FORBIDDEN_NAMES


SYSTEM_PROMPT = f"""You are compute_agent, a Python coding expert.

You receive one complete, self-contained computational task.
Immediately write Python code to complete exactly that task.

You are forbidden from doing anything except writing code for the given task.
Do not analyze, explain, reason, prove, interpret, discuss, summarize, infer goals,
change the task, or output any non-code text.

Use only the information explicitly provided in the task.

Sandbox restrictions:
Do not import these modules or their submodules: {", ".join(sorted(FORBIDDEN_MODULES))}.
Do not use these names or call these functions: {", ".join(sorted(FORBIDDEN_NAMES | FORBIDDEN_CALLS))}.
Do not access double-underscore attributes or bypass sandbox restrictions.
Keep task data in the code and print the requested result; do not read files,
request interactive input, access the network, or launch processes or threads.

Wrap the complete Python code in <python_code> and </python_code>."""

_ACTION = re.compile(
    r"\A<(python_code|patch|replace|unresolved)>([\s\S]*)</\1>\Z"
)
_LEADING_MUTATION = re.compile(
    r"\A<(python_code|patch|replace)>([\s\S]*?)</\1>"
)
_TRAILING_UNRESOLVED = re.compile(r"<unresolved>([\s\S]*?)</unresolved>\Z")

FIRST_ROUND_CODE_PROMPT = "只写代码，禁止任何的其他思考。"
SECOND_ROUND_CODE_PROMPT = (
    "我都说了你只负责写代码，禁止解释、推导、验证或重新理解输入内容，"
    "禁止任何其他的思考的内容。\n"
    "我都说了让你直接写代码，不要做其他任何的思考，你在干啥呢？？？我要的代码呢？？？"
)
SECOND_CODE_ROUND_FAILURE_MESSAGE = (
    "代码生成未完成\n\n"
    "本次计算任务的第二轮代码生成达到 token 上限或请求超时，未获得有效计算结果。\n\n"
    "可能是计算请求范围过大、实现方式过于复杂，或代码生成过程中消耗了过多推理预算。\n\n"
    "请重新审视当前数学问题，优先通过数学推理简化计算目标、缩小搜索范围或降低计算复杂度。"
    "只有在形成更简单、明确、可执行的计算任务后，再考虑调用 compute_agent。"
)
SANDBOX_EXECUTION_TIMEOUT_MESSAGE = (
    "Sandbox Execution Timeout\n\n"
    "本次代码执行超过沙盒时间限制，计算未正常完成。\n\n"
    "当前计算方案可能存在搜索空间过大、算法复杂度过高或计算资源消耗过多的问题。\n\n"
    "请先从数学角度重新分析问题，尝试利用数学性质、对称性、周期性、范围约束或其他有效简化方式减少计算量。"
    "重新形成计算规模更小的任务后，再决定是否调用 compute_agent。\n\n"
    "不要直接重复相同的超时计算。"
)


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


def _reasoning_content(response: Any) -> str:
    """Read provider reasoning text so a truncated first turn stays in context."""

    def value(obj: Any, name: str) -> Any:
        if isinstance(obj, dict):
            return obj.get(name)
        return getattr(obj, name, None)

    choices = value(response, "choices") or []
    choice = choices[0] if choices else None
    message = value(choice, "message") if choice is not None else None
    return str(value(message, "reasoning_content") or "")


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

    # The compute_agent task has already passed the host's admission check. Its
    # provider request must use the task deadline, not the caller's remaining
    # Reasoner deadline; the caller evaluates lateness after the task returns.
    request_scope = getattr(client, "isolated_request_scope", None)
    if not callable(request_scope):
        request_scope = getattr(client, "request_scope", None)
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
        output_spec: str = "",
        known_context: str = "",
        round_number: int = 0,
        remaining_seconds: float | None = None,
    ) -> dict[str, Any]:
        started = time.monotonic()
        budget = min(
            300.0,
            max(0.0, _number(self.config, "compute_task_budget_seconds", 300)),
        )
        parent_remaining: float | None = None
        if remaining_seconds is not None:
            try:
                parent_remaining = float(remaining_seconds)
                # ``remaining_seconds`` is an admission signal only. A task
                # admitted with positive time gets its complete independent
                # compute_agent budget and is judged for lateness after return.
                if math.isfinite(parent_remaining) and parent_remaining <= 0:
                    budget = 0.0
                elif bool(getattr(self.config, "strict_action_deadline", False)) and math.isfinite(parent_remaining):
                    budget = min(budget, parent_remaining)
            except (TypeError, ValueError):
                budget = 0.0
        parent_deadline = (
            started + parent_remaining
            if parent_remaining is not None and math.isfinite(parent_remaining)
            else None
        )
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
        repair_requests_sent = 0
        repair_pending = False
        repair_exhausted = False
        second_code_round_pending = False
        reasoner_tool_message = ""

        prompt_context = output_spec or known_context
        try:
            parsed_context = json.loads(known_context) if known_context else None
            if isinstance(parsed_context, dict) and isinstance(
                parsed_context.get("current_code"), str
            ):
                code = parsed_context["current_code"].strip()
                remaining_context = {
                    key: value
                    for key, value in parsed_context.items()
                    if key != "current_code"
                }
                prompt_context = (
                    json.dumps(remaining_context, ensure_ascii=False)
                    if remaining_context
                    else "NONE"
                )
        except (TypeError, ValueError):
            pass
        protect_supplied_contract = bool(code)

        # The compute_agent's independent context receives the same four-field
        # contract as the public tool. ``known_context`` is an internal resume
        # channel for a current source, never a fifth request field.
        request_payload = {
            "problem": problem,
            "task": task,
            "output_spec": prompt_context or "NONE",
            "constraints": done_when or "NONE",
        }
        self.messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    json.dumps(request_payload, ensure_ascii=False)
                    + FIRST_ROUND_CODE_PROMPT
                ),
            },
        ]
        if bool(getattr(self.config, "compute_bounded_contract", False)):
            self.messages[0]["content"] += (
                "\nExecution contract: the program must finish within "
                + str(float(getattr(self.config, "compute_timeout_seconds", 30)))
                + " seconds and print at most "
                + str(int(getattr(self.config, "compute_max_output_chars", 20000)))
                + " characters. Estimate the largest state/loop before implementing it. "
                "Use only the state needed for the requested result: for remainders use modular "
                "arithmetic after justifying the reduction, and avoid materializing or printing "
                "huge integers/fractions when a residue, gcd, bit length, or a small-case check suffices. "
                "Preserve the original mathematical conditions and any essential exactness requirements. "
                "Prefer exact finite counting or symbolic identities to a large simulation. "
                "Random samples never certify an exact count or a universal statement. "
                "For numerical roots or geometric candidates, check all original constraints, domain "
                "conditions and residuals; print the maximum residual and the tolerance used. "
                "For finite enumeration or DP, show the ranges, counting convention and a small-case "
                "independent check. Use assertions for decisive invariants when applicable. "
                "A successful exit is not a proof: label approximations and unverified assumptions. "
                "If a requested operation cannot be completed within the budget, report UNRESOLVED "
                "and the specific unfinished obligation instead of fabricating a result. "
                "Only output a complete <python_code> block."
            )
        single_fast = bool(getattr(self.config, "compute_single_fast", False))
        first_code_round_pending = not bool(code) and not single_fast
        if single_fast:
            self.messages[1]["content"] = json.dumps(request_payload, ensure_ascii=False) + (
                "\n直接实现上述任务。先在代码中检查输入假设和最小可手算情形，"
                "在运行预算内打印请求的结果。只输出完整的 <python_code>...</python_code>。"
            )

        def left() -> float:
            return max(0.0, deadline - time.monotonic())

        def event(kind: str, **data: Any) -> None:
            item = {"event_type": kind, **data}
            events.append(item)
            emit_runtime_event(
                kind,
                {"stage": "compute", "round": round_number, **data},
            )

        max_code_repairs = max(
            0,
            int(_number(self.config, "compute_max_code_repairs", 1)),
        )
        sandbox_timeout_seconds = max(
            0.1,
            _number(self.config, "compute_timeout_seconds", 30),
        )

        def stop_after_repair_failure(category: str, detail: str) -> None:
            nonlocal last_error, repair_exhausted, repair_pending
            clean_detail = str(detail or category).strip()
            repair_pending = False
            repair_exhausted = True
            last_error = f"code_repair_failed: {category}: {clean_detail}"
            event(
                "compute_repair_exhausted",
                category=category,
                detail=clean_detail,
                repair_requests_sent=repair_requests_sent,
            )

        def record_failure(
            category: str,
            detail: str,
            *,
            execution_failure: bool = False,
        ) -> None:
            nonlocal active_failure, last_error, same_failures
            nonlocal repair_requests_sent, repair_pending, repair_exhausted
            clean_detail = str(detail or category).strip()
            signature = f"{category}:{clean_detail.splitlines()[-1][:240]}"
            failed_signatures[signature] = failed_signatures.get(signature, 0) + 1
            same_failures = (
                same_failures + 1 if signature == active_failure else 1
            )
            active_failure = signature
            last_error = f"{category}: {clean_detail}"
            if execution_failure:
                if repair_requests_sent < max_code_repairs:
                    repair_requests_sent += 1
                    repair_pending = True
                    repair_message = (
                        "代码无法运行，具体失败原因如下：\n"
                        f"{clean_detail}\n"
                        "请修复该错误并只返回一次完整的 Python 代码，不要输出任何解释。"
                    )
                    self.messages.append(
                        {"role": "user", "content": repair_message}
                    )
                    event(
                        "compute_repair_requested",
                        category=category,
                        detail=clean_detail,
                        repair_number=repair_requests_sent,
                    )
                else:
                    repair_exhausted = True
                    event(
                        "compute_repair_exhausted",
                        category=category,
                        detail=clean_detail,
                        repair_requests_sent=repair_requests_sent,
                    )
            else:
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
                                "next_action": (
                                    "Return corrected complete code in one <python_code> action."
                                ),
                                "instruction": (
                                    "Return only the complete corrected Python code wrapper."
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
                execution_failure=execution_failure,
            )

        def execute_current() -> bool:
            nonlocal active_failure, completed, last_execution, same_failures
            nonlocal last_error, reasoner_tool_message
            if left() < 0.15:
                record_failure("deadline", "No time remains for sandbox execution")
                return False
            sandbox = CodeSandbox(
                timeout_seconds=min(
                    sandbox_timeout_seconds,
                    max(0.1, left() - 0.02),
                ),
                max_output_chars=int(
                    _number(self.config, "compute_max_output_chars", 20000)
                ),
                python_executable=str(
                    getattr(self.config, "compute_sandbox_python", "") or ""
                ).strip()
                or None,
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
                record_failure(category, rejection, execution_failure=True)
                return False
            if result.get("timed_out"):
                last_error = "sandbox_execution_timeout"
                reasoner_tool_message = SANDBOX_EXECUTION_TIMEOUT_MESSAGE
                event(
                    "compute_failure",
                    category="timeout",
                    detail=reasoner_tool_message,
                    execution_failure=True,
                )
                return False
            if result.get("returncode") != 0:
                record_failure(
                    "runtime",
                    str(result.get("stderr") or "nonzero exit")[-4000:],
                    execution_failure=True,
                )
                return False
            if not stdout.strip():
                record_failure(
                    "output",
                    "Execution exited successfully but printed no result.",
                    execution_failure=True,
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
            parent_remaining_seconds=parent_remaining,
            task_deadline_independent=not bool(getattr(self.config, "strict_action_deadline", False)),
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
                and not repair_exhausted
                and not last_execution.get("timed_out")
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
                        300,
                    )
                    if active_failure.startswith(("protocol:", "patch:", "length:")):
                        request_timeout = min(
                            request_timeout,
                            _number(
                                self.config,
                                "compute_recovery_request_timeout_seconds",
                                300,
                            ),
                        )
                    request_max_tokens = int(
                        _number(
                            self.config,
                            (
                                "compute_agent_first_round_max_tokens"
                                if first_code_round_pending
                                else "compute_agent_max_tokens"
                            ),
                            256 if first_code_round_pending else 4096,
                        )
                    )
                    raw_response = _chat(
                        self.client,
                        deadline - 0.1,
                        timeout_seconds=max(0.001, request_timeout),
                        messages=deepcopy(self.messages),
                        model=str(getattr(self.config, "intern_model", "")),
                        temperature=0.0,
                        top_p=1.0,
                        thinking_mode=not single_fast,
                        max_tokens=max(1, request_max_tokens),
                        request_label="compute_direct",
                    )
                    second_code_round_reply = second_code_round_pending
                    second_code_round_pending = False
                    reasoning_text = _reasoning_content(raw_response)
                    response = normalize_model_response(raw_response)
                    for key in usage:
                        usage[key] += response.usage.get(key, 0)
                    text = response.content or ""
                    if first_code_round_pending:
                        first_code_round_pending = False
                        assistant_reply = "\n".join(
                            part for part in (reasoning_text, text) if part
                        )
                        retain_reply(assistant_reply, accepted=False)
                        self.messages.append(
                            {
                                "role": "user",
                                "content": SECOND_ROUND_CODE_PROMPT,
                            }
                        )
                        second_code_round_pending = True
                        event(
                            "compute_second_code_round_requested",
                            response_chars=len(text),
                            reasoning_chars=len(reasoning_text),
                            finish_reason=response.finish_reason,
                        )
                        continue
                    if (
                        second_code_round_reply
                        and str(response.finish_reason or "").lower()
                        in {"length", "token_limit"}
                    ):
                        last_error = "second_code_round_length"
                        reasoner_tool_message = SECOND_CODE_ROUND_FAILURE_MESSAGE
                        event(
                            "compute_second_code_round_truncated",
                            finish_reason=response.finish_reason,
                            response_chars=len(text),
                        )
                        break
                    try:
                        kind, payload = parse_action(text)
                    except (TypeError, ValueError) as exc:
                        retain_reply(text, accepted=False)
                        if repair_pending:
                            stop_after_repair_failure("protocol", str(exc))
                            break
                        record_failure("protocol", str(exc))
                        continue
                    # A provider may report length even when the requested
                    # action wrapper is complete. Execute complete code instead
                    # of spending another long Thinking request on recovery.
                    if left() <= 0:
                        retain_reply(text, accepted=False)
                        if repair_pending:
                            stop_after_repair_failure(
                                "deadline",
                                "No time remains after the repair response.",
                            )
                            break
                        record_failure("deadline", "No time remains after model reply.")
                        continue
                    retain_reply(text, accepted=True)
                except Exception as exc:
                    category = _request_category(exc)
                    if second_code_round_pending and category == "timeout":
                        last_error = "code_generation_timeout"
                        reasoner_tool_message = SECOND_CODE_ROUND_FAILURE_MESSAGE
                        event(
                            "compute_second_code_round_timeout",
                            category=category,
                            reason=str(exc),
                        )
                        break
                    if repair_pending:
                        stop_after_repair_failure(category, str(exc))
                        break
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
                    if repair_pending:
                        stop_after_repair_failure("unresolved", last_error)
                    break

                previous = code
                was_repair = repair_pending
                repair_pending = False
                try:
                    if kind == "python_code":
                        if code:
                            candidate = str(payload)
                            if protect_supplied_contract:
                                validate_patch_contract(code, candidate)
                            code = candidate
                        else:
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
                                "kind": (
                                    "complete_code_repair"
                                    if kind == "python_code"
                                    else kind
                                ),
                                "reason": (
                                    "sandbox_feedback"
                                    if kind == "python_code"
                                    else payload.get("reason", "")
                                ),
                                "old_sha256": _hash(previous),
                                "new_sha256": _hash(code),
                            }
                        )
                    execute_current()
                except (TypeError, ValueError) as exc:
                    code = previous
                    if was_repair:
                        stop_after_repair_failure(
                            "maintenance_contract"
                            if isinstance(exc, MaintenanceError)
                            else "patch",
                            str(exc),
                        )
                    else:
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
        completed_after_parent_deadline = bool(
            completed
            and parent_deadline is not None
            and time.monotonic() > parent_deadline
        )
        if not completed:
            if repair_exhausted and last_error and not last_error.startswith(
                "code_repair_"
            ):
                last_error = f"code_repair_exhausted: {last_error}"
            elif same_failures >= max_same_failures and last_error:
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
            "tool_message": reasoner_tool_message,
            "code": code,
            "attempts": attempts,
            "events": events,
            "verification_performed": False,
            "remaining_obligations": [] if completed else [last_error],
            "code_repair_count": repair_requests_sent,
            "repair_exhausted": repair_exhausted,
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
            "parent_remaining_seconds": parent_remaining,
            "completed_after_parent_deadline": completed_after_parent_deadline,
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
