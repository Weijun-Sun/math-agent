"""Deterministically retain the first round's original modeling passage."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


_META_START_PATTERNS = (
    r"(?i)^the user wants me to\b",
    r"(?i)^the user specifically asks\b",
    r"(?i)^so i need to\b",
    r"(?i)^let me parse the problem\b",
    r"(?i)^let me think\b",
    r"(?i)^i need to\b",
    r"(?i)^i should\b",
    r"(?i)^we should\b",
    r"(?i)^now i need to\b",
    r"(?i)^we need to solve:\s*",
)

_DERIVATION_START_PATTERNS = (
    r"(?i)^after that\b",
    r"(?i)^then we continue\b",
    r"(?i)^now compute\b",
    r"(?i)^now we compute\b",
    r"(?i)^now solve\b",
    r"(?i)^now we solve\b",
    r"(?i)^case\s+\d+\b",
    r"(?i)^for case\b",
    r"(?i)^finally\b",
    r"(?i)^therefore the answer\b",
    r"(?i)\bactual counting argument\b",
    r"(?i)\bfinal answer\b",
    r"因此答案是|综上答案|最终答案|分情况计算如下|下面进行完整证明",
)


def _clean(value: Any) -> str:
    text = str(value or "").strip()
    text = re.sub(r"^```(?:json|text|markdown)?\s*", "", text, flags=re.IGNORECASE)
    return re.sub(r"\s*```$", "", text).strip()


def _is_meta_paragraph(paragraph: str) -> bool:
    text = paragraph.strip()
    return not text or text.startswith("```") or any(
        re.search(pattern, text) for pattern in _META_START_PATTERNS
    )


def _is_derivation_start(paragraph: str) -> bool:
    text = paragraph.strip()
    return bool(text) and any(
        re.search(pattern, text) for pattern in _DERIVATION_START_PATTERNS
    )


def extract_problem_modeling_raw(
    reasoning_text: str,
    *,
    max_paragraphs: int = 6,
    max_chars: int = 4000,
) -> str:
    """Select an opening, contiguous passage without summarizing or inventing."""

    text = _clean(reasoning_text)
    if not text:
        return ""

    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    selected: list[str] = []
    total_chars = 0
    limit = max(1, int(max_paragraphs))
    char_limit = max(1, int(max_chars))

    for paragraph in paragraphs:
        if _is_meta_paragraph(paragraph):
            continue
        if selected and _is_derivation_start(paragraph):
            break
        extra = len(paragraph) + (2 if selected else 0)
        if selected and total_chars + extra > char_limit:
            break
        if not selected and len(paragraph) > char_limit:
            boundary = max(
                paragraph.rfind(marker, 0, char_limit)
                for marker in (". ", "? ", "! ", "。", "？", "！", "; ", "；")
            )
            if boundary > 0:
                paragraph = paragraph[: boundary + 1].rstrip()
            else:
                paragraph = paragraph[:char_limit].rstrip()
        selected.append(paragraph)
        total_chars += len(paragraph) + (2 if len(selected) > 1 else 0)
        if len(selected) >= limit or total_chars >= char_limit:
            break

    return "\n\n".join(selected).strip()


@dataclass(slots=True)
class ProblemModelingAgent:
    """Local extractor; the selected text always comes from the Reasoner's output."""

    max_paragraphs: int = 6
    max_chars: int = 4000

    def extract(self, reasoning_text: str) -> str:
        return extract_problem_modeling_raw(
            reasoning_text,
            max_paragraphs=self.max_paragraphs,
            max_chars=self.max_chars,
        )


__all__ = ["ProblemModelingAgent", "extract_problem_modeling_raw"]
