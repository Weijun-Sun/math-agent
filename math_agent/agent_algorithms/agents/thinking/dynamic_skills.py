"""Load small, safe skill fragments for dynamic controller injection.

The controller chooses a trigger; it does not author a new mathematical hint.
The actual fragments live under the reason-skill catalogue so the base
Reasoner prompt stays small and the selected skill can be injected for one
round only.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final


TRIGGER_TYPES: Final[tuple[str, ...]] = (
    "NONE",
    "CASE_EXPLOSION",
    "LOCAL_GLOBAL",
    "REPRESENTATION_REGRESSION",
    "STAGNATION",
    "ROUTE_REOPEN",
    "EVIDENCE_OVERCLAIM",
    "PREMATURE_CLOSURE",
    "DEADLINE_DRIFT",
)

_SKILL_FILE = (
    Path(__file__).resolve().parents[4]
    / "math_agent"
    / "agent_ability"
    / "reason_skill"
    / "skills"
    / "dynamic-discrete-reasoning"
    / "SKILL.md"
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
    return trigger if trigger in TRIGGER_TYPES else "NONE"


def nudge_for_trigger(value: object) -> str:
    return SKILL_NUDGES.get(normalize_trigger(value), "")


def effective_trigger(value: object) -> str:
    """Return a trigger only when its skill fragment is actually available."""

    trigger = normalize_trigger(value)
    return trigger if trigger == "NONE" or bool(SKILL_NUDGES.get(trigger)) else "NONE"


__all__ = [
    "TRIGGER_TYPES",
    "SKILL_NUDGES",
    "normalize_trigger",
    "nudge_for_trigger",
    "effective_trigger",
]
