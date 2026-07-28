# OpenAI-Math 证据策略模块：判断哪些数学结论必须绑定工具证据。
from __future__ import annotations

from typing import Any, Dict


def build_evidence_policy(state: Dict[str, Any]) -> Dict[str, Any]:
    return {"state": state}

