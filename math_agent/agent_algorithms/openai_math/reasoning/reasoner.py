# OpenAI-Math 推理器模块：构造模型输入、调用策略模型并获得下一步动作。
from __future__ import annotations

from typing import Any, Dict


def build_policy_prompt(state: Dict[str, Any]) -> Dict[str, Any]:
    return {"state": state}

