from __future__ import annotations

from typing import Any, Dict


def build_route_policy(route: Any, parsed: Any = None) -> Dict[str, Any]:
    return {
        "route": route,
        "parsed": parsed,
    }
