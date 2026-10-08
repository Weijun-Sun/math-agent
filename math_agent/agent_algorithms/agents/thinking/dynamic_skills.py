"""Load small, safe skill fragments for dynamic controller injection.

The controller chooses a trigger; it does not author a new mathematical hint.
The actual fragments live under the optional skill catalogue so the base
Reasoner prompt stays small and the selected skill can be injected for one
round only.
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Final
from typing import Any, Mapping


TRIGGER_TYPES: Final[tuple[str, ...]] = (
    "NONE",
    "CASE_EXPLOSION",
    "LOCAL_GLOBAL",
    "REPRESENTATION_REGRESSION",
    "STAGNATION",
    "ROUTE_REOPEN",
    "EVIDENCE_OVERCLAIM",
    "PREMATURE_ANSWER",
    "DEADLINE_DRIFT",
)

_SKILL_FILE = (
    Path(__file__).resolve().parents[4]
    / "math_agent"
    / "agent_ability"
    / "skill_system_v1"
    / "skills"
    / "process_nudges.md"
)


def _load_skill_nudges() -> dict[str, str]:
    """Read only the short trigger fragments from the skill catalogue."""

    try:
        text = _SKILL_FILE.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return {}
    fragments: dict[str, str] = {}
    current = ""
    for line in text.splitlines():
        marker = line.strip()
        if marker.startswith("## "):
            candidate = marker[3:].strip().upper()
            current = candidate if candidate in TRIGGER_TYPES else ""
            continue
        if current and marker.startswith("Nudge:"):
            value = marker.partition(":")[2].strip()
            if value:
                fragments[current] = value
    return fragments


# These are deliberately generic. They constrain reasoning behavior without
# supplying a theorem, method, candidate answer, or benchmark-specific route.
SKILL_NUDGES: Final[dict[str, str]] = _load_skill_nudges()


def normalize_trigger(value: object) -> str:
    trigger = str(value or "NONE").strip().upper()
    if trigger == "PREMATURE_CLOSURE":
        trigger = "PREMATURE_ANSWER"
    return trigger if trigger in TRIGGER_TYPES else "NONE"


def nudge_for_trigger(value: object) -> str:
    return SKILL_NUDGES.get(normalize_trigger(value), "")


def effective_trigger(value: object) -> str:
    """Return a trigger only when its skill fragment is actually available."""

    trigger = normalize_trigger(value)
    return trigger if trigger == "NONE" or bool(SKILL_NUDGES.get(trigger)) else "NONE"


def local_control_signal(
    previous_state: Mapping[str, Any] | None,
    evidence: str,
    budget: Mapping[str, Any] | None = None,
) -> tuple[str, str]:
    """Detect only high-confidence process failures for controller fallback.

    The classifier never derives a theorem or a mathematical route.  It uses
    observable workflow signals and therefore remains useful across subjects.
    Conservative ordering is intentional: deadline and unresolved-claim
    hazards take precedence over weaker search-shape signals.
    """

    text = str(evidence or "")
    lower = text.lower()
    previous = dict(previous_state or {})
    remaining = float((budget or {}).get("remaining_seconds") or 0.0)
    unresolved = any(
        marker in lower
        for marker in ("尚未证明", "待验证", "待确认", "unproved", "unverified", "hypothesis")
    )
    closure = any(
        marker in lower
        for marker in ("最终答案", "提交", "因此", "结论", "therefore", "final answer", "submit")
    )
    # English process markers keep fallback detection usable across subjects
    # even when a legacy-decoded Chinese trace is present.
    unresolved = unresolved or any(
        marker in lower
        for marker in ("unresolved", "still open", "remain open", "unfinished")
    )
    closure = closure or any(
        marker in lower
        for marker in ("answer seems", "the answer is", "submit now", "theorem is proved")
    )
    if remaining and remaining < 90 and re.search(
        r"(?:\b\d+\s*(?:seconds?|secs?|minutes?)\s*(?:remain|left)\b|"
        r"only\s+\d+\s*(?:seconds?|secs?|minutes?)\s+(?:remain|left))",
        lower,
    ) and any(
        marker in lower
        for marker in ("start a new", "begin a new", "broad classification", "new route")
    ):
        return "DEADLINE_DRIFT", "remaining budget is low while a new broad exploration is being opened"
    if unresolved and closure and any(
        marker in lower for marker in ("answer seems", "submit", "final answer", "the answer is")
    ):
        return "PREMATURE_ANSWER", "an unresolved answer dependency is present while submission is being prepared"
    if re.search(r"\bn\s*=\s*[23]\b", lower) and any(
        marker in lower
        for marker in ("theorem is proved", "theorem proved", "has been proved", "for n=20")
    ):
        return "EVIDENCE_OVERCLAIM", "small cases are being promoted to a general conclusion"
    if any(marker in lower for marker in ("local", "one step", "single transition")) and any(
        marker in lower for marker in ("can never", "never return", "always", "for all")
    ):
        return "LOCAL_GLOBAL", "a local transition observation is being promoted to a global claim"
    if "abandoned" in lower and any(marker in lower for marker in ("reopen", "again", "same route")):
        return "ROUTE_REOPEN", "an abandoned route is being reopened without new evidence"
    if "representation worked" in lower and any(
        marker in lower for marker in ("enumerate all", "raw representation", "expand each", "permutation")
    ):
        return "REPRESENTATION_REGRESSION", "the trace returns to a finer representation after a compact one worked"
    if any(marker in lower for marker in ("equivalent case", "same case distinction")) and any(
        marker in lower for marker in ("unchanged", "no progress", "unresolved count")
    ):
        return "STAGNATION", "equivalent case work is not reducing the unresolved obligation"
    if remaining and remaining < 90 and any(
        marker in lower for marker in ("继续探索", "new route", "另一路线", "再尝试", "explore")
    ):
        return "DEADLINE_DRIFT", "剩余预算不足且仍准备开启新探索"
    if unresolved and closure:
        return "PREMATURE_ANSWER", "仍有可能改变答案的依赖未解决，但轨迹已准备提交"
    if any(marker in lower for marker in ("小规模", "n=2", "n=3", "sample", "有限实验")) and any(
        marker in lower for marker in ("所以所有", "因此任意", "一般成立", "for all", "therefore all")
    ):
        return "EVIDENCE_OVERCLAIM", "有限样例或实验被表述为一般结论"
    if any(marker in lower for marker in ("局部", "local", "相邻", "one step")) and any(
        marker in lower for marker in ("全部", "永远", "全局", "global", "always", "all")
    ):
        return "LOCAL_GLOBAL", "局部证据与全局表述同时出现"
    abandoned = " ".join(str(item) for item in previous.get("abandoned_routes", []) or [])
    if abandoned and any(marker in lower for marker in ("重新", "再次", "重开", "reopen", "again")):
        return "ROUTE_REOPEN", "已记录的放弃路线被重新开启且未见新的重开依据"
    if previous.get("representation") and any(
        marker in lower for marker in ("原始表示", "逐个", "逐案", "raw representation", "expand each")
    ):
        return "REPRESENTATION_REGRESSION", "轨迹退回已存在压缩表示之前的细粒度表示"
    branch_count = len(re.findall(r"(?:case|branch|分支|情况)\s*\d+", lower))
    if branch_count >= 4 or lower.count("case ") >= 5:
        return "CASE_EXPLOSION", "分支数量持续增加但没有显示未知空间的压缩"
    if previous.get("chosen_next_step") and lower.count(str(previous["chosen_next_step"]).lower()) >= 2:
        return "STAGNATION", "连续轨迹重复同一下一步且未显示新的验证结果"
    return "NONE", "NONE"


__all__ = [
    "TRIGGER_TYPES",
    "SKILL_NUDGES",
    "normalize_trigger",
    "nudge_for_trigger",
    "effective_trigger",
    "local_control_signal",
]
