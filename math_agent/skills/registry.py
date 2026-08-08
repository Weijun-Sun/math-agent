from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from math_agent.mathmcp.skill_registry import SkillRegistry


CARD_ROOT = Path(__file__).resolve().parent / "cards"


def _load_cards(root: Path = CARD_ROOT) -> SkillRegistry:
    registry = SkillRegistry()
    for source in sorted(root.rglob("skill.json")):
        payload = json.loads(source.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError(f"{source}: skill card must be a JSON object")
        name = str(payload.get("name") or "").strip()
        if not name:
            raise ValueError(f"{source}: missing non-empty 'name'")
        payload["source_path"] = str(source)
        registry.register(
            name,
            **{key: value for key, value in payload.items() if key != "name"},
        )
    return registry


DEFAULT_SKILL_REGISTRY = _load_cards()


def resolve_skill_cards(
    subject: str,
    subfield: str,
    competition_category: str = "",
    problem: str = "",
    prompt_budget_chars: int = 6500,
) -> list[dict[str, Any]]:
    """Return compact runtime cards for one route in deterministic order."""

    return DEFAULT_SKILL_REGISTRY.resolve(
        subject=subject,
        subfield=subfield,
        competition_category=competition_category,
        problem=problem,
        prompt_budget_chars=prompt_budget_chars,
    )


__all__ = [
    "CARD_ROOT",
    "DEFAULT_SKILL_REGISTRY",
    "SkillRegistry",
    "resolve_skill_cards",
]
