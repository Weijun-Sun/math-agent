# OpenAI-Math 路由评分模块：为候选领域、方法和工具集合计算优先级。
from __future__ import annotations

from typing import Any, Dict


def score(route: Any, candidate: Dict[str, Any]) -> Dict[str, Any]:
    return {"route": route, "candidate": candidate}

