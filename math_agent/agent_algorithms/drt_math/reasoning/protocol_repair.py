from __future__ import annotations

from typing import Any


def repair(text: str, recover_fn=None):  # noqa: ANN001
    if recover_fn is None:
        return text
    return recover_fn(text)
