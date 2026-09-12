"""Detect and isolate degenerated model generations.

The guard is deliberately deterministic.  It does not judge mathematical
correctness; it only detects text-shape failures that must not be fed back as
the next assistant history, such as a short fragment repeated until the model
hits the token limit.
"""

from __future__ import annotations

from difflib import SequenceMatcher
import hashlib
import re
from typing import Any


_TOKEN_RE = re.compile(r"\S+")
_PUNCT_RE = re.compile(r"[^a-z0-9\u4e00-\u9fff]+")


def inspect_generation(
    text: str,
    *,
    finish_reason: str | None = None,
    min_clean_chars: int = 80,
) -> dict[str, Any]:
    """Return a deterministic health report and clean history prefix."""

    original = str(text or "")
    stripped = original.strip()
    finish = str(finish_reason or "")
    if not stripped:
        return {
            "generation_status": "empty",
            "generation_degenerated": True,
            "original_chars": 0,
            "repeat_fragment": "",
            "repeat_count": 0,
            "clean_prefix": "",
            "clean_prefix_chars": 0,
            "usable_as_history": False,
            "finish_reason": finish,
            "degeneration_reason": "empty_output",
        }

    repeat = _find_consecutive_token_repeat(original)
    degenerated = repeat is not None
    if repeat:
        clean_prefix = original[: repeat["start"]].rstrip()
        repeat_fragment = repeat["fragment"]
        repeat_count = int(repeat["count"])
        reason = "consecutive_ngram_repeat"
    else:
        clean_prefix = stripped
        repeat_fragment = ""
        repeat_count = 0
        reason = ""

    clean_prefix = _trim_incomplete_tail(clean_prefix)
    usable = len(clean_prefix.strip()) >= int(min_clean_chars)
    status = "degenerated" if degenerated else "ok"
    if finish in {"length", "token_limit"} and not degenerated:
        status = "length_truncated"

    return {
        "generation_status": status,
        "generation_degenerated": degenerated,
        "original_chars": len(original),
        "repeat_fragment": repeat_fragment,
        "repeat_count": repeat_count,
        "clean_prefix": clean_prefix.strip(),
        "clean_prefix_chars": len(clean_prefix.strip()),
        "usable_as_history": bool(usable),
        "finish_reason": finish,
        "degeneration_reason": reason,
    }


def detect_cross_round_loop(
    previous_rounds: list[dict[str, Any]],
    current_text: str,
    *,
    similarity_threshold: float = 0.92,
) -> dict[str, Any]:
    """Detect exact or very high-similarity repeats against earlier rounds."""

    current_norm = normalize_for_repeat(current_text)
    signals: list[dict[str, Any]] = []
    if not current_norm:
        return {
            "loop_detected": False,
            "signals": [],
            "current_hash": "",
        }

    current_hash = hashlib.sha256(current_norm.encode("utf-8")).hexdigest()
    for item in previous_rounds:
        prior_text = str(
            item.get("clean_content")
            or item.get("content")
            or item.get("llm_response")
            or ""
        )
        prior_norm = normalize_for_repeat(prior_text)
        if not prior_norm:
            continue
        if current_norm == prior_norm:
            signals.append(
                {
                    "type": "exact_normalized_repeat",
                    "against_round": item.get("round"),
                    "similarity": 1.0,
                }
            )
            continue
        score = SequenceMatcher(
            None,
            current_norm[:12000],
            prior_norm[:12000],
        ).ratio()
        if score >= similarity_threshold:
            signals.append(
                {
                    "type": "high_similarity_repeat",
                    "against_round": item.get("round"),
                    "similarity": round(score, 4),
                }
            )

    return {
        "loop_detected": bool(signals),
        "signals": signals,
        "current_hash": current_hash,
    }


def normalize_for_repeat(text: str) -> str:
    """Normalize text for repeat detection while preserving math identifiers."""

    value = str(text or "").lower()
    value = re.sub(r"\s+", "", value)
    return _PUNCT_RE.sub("", value)


