"""Compact state extraction for truncated Reasoner turns.

The Reasoner conversation remains the source of mathematical truth. This
module only merges information already present in a truncated turn into one
small working state; it never solves, verifies, or plans for the Reasoner.
"""

from __future__ import annotations

from html import escape
from typing import Any, Mapping
from xml.etree import ElementTree

from math_agent.agent_algorithms.agents.model_response import normalize_model_response


MACRO_CONTROLLER_SYSTEM_PROMPT = (
    "你只维护求解状态：将 <truncated_history> 中会影响后续求解的信息忠实合并到 "
    "<previous_macro_state>，输出更新后的完整 <macro_state>；禁止继续解题、计算、"
    "验证、补充或规划，明确的新纠错应替换旧结论，没有内容写 NONE，只输出 XML。"
)

_LIST_FIELDS = (
    "working_conclusions",
    "failed_routes",
    "unfinished",
    "candidate_strategies",
)
_SCALAR_FIELDS = ("core_bottleneck",)
_ALL_FIELDS = (
    "working_conclusions",
    "failed_routes",
    "unfinished",
    "core_bottleneck",
    "candidate_strategies",
)
_MAX_ITEMS = 8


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
                        "content": _macro_input_xml(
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
    """Parse a complete five-field ``macro_state`` XML document."""

    text = str(raw or "").strip()
    if not text:
        return None
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError:
        return None
    if root.tag != "macro_state":
        return None
    if any(root.find(field) is None for field in _ALL_FIELDS):
        return None

    parsed: dict[str, Any] = {}
    for field in _LIST_FIELDS:
        parent = root.find(field)
        if parent is None:
            return None
        items = []
        for child in list(parent):
            if child.tag != "item":
                continue
            item = _clean_text("".join(child.itertext()))
            if item and item.upper() != "NONE":
                items.append(item)
        if not items:
            plain = _clean_text("".join(parent.itertext()))
            if plain and plain.upper() != "NONE":
                items.append(plain)
        parsed[field] = items[:_MAX_ITEMS]

    bottleneck = root.find("core_bottleneck")
    parsed["core_bottleneck"] = (
        _clean_text("".join(bottleneck.itertext())) if bottleneck is not None else ""
    ) or "NONE"
    return parsed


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
    return merged


def render_macro_state(state: Mapping[str, Any] | None) -> str:
    """Render the one compact state injected into later Reasoner requests."""

    value = merge_macro_state({}, state)
    lines = ["<macro_state>"]
    lines.append(_render_list("working_conclusions", value["working_conclusions"]))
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


def _macro_input_xml(
    *,
    previous_state: Mapping[str, Any] | None,
    truncated_history: str,
) -> str:
    return (
        "<macro_update>\n"
        "<previous_macro_state>\n"
        f"{render_macro_state(previous_state)}\n"
        "</previous_macro_state>\n"
        "<truncated_history>"
        f"{escape(str(truncated_history or 'NONE'), quote=False)}"
        "</truncated_history>\n"
        "</macro_update>"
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
    "MacroControllerAgent",
    "merge_macro_state",
    "parse_macro_state",
    "render_macro_state",
]
