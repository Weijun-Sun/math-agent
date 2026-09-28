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
_SENTENCE_END_RE = re.compile(
    r"(?:[。！？；]+[\"'’”」』)]*|[.!?;]+[\"'’”」』)]*(?:\s+|$))"
)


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

    repeat = _find_repeated_sentence_block(original) or _find_consecutive_token_repeat(original)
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

    before_tail_trim = clean_prefix
    clean_prefix = _trim_incomplete_tail(
        clean_prefix,
        force_truncated=finish in {"length", "token_limit"} and repeat is None,
    )
    clean_reason = reason
    if not clean_prefix and stripped and not degenerated:
        # A truncated response is still useful evidence. If no sentence
        # boundary is available, retain it instead of dropping the whole turn.
        clean_prefix = stripped
        clean_reason = ",".join(filter(None, (clean_reason, "unsafe_tail_preserved")))
    if len(clean_prefix) < len(before_tail_trim):
        clean_reason = ",".join(filter(None, (clean_reason, "incomplete_truncated_tail")))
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
        "removed_chars": max(0, len(original) - len(clean_prefix.strip())),
        "usable_as_history": bool(usable),
        "finish_reason": finish,
        "degeneration_reason": reason,
        "clean_reason": clean_reason,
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
                    "start": tokens[index + width]["start"],
                    "end": tokens[cursor - 1]["end"],
                    "fragment": fragment,
                    "count": count,
                    "width": width,
                    "kind": "token_loop",
                }
                if best is None or candidate["start"] < best["start"]:
                    best = candidate
                index = cursor
            else:
                index += 1
    return best


def _find_repeated_sentence_block(text: str) -> dict[str, Any] | None:
    """Find adjacent repeated sentence blocks and preserve their first copy."""

    spans: list[tuple[int, int, str]] = []
    start = 0
    for match in _SENTENCE_END_RE.finditer(text):
        end = match.end()
        chunk = text[start:end]
        if chunk.strip():
            spans.append((start, end, chunk))
        start = end
    if start < len(text) and text[start:].strip():
        spans.append((start, len(text), text[start:]))
    if len(spans) < 2:
        return None

    normalized = [normalize_for_repeat(chunk) for _, _, chunk in spans]
    best: dict[str, Any] | None = None
    max_width = min(8, len(spans) // 2)
    for width in range(1, max_width + 1):
        for index in range(len(spans) - 2 * width + 1):
            block = tuple(normalized[index : index + width])
            block_chars = sum(map(len, block))
            if block_chars < (36 if width == 1 else 80) or not all(block):
                continue
            count = 1
            cursor = index + width
            while tuple(normalized[cursor : cursor + width]) == block:
                count += 1
                cursor += width
            if count < 2:
                continue
            candidate = {
                "start": spans[index + width][0],
                "end": spans[cursor - 1][1],
                "fragment": " ".join(
                    chunk.strip() for _, _, chunk in spans[index : index + width]
                ),
                "count": count,
                "width": width,
                "kind": "sentence_block",
            }
            if best is None or candidate["start"] < best["start"]:
                best = candidate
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


def _trim_incomplete_tail(text: str, *, force_truncated: bool = False) -> str:
    """Drop only an unsafe trailing fragment, preserving complete formulas."""

    value = str(text or "").rstrip()
    if not value:
        return value
    unclosed = _has_unclosed_math_or_group(value)
    dangling = _has_dangling_tail(value)
    if not (unclosed or dangling or force_truncated):
        return value
    if force_truncated and not (unclosed or dangling) and _ends_at_complete_boundary(value):
        prior_boundary = _last_safe_boundary(value[:-1])
        if prior_boundary > 0:
            return value[:prior_boundary].rstrip()
        return value

    minimum_boundary = int(len(value) * 0.35)
    if len(value) >= 80:
        minimum_boundary = max(20, minimum_boundary)
    boundary = _last_safe_boundary(value)
    if boundary >= len(value):
        boundary = _last_safe_boundary(value[:-1])
    if boundary >= minimum_boundary:
        return value[:boundary].rstrip()
    if force_truncated and boundary == 0:
        return ""
    return value


def _ends_at_complete_boundary(value: str) -> bool:
    return bool(
        re.search(r"(?:[.!?。！？；;][\"'’”」』)]*|\\\]|\\\)|[}\]])$", value)
    )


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
            r"\b(and|or|then|therefore|because|since|with|where|for|if|when|so|hence|on|at|to|from|of|in|into|onto|under|over|between|across|through|within)$",
            tail,
            re.IGNORECASE,
        )
    )


def _last_safe_boundary(value: str) -> int:
    positions = [
        match.end()
        for match in re.finditer(r"[。！？；]|[.!?;](?=\s|$)", value)
    ]
    positions.extend(
        value.rfind(marker) + len(marker)
        for marker in ("\n\n",)
        if marker in value
    )
    return max(positions, default=0)

__all__ = [
    "detect_cross_round_loop",
    "inspect_generation",
    "normalize_for_repeat",
]

