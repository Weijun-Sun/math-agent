"""Lean 4 静态形式化代码验证模块。

功能：
1. 接收包含 Lean 4 代码的字符串。
2. 提取代码块并写入临时 .lean 文件。
3. 调用本地 Lean 4 编译器 (`lean --json`) 进行静态类型检查与定理证明校验。
4. 如果本地未安装 Lean 4，提供平滑的退路提示 (Soft Fallback)，不影响主流程。
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass
class LeanVerificationResult:
    success: bool
    installed: bool
    errors: List[Dict[str, Any]]
    raw_output: str
    message: str


LEAN_CODE_BLOCK_PATTERN = re.compile(
    r"```lean4?\s*(.*?)```",
    re.DOTALL | re.IGNORECASE,
)


def extract_lean_code(text: str) -> str:
    """从文本或思维链中提取 ```lean ... ``` 代码块。"""
    match = LEAN_CODE_BLOCK_PATTERN.search(text)
    if match:
        return match.group(1).strip()
    # 如果没有 markdown 包裹，判断是否包含 Lean 核心关键字
    if "theorem " in text or "def " in text or "lemma " in text:
        return text.strip()
    return ""


def verify_lean4_code(code_or_text: str, timeout: int = 15) -> LeanVerificationResult:
    """调用本地 Lean 4 编译器校验代码正确性。"""
    code = extract_lean_code(code_or_text)
    if not code:
        return LeanVerificationResult(
            success=False,
            installed=True,
            errors=[],
            raw_output="",
            message="No Lean 4 code block found in input.",
        )

    lean_executable = shutil.which("lean")
    if not lean_executable:
        return LeanVerificationResult(
            success=False,
            installed=False,
            errors=[],
            raw_output="",
            message="Lean 4 executable ('lean') not found on system PATH. Triggering soft fallback.",
        )

    try:
        with tempfile.NamedTemporaryFile(suffix=".lean", mode="w", delete=False, encoding="utf-8") as f:
            f.write(code)
            temp_path = f.name

        cmd = [lean_executable, "--json", temp_path]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)

        messages = []
        for line in res.stdout.strip().split("\n"):
            if not line.strip():
                continue
            try:
                messages.append(json.loads(line))
            except Exception:
                pass

        errors = [m for m in messages if m.get("severity") == "error"]
        success = (len(errors) == 0) and (res.returncode == 0)

        return LeanVerificationResult(
            success=success,
            installed=True,
            errors=errors,
            raw_output=res.stdout,
            message="Lean 4 formal verification passed with 0 errors." if success else f"Found {len(errors)} compilation errors.",
        )

    except subprocess.TimeoutExpired:
        return LeanVerificationResult(
            success=False,
            installed=True,
            errors=[{"severity": "error", "caption": "Timeout"}],
            raw_output="",
            message=f"Lean 4 compilation timed out after {timeout} seconds.",
        )
    except Exception as e:
        return LeanVerificationResult(
            success=False,
            installed=True,
            errors=[{"severity": "error", "caption": str(e)}],
            raw_output="",
            message=f"Execution error: {e}",
        )