def _find_consecutive_token_repeat(text: str) -> dict[str, Any] | None:
    tokens = [
        {
            "text": match.group(0),
            "start": match.start(),
            "end": match.end(),
        }
        for match in _TOKEN_RE.finditer(text)
    ]
    if len(tokens) < 16:
        return None

    best: dict[str, Any] | None = None
    max_ngram = min(12, len(tokens) // 4)
    for width in range(1, max_ngram + 1):
        index = 0
        while index + width * 8 <= len(tokens):
            pattern = tuple(item["text"] for item in tokens[index : index + width])
            fragment = _fragment_text(tokens, index, width)
            if not _valid_repeat_fragment(fragment, pattern):
                index += 1
                continue
            count = 1
            cursor = index + width
            while cursor + width <= len(tokens):
                current = tuple(
                    item["text"] for item in tokens[cursor : cursor + width]
                )
                if current != pattern:
                    break
                count += 1
                cursor += width
            if count >= 8:
                candidate = {
                    "start": tokens[index]["start"],
                    "end": tokens[cursor - 1]["end"],
                    "fragment": fragment,
                    "count": count,
                    "width": width,
                }
                if best is None or candidate["start"] < best["start"]:
                    best = candidate
                index = cursor
            else:
                index += 1
    return best


def _fragment_text(tokens: list[dict[str, Any]], start: int, width: int) -> str:
    begin = int(tokens[start]["start"])
    end = int(tokens[start + width - 1]["end"])
    return " ".join(str(item["text"]) for item in tokens[start : start + width]) or ""


def _valid_repeat_fragment(fragment: str, pattern: tuple[str, ...]) -> bool:
    compact = re.sub(r"\s+", "", fragment)
    if len(compact) < 3 or len(compact) > 80:
        return False
    if compact in {".", ",", ";", ":", ")", "(", "-", "="}:
        return False
    if all(token in {")", "(", ",", ";", ":", ".", "-"} for token in pattern):
        return False
    return True


def _trim_incomplete_tail(text: str) -> str:
    """Drop only an unsafe trailing fragment, preserving complete formulas."""

    value = str(text or "").rstrip()
    if not value:
        return value
    if _has_unclosed_math_or_group(value) or _has_dangling_tail(value):
        boundary = _last_safe_boundary(value)
        if boundary >= max(20, int(len(value) * 0.35)):
            return value[:boundary].rstrip()
    return value


def _has_unclosed_math_or_group(value: str) -> bool:
    if value.count("$") % 2:
        return True
    if value.count(r"\[") != value.count(r"\]"):
        return True
    if value.count(r"\(") != value.count(r"\)"):
        return True
    if value.count("$") % 2:
        return True
    pairs = {"(": ")", "[": "]", "{": "}"}
    stack: list[str] = []
    escaped = False
    for char in value:
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
            continue
        if char in pairs:
            stack.append(pairs[char])
        elif stack and char == stack[-1]:
            stack.pop()
    return bool(stack)


def _has_dangling_tail(value: str) -> bool:
    tail = value[-80:].strip()
    if not tail:
        return False
    if re.search(r"(=|\\leq|\\geq|\\cdot|\\frac|\\sqrt|[+\-*/^,;:])$", tail):
        return True
    return bool(
        re.search(
            r"\b(and|or|then|therefore|because|since|with|where|for|if|when|so|hence)$",
            tail,
            re.IGNORECASE,
        )
    )


def _last_safe_boundary(value: str) -> int:
    markers = (". ", ".\n", "。", "；", ";\n", "\n\n", "! ", "? ")
    positions = [value.rfind(marker) + len(marker) for marker in markers]
    return max(positions)

__all__ = [
    "detect_cross_round_loop",
    "inspect_generation",
    "normalize_for_repeat",
]

