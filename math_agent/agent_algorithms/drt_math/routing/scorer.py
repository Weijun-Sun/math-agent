from __future__ import annotations

from typing import Any, Dict


def score(route: Any, candidate: Dict[str, Any]) -> Dict[str, Any]:
    return {"route": route, "candidate": candidate}
