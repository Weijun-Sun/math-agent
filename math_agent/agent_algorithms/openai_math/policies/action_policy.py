# OpenAI-Math 动作策略模块：定义模型动作是否允许继续执行的确定性规则。
from __future__ import annotations

from typing import Any, Dict


def build_action_policy(state: Dict[str, Any]) -> Dict[str, Any]:
    return {"state": state}

