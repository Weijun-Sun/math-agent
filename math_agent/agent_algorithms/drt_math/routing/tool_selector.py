from __future__ import annotations

from typing import Iterable, List


def select(tools: Iterable[str], limit: int = 8) -> List[str]:
    return list(tools)[:limit]
