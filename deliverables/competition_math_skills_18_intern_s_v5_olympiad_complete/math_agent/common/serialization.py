from __future__ import annotations

from dataclasses import asdict, is_dataclass
from typing import Any


def to_dict(value: Any) -> Any:
    if is_dataclass(value):
        return asdict(value)
    return value
