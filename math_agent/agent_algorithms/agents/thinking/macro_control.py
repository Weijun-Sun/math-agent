"""Compact state extraction for truncated Reasoner turns.

The Reasoner conversation remains the source of mathematical truth. This
module only merges information already present in a truncated turn into one
small working state; it never solves, verifies, or plans for the Reasoner.
"""

from __future__ import annotations

from html import escape
import json
import re
from typing import Any, Mapping

from math_agent.agent_algorithms.agents.model_response import normalize_model_response


MACRO_CONTROLLER_SYSTEM_PROMPT = (
    "你是状态信息提取器。只做信息提取，禁止做任何其他的思考。"
)

MACRO_CONTROLLER_USER_INSTRUCTION = (
    "只从以上内容中提取并更新求解状态，忠于原文，禁止做任何其他的思考，"
    "直接输出与 previous_state 相同结构的完整 JSON 对象，禁止输出其他内容。"
)

_LIST_FIELDS = (
    "working_conclusions",
    "failed_routes",
    "unfinished",
    "candidate_strategies",
)
_SCALAR_FIELDS = ("core_bottleneck", "candidate_answer")
_ALL_FIELDS = (
    "working_conclusions",
    "candidate_answer",
    "failed_routes",
    "unfinished",
    "core_bottleneck",
    "candidate_strategies",
)
_MAX_ITEMS = 8
_UNCONFIRMED_ITEM_RE = re.compile(
    r"(?:可能|也许|或许|猜想|候选|假设|待(?:计算|验证|证明|确定|完成|解决)|"
    r"尚未|未(?:证明|验证|确定|完成|解决)|需要(?:计算|验证|证明|确定)|"
    r"不确定|有待|perhaps|maybe|possible|candidate|hypothesis|"
    r"not\s+(?:yet|proved|verified|confirmed|resolved)|unresolved|"
    r"need\s+to\s+(?:compute|verify|prove|determine)|conjecture)",
    re.IGNORECASE,
)


class MacroControllerAgent:
    """Extract one complete macro state from an already-produced prefix."""

    def __init__(self, client: Any, config: Any) -> None:
        self.client = client
        self.config = config

    def update(
        self,
        *,
        previous_state: Mapping[str, Any] | None,
        recent_evidence: str,
        problem: str = "",
        initial_modeling: str = "",
        coverage_feedback: Mapping[str, Any] | None = None,
        budget: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        # Legacy keywords remain accepted so external probes do not break.
        # They are deliberately excluded from the extraction input.
        del problem, initial_modeling, coverage_feedback, budget
        response = normalize_model_response(
            self.client.chat(
                messages=[
                    {"role": "system", "content": MACRO_CONTROLLER_SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": _macro_input_payload(
                            previous_state=previous_state,
                            truncated_history=recent_evidence,
                        ),
                    },
                ],
                temperature=float(
                    getattr(self.config, "macro_controller_temperature", 0.0)
                ),
                max_tokens=max(
                    256,
                    int(getattr(self.config, "macro_controller_max_tokens", 2048)),
                ),
                thinking_mode=bool(
                    getattr(self.config, "macro_controller_thinking_mode", False)
                ),
                request_label="macro_controller",
            )
        )
        raw = str(response.content or "").strip()
        parsed = parse_macro_state(raw)
        if parsed is None:
            raise ValueError("macro_controller_unparsable")
        return parsed


def parse_macro_state(raw: str) -> dict[str, Any] | None:
    """Parse one complete six-field JSON state object."""

    text = str(raw or "").strip()
    if not text:
        return None
    try:
        value = json.loads(text)
    except (TypeError, ValueError, json.JSONDecodeError):
        return None
    if not isinstance(value, dict) or set(value) != set(_ALL_FIELDS):
        return None
    for field in _LIST_FIELDS:
        items = value.get(field)
        if not isinstance(items, list) or not all(
            isinstance(item, str) for item in items
        ):
            return None
    for field in _SCALAR_FIELDS:
        if not isinstance(value.get(field), str):
            return None
    return _sanitize_macro_state(value)


