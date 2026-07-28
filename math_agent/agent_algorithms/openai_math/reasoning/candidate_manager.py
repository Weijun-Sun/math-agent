# OpenAI-Math 候选管理模块：维护候选答案、候选来源和选择辅助信息。
from __future__ import annotations

from typing import Any, Dict, List


def pick(candidates: List[Dict[str, Any]]) -> Dict[str, Any]:
    return candidates[0] if candidates else {}

