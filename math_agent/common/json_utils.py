from __future__ import annotations

import json
from typing import Any


def loads(text: str) -> Any:
    return json.loads(text)


def dumps(value: Any, *, indent: int | None = None) -> str:
    return json.dumps(value, ensure_ascii=False, indent=indent)
