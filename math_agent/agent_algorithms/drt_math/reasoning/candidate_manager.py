from __future__ import annotations

from typing import Any, Dict, List


def pick(candidates: List[Dict[str, Any]]) -> Dict[str, Any]:
    return candidates[0] if candidates else {}
