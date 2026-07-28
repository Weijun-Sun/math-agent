# OpenAI-Math 工具选择模块：从全局工具目录中筛选本题可暴露的 active tools。
from __future__ import annotations

from typing import Iterable, List


def select(tools: Iterable[str], limit: int = 8) -> List[str]:
    return list(tools)[:limit]

