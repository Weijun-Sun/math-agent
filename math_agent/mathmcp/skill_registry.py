from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class SkillRegistry:
    skills: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def register(self, name: str, **metadata: Any) -> None:
        self.skills[name] = {"name": name, **metadata}

    def list_skills(self) -> List[str]:
        return sorted(self.skills)
