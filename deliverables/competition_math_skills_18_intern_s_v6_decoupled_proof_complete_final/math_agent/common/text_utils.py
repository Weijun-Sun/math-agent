from __future__ import annotations

import re


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def strip_markers(text: str) -> str:
    value = str(text or "")
    return value.replace("[[ANSWER_BEGIN]]", "").replace("[[ANSWER_END]]", "").strip()
