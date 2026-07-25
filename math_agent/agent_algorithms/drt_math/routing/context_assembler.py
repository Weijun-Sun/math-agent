from __future__ import annotations

from typing import Any, Dict


def assemble(route: Any, parsed: Any = None) -> Dict[str, Any]:
    return {"route": route, "parsed": parsed}
