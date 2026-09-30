"""Deterministic checks for generated computation programs.

This module never asks a model whether a result is correct.  It only checks
artifacts that can be established from the Python AST and the real sandbox
record.  Mathematical judgment remains with the persistent CodeAgent, which
receives a structured failure and repairs its own workspace.
"""

from __future__ import annotations

import ast
from collections.abc import Mapping
import re
from typing import Any

from .check_result import PASS, REPAIR_CODE, REVISE_MODEL, ValidationResult


def _execution_dict(execution: Any) -> dict[str, Any]:
    if hasattr(execution, "to_dict"):
        data = execution.to_dict()
    elif isinstance(execution, Mapping):
        data = dict(execution)
    else:
        data = {}
    return {
        "accepted": bool(data.get("accepted")),
        "returncode": data.get("returncode"),
        "stdout": str(data.get("stdout") or ""),
        "stderr": str(data.get("stderr") or ""),
        "timed_out": bool(data.get("timed_out")),
        "rejection_reason": str(data.get("rejection_reason") or ""),
    }


def _failure_signature(execution: Mapping[str, Any]) -> tuple[str, str]:
    rejection = str(execution.get("rejection_reason") or "").strip()
    stderr = str(execution.get("stderr") or "").strip()
    text = "\n".join(part for part in (rejection, stderr) if part)
    if execution.get("timed_out"):
        return "SandboxTimeout", "sandbox_timeout"
    if not execution.get("accepted"):
        return "SandboxRejected", rejection or "sandbox_rejected_code"
    if execution.get("returncode") != 0:
        match = re.search(
            r"(?m)^([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception))(?::([^\r\n]*))?$",
            text,
        )
        if match:
            error_type = match.group(1)
            message = re.sub(r"\s+", " ", match.group(2) or "").strip()
            if error_type == "KeyError":
                message = "missing mapping key"
            return error_type, f"{error_type}:{message}"[:1000]
        return "ProcessFailure", f"returncode:{execution.get('returncode')}"
    if not str(execution.get("stdout") or "").strip():
        return "EmptyOutput", "empty_stdout"
    return "", ""


def _is_main_guard(test: ast.expr) -> bool:
    return (
        isinstance(test, ast.Compare)
        and isinstance(test.left, ast.Name)
        and test.left.id == "__name__"
        and len(test.ops) == 1
        and isinstance(test.ops[0], ast.Eq)
        and len(test.comparators) == 1
        and isinstance(test.comparators[0], ast.Constant)
        and test.comparators[0].value == "__main__"
    )


class _ExecutableBody(ast.NodeVisitor):
    """Collect direct assertions and named calls, without entering dormant defs."""

    def __init__(self) -> None:
        self.assertions: list[ast.Assert] = []
        self.calls: set[str] = set()
        self.definitions: dict[str, ast.FunctionDef] = {}

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self.definitions[node.name] = node

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        pass  # Calling an async function does not execute its body.

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        pass  # Methods need a separate receiver-sensitive call analysis.

    def visit_Lambda(self, node: ast.Lambda) -> None:
        pass

    def visit_If(self, node: ast.If) -> None:
        if _is_main_guard(node.test):
            branch = node.body
        elif isinstance(node.test, ast.Constant) and isinstance(node.test.value, bool):
            branch = node.body if node.test.value else node.orelse
        else:
            self.generic_visit(node)
            return
        for statement in branch:
            self.visit(statement)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name):
            self.calls.add(node.func.id)
        self.generic_visit(node)

    def visit_Assert(self, node: ast.Assert) -> None:
        if not (isinstance(node.test, ast.Constant) and node.test.value is True):
            self.assertions.append(node)
        self.generic_visit(node)


def _reachable_smoke_assertions(tree: ast.Module) -> bool:
    module = _ExecutableBody()
    for statement in tree.body:
        module.visit(statement)
    if module.assertions:
        return True

    pending = [(name, module.definitions) for name in module.calls]
    visited: set[int] = set()
    while pending:
        name, scope = pending.pop()
        definition = scope.get(name)
        if definition is None or id(definition) in visited:
            continue
        visited.add(id(definition))
        body = _ExecutableBody()
        for statement in definition.body:
            body.visit(statement)
        if body.assertions:
            return True
        next_scope = {**scope, **body.definitions}
        pending.extend((called, next_scope) for called in body.calls)
    return False


def _ast_checks(
    code: str,
    *,
    require_smoke_test: bool = False,
) -> tuple[list[str], list[str]]:
    checks: list[str] = []
    issues: list[str] = []
    source = str(code or "").strip()
    if not source:
        return checks, ["python_code_required"]
    try:
        tree = ast.parse(source, mode="exec")
    except (SyntaxError, TypeError, ValueError) as exc:
        return checks, [f"syntax_error:{getattr(exc, 'msg', str(exc))}"]
    checks.append("python_syntax")
    has_print = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "print"
        for node in ast.walk(tree)
    )
    if not has_print:
        issues.append("result_output_missing:use_print_for_the_computed_result")
    else:
        checks.append("result_output_present")
    assertions = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
    if assertions:
        checks.append("embedded_smoke_assertions_present")
    if require_smoke_test:
        if not _reachable_smoke_assertions(tree):
            issues.append("executable_top_level_smoke_assertion_required_for_finite_computation")
        else:
            checks.append("meaningful_smoke_assertion_present")
    if any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"eval", "exec", "open"}
        for node in ast.walk(tree)
    ):
        issues.append("unsafe_dynamic_execution")
    return checks, issues


def deterministic_code_check(
    *,
    modeling_result: str,
    code: str,
    execution: Any,
    require_smoke_test: bool = False,
) -> ValidationResult:
    """Return PASS only for a usable, traceable sandbox artifact."""

    if not str(modeling_result or "").strip():
        return ValidationResult(
            status=REVISE_MODEL,
            is_trustworthy=False,
            reason="missing_modeling_result",
            model_issues=["missing_modeling_result"],
            remaining_obligations=["modeling_result_required"],
        )
    checks, ast_issues = _ast_checks(
        code,
        require_smoke_test=bool(require_smoke_test),
    )
    data = _execution_dict(execution)
    error_type, signature = _failure_signature(data)
    if ast_issues or error_type:
        issues = [*ast_issues, *([signature] if error_type else [])]
        reason = str(data.get("rejection_reason") or signature or issues[0])
        feedback = (
            f"ERROR_TYPE: {error_type}\nFAILURE_SIGNATURE: {signature}\n"
            f"TRACEBACK:\n{data.get('stderr') or 'none'}\n"
            "ROOT_CAUSE: inspect the failing line and preserve the workspace "
            "representation before making a minimal patch."
        ) if error_type else "\n".join(issues)
        return ValidationResult(
            status=REPAIR_CODE,
            is_trustworthy=False,
            reason=reason,
            code_issues=issues,
            repair_feedback=feedback,
            validation_summary=reason,
            remaining_obligations=issues,
        )
    checks.extend(["sandbox_exit_zero", "sandbox_not_timed_out", "stdout_nonempty"])
    return ValidationResult(
        status=PASS,
        is_trustworthy=True,
        reason="deterministic_sandbox_and_code_checks_passed",
        result=str(data.get("stdout") or "").strip(),
        validation_summary="deterministic_sandbox_and_code_checks_passed",
        remaining_obligations=[],
        checks=checks,
    )


__all__ = ["deterministic_code_check"]
