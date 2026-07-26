# OpenAI-Math 路由策略模块：约束路由调整、能力扩展和重路由触发条件。
from __future__ import annotations

from typing import Any, Dict


def build_route_policy(route: Any, parsed: Any = None) -> Dict[str, Any]:
    return {
        "route": route,
        "parsed": parsed,
    }