def _sanitize_macro_state(value: Mapping[str, Any]) -> dict[str, Any]:
    """Keep unresolved source claims out of the reliable conclusion bucket."""

    working: list[str] = []
    unfinished: list[str] = []
    for item in value.get("working_conclusions", []) or []:
        text = _clean_text(item)
        if not text:
            continue
        if _UNCONFIRMED_ITEM_RE.search(text):
            unfinished.append(text)
        else:
            working.append(text)
    for item in value.get("unfinished", []) or []:
        text = _clean_text(item)
        if text:
            unfinished.append(text)
    return {
        "working_conclusions": _dedupe_items(working)[:_MAX_ITEMS],
        "failed_routes": _dedupe_items(
            [_clean_text(item) for item in value.get("failed_routes", []) or []]
        )[:_MAX_ITEMS],
        "unfinished": _dedupe_items(unfinished)[:_MAX_ITEMS],
        "core_bottleneck": _clean_text(value.get("core_bottleneck")) or "NONE",
        "candidate_answer": _clean_text(value.get("candidate_answer")) or "NONE",
        "candidate_strategies": _dedupe_items(
            [_clean_text(item) for item in value.get("candidate_strategies", []) or []]
        )[:_MAX_ITEMS],
    }


def _dedupe_items(items: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for item in items:
        text = _clean_text(item)
        key = text.casefold()
        if text and text.upper() != "NONE" and key not in seen:
            result.append(text)
            seen.add(key)
    return result


def merge_macro_state(
    previous: Mapping[str, Any] | None,
    current: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Merge a partial update while honoring explicit ``NONE`` clears."""

    old = dict(previous or {})
    new = dict(current or {})
    merged: dict[str, Any] = {}
    for field in _LIST_FIELDS:
        source = new[field] if field in new else old.get(field, [])
        if isinstance(source, str) and source.strip().upper() == "NONE":
            source = []
        if not isinstance(source, (list, tuple)):
            source = []
        cleaned = []
        for item in source:
            value = _clean_text(item)
            if value and value.upper() != "NONE":
                cleaned.append(value)
        merged[field] = cleaned[:_MAX_ITEMS]
    for field in _SCALAR_FIELDS:
        source = new[field] if field in new else old.get(field, "NONE")
        merged[field] = _clean_text(source) or "NONE"
    return _sanitize_macro_state(merged)


def render_macro_state(state: Mapping[str, Any] | None) -> str:
    """Render the one compact state injected into later Reasoner requests."""

    value = merge_macro_state({}, state)
    lines = ["<macro_state>"]
    lines.append(_render_list("working_conclusions", value["working_conclusions"]))
    lines.append(
        "<candidate_answer>"
        f"{escape(value['candidate_answer'], quote=False)}"
        "</candidate_answer>"
    )
    lines.append(_render_list("failed_routes", value["failed_routes"]))
    lines.append(_render_list("unfinished", value["unfinished"]))
    lines.append(
        "<core_bottleneck>"
        f"{escape(value['core_bottleneck'], quote=False)}"
        "</core_bottleneck>"
    )
    lines.append(_render_list("candidate_strategies", value["candidate_strategies"]))
    lines.append("</macro_state>")
    return "\n".join(lines)


def _macro_input_payload(
    *,
    previous_state: Mapping[str, Any] | None,
    truncated_history: str,
) -> str:
    previous = json.dumps(
        merge_macro_state({}, previous_state),
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return (
        "<previous_state>\n"
        f"{previous}\n"
        "</previous_state>\n"
        "<latest_thought>"
        f"{escape(str(truncated_history or 'NONE'), quote=False)}"
        "</latest_thought>\n"
        f"{MACRO_CONTROLLER_USER_INSTRUCTION}"
    )


def _render_list(tag: str, items: Any) -> str:
    values = items if isinstance(items, list) else []
    body = "".join(
        f"<item>{escape(str(item), quote=False)}</item>"
        for item in values
        if str(item).strip()
    )
    return f"<{tag}>{body or '<item>NONE</item>'}</{tag}>"


def _clean_text(value: Any) -> str:
    return " ".join(str(value or "").split())


__all__ = [
    "MACRO_CONTROLLER_SYSTEM_PROMPT",
    "MACRO_CONTROLLER_USER_INSTRUCTION",
    "MacroControllerAgent",
    "merge_macro_state",
    "parse_macro_state",
    "render_macro_state",
]
