# OpenAI-Math 上下文装配模块：把路由结果、技能和工具说明组装为推理上下文。
from __future__ import annotations

from typing import Any, Dict


def assemble(route: Any, parsed: Any = None) -> Dict[str, Any]:
    return {"route": route, "parsed": parsed}

