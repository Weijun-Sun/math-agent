"""Small-process execution boundary for generated Python code.

This is an experiment harness, not a container-grade security boundary. For
untrusted production code, add an OS/container sandbox before enabling it.
"""

from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any


ALLOWED_MODULES = {
    "bisect",
    "cmath",
    "collections",
    "decimal",
    "fractions",
    "functools",
    "heapq",
    "itertools",
    "math",
    "networkx",
    "numpy",
    "pandas",
    "scipy",
    "statistics",
    "sympy",
}

FORBIDDEN_NAMES = {
    "__import__",
    "breakpoint",
    "compile",
    "eval",
    "exec",
    "globals",
    "input",
    "locals",
    "open",
    "__builtins__",
}
FORBIDDEN_MODULES = {
    "builtins",
    "ctypes",
    "http",
    "importlib",
    "inspect",
    "multiprocessing",
    "os",
    "pathlib",
    "pickle",
    "platform",
    "requests",
    "resource",
    "runpy",
    "shutil",
    "signal",
    "site",
    "socket",
    "subprocess",
    "sys",
    "tempfile",
    "threading",
    "urllib",
    "zipfile",
}

# These calls can recover interpreter internals even when imports and direct
# dunder attributes are blocked. The compute agent has no reason to use them.
FORBIDDEN_CALLS = {
    "__import__",
    "compile",
    "eval",
    "exec",
    "getattr",
    "setattr",
    "delattr",
    "globals",
    "locals",
    "vars",
    "dir",
    "help",
    "breakpoint",
}


@dataclass(slots=True)
class SandboxResult:
    accepted: bool
    returncode: int | None
    stdout: str
    stderr: str
    timed_out: bool
    elapsed_seconds: float
    rejection_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CodeSandbox:
    def __init__(
        self,
        *,
        timeout_seconds: float = 10.0,
        max_output_chars: int = 20000,
        python_executable: str | None = None,
    ) -> None:
        self.timeout_seconds = max(0.1, float(timeout_seconds))
        self.max_output_chars = max(1000, int(max_output_chars))
        # Use the interpreter that runs the host by default.  A deployment may
        # explicitly point the sandbox at its prepared virtual environment.
        self.python_executable = str(python_executable or sys.executable).strip()

    @staticmethod
    def validate(code: str) -> tuple[bool, str]:
        source = str(code or "").strip()
        if not source:
            return False, "empty_code"
        try:
            tree = ast.parse(source, mode="exec")
        except (MemoryError, SyntaxError, TypeError, ValueError) as exc:
            return False, f"syntax_error:{getattr(exc, 'msg', str(exc))}"
        has_standard_main_guard = bool(
            re.search(
                r"\bif\s+__name__\s*==\s*['\"]__main__['\"]\s*:",
                source,
            )
        )
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
                return False, f"forbidden_name:{node.id}"
            if isinstance(node, ast.Call):
                function_name = (
                    node.func.id
                    if isinstance(node.func, ast.Name)
                    else node.func.attr
                    if isinstance(node.func, ast.Attribute)
                    else ""
                )
                if function_name in FORBIDDEN_CALLS:
                    return False, f"forbidden_call:{function_name}"
            if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
                return False, f"forbidden_attribute:{node.attr}"
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if "__" in node.value and not (
                    has_standard_main_guard
                    and node.value in {"__name__", "__main__"}
                ):
                    return False, "forbidden_dunder_string"
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".", 1)[0]
                    if root not in ALLOWED_MODULES:
                        return False, f"module_not_allowed:{root}"
            if isinstance(node, ast.ImportFrom):
                root = str(node.module or "").split(".", 1)[0]
                if root not in ALLOWED_MODULES:
                    return False, f"module_not_allowed:{root}"
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("__"):
                return False, "forbidden_dunder_function"
        return True, ""

    def run(self, code: str) -> SandboxResult:
        import time

        started = time.perf_counter()
        try:
            valid, reason = self.validate(code)
            if not valid:
                return SandboxResult(
                    False,
                    None,
                    "",
                    "",
                    False,
                    round(time.perf_counter() - started, 3),
                    reason,
                )
            with tempfile.TemporaryDirectory(prefix="compute_agent_") as directory:
                script = Path(directory) / "generated_compute.py"
                script.write_text(str(code), encoding="utf-8")
                # Keep the minimum Windows runtime variables needed to start Python;
                # omit application secrets and the rest of the caller environment.
                env = {
                    key: os.environ[key]
                    for key in ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP")
                    if os.environ.get(key)
                }
                env["PYTHONIOENCODING"] = "utf-8"
                # Bound native-library workers inside the task's resource budget.
                for variable in (
                    "OPENBLAS_NUM_THREADS",
                    "OMP_NUM_THREADS",
                    "MKL_NUM_THREADS",
                ):
                    env[variable] = "1"
                popen_kwargs: dict[str, Any] = {
                    "cwd": directory,
                    "env": env,
                    "stdout": subprocess.PIPE,
                    "stderr": subprocess.PIPE,
                    "text": True,
                    "encoding": "utf-8",
                    "errors": "replace",
                }
                if os.name == "nt":
                    popen_kwargs["creationflags"] = getattr(
                        subprocess, "CREATE_NEW_PROCESS_GROUP", 0
                    )
                else:
                    popen_kwargs["start_new_session"] = True
                    try:
                        import resource

                        def limit_child() -> None:
                            cpu_limit = max(1, int(self.timeout_seconds) + 1)
                            resource.setrlimit(
                                resource.RLIMIT_CPU, (cpu_limit, cpu_limit)
                            )
                            memory_limit = 2 * 1024 * 1024 * 1024
                            resource.setrlimit(
                                resource.RLIMIT_AS, (memory_limit, memory_limit)
                            )

                        popen_kwargs["preexec_fn"] = limit_child
                    except (ImportError, AttributeError):
                        pass
                # Keep environment variables isolated, but do not use ``-I``:
                # ``-I`` also disables the user site-packages directory.  A
                # normal ``python -m pip install --user -r requirements.txt``
                # then makes numpy/scipy visible to the host but invisible to
                # the compute child.  The environment is already explicitly
                # reduced above, so ``-E`` gives us dependency visibility
                # without inheriting application environment variables.
                process = subprocess.Popen(
                    [self.python_executable, "-E", str(script)],
                    **popen_kwargs,
                )
                try:
                    stdout, stderr = process.communicate(timeout=self.timeout_seconds)
                except subprocess.TimeoutExpired as exc:
                    if os.name == "nt":
                        process.kill()
                    else:
                        try:
                            os.killpg(process.pid, 9)
                        except (AttributeError, ProcessLookupError, PermissionError):
                            process.kill()
                    stdout, stderr = process.communicate()
                    return SandboxResult(
                        True,
                        None,
                        str(stdout or exc.stdout or "")[: self.max_output_chars],
                        str(stderr or exc.stderr or "")[: self.max_output_chars],
                        True,
                        round(time.perf_counter() - started, 3),
                    )
            return SandboxResult(
                True,
                process.returncode,
                str(stdout or "")[: self.max_output_chars],
                str(stderr or "")[: self.max_output_chars],
                False,
                round(time.perf_counter() - started, 3),
            )
        except Exception as exc:
            return SandboxResult(
                False,
                None,
                "",
                str(exc),
                False,
                round(time.perf_counter() - started, 3),
                f"sandbox_exception:{type(exc).__name__}",
            )


__all__ = ["CodeSandbox", "SandboxResult"]
