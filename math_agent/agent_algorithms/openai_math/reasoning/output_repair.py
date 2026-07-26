# OpenAI-Math 协议修复模块：修复模型输出中的 JSON 和协议格式问题。
from __future__ import annotations

from typing import Any


def repair(text: str, recover_fn=None):  # noqa: ANN001
    if recover_fn is None:
        return text
    return recover_fn(text)

