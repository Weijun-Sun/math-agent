"""Compact state extraction for truncated Reasoner turns.

The Reasoner conversation remains the source of mathematical truth. This
module only merges information already present in a truncated turn into one
small working state; it never solves, verifies, or plans for the Reasoner.
"""

from __future__ import annotations

from html import escape
import re
from typing import Any, Mapping
from xml.etree import ElementTree

from math_agent.agent_algorithms.agents.model_response import normalize_model_response


MACRO_CONTROLLER_SYSTEM_PROMPT = (
    "你只维护求解状态：将 <truncated_history> 中会影响后续求解的信息忠实合并到 "
    "<previous_macro_state>，输出更新后的完整 <macro_state>；禁止继续解题、计算、"
    "验证、补充或规划，明确的新纠错应替换旧结论，没有内容写 NONE，只输出 XML。"
    "working_conclusions 只允许放原文明确标记为已确认、已验证或可靠成立的结论；"
    "可能、猜想、候选、待计算、待验证、尚未完成或需要证明的内容必须放入 unfinished，"
    "不能因为数字看起来合理而升级证据等级。"
    "candidate_answer 只保存 truncated_history 中最新明确提出的答案候选；"
    "除非原文明示替换或撤回，否则保留已有候选；当前没有候选时写 NONE。"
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
    """Parse a complete six-field ``macro_state`` XML document."""

    text = str(raw or "").strip()
    if not text:
        return None
    # Intern Thinking occasionally repeats a list opening tag for every item
    # and emits one closing tag at the end. Collapse only the known list tags;
    # keep the complete-field and root checks below so arbitrary prose is not
    # accepted as state.
    for field in _LIST_FIELDS:
        text = _collapse_repeated_xml_tag(text, field)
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

    for field in _SCALAR_FIELDS:
        element = root.find(field)
        parsed[field] = (
            _clean_text("".join(element.itertext())) if element is not None else ""
        ) or "NONE"
    return _sanitize_macro_state(parsed)


def _collapse_repeated_xml_tag(text: str, tag: str) -> str:
    """Make repeated model-emitted list tags well-formed without broad repair."""

    opening = re.compile(rf"<{re.escape(tag)}\s*>", re.IGNORECASE)
    closing = re.compile(rf"</{re.escape(tag)}\s*>", re.IGNORECASE)
    opening_count = 0

    def keep_first(match: re.Match[str]) -> str:
        nonlocal opening_count
        opening_count += 1
        return match.group(0) if opening_count == 1 else ""

    collapsed = opening.sub(keep_first, text)
    closing_matches = list(closing.finditer(collapsed))
    if len(closing_matches) <= 1:
        return collapsed
    closing_count = 0

    def keep_last(match: re.Match[str]) -> str:
        nonlocal closing_count
        value = match.group(0)
        keep = closing_count == len(closing_matches) - 1
        closing_count += 1
        return value if keep else ""

    return closing.sub(keep_last, collapsed)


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
