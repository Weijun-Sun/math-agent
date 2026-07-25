from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class MathMCPEvent:
    step: str
    content: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MathMCPEventLog:
    events: List[MathMCPEvent] = field(default_factory=list)

    def append(self, step: str, **content: Any) -> None:
        self.events.append(MathMCPEvent(step=step, content=dict(content)))

    def to_list(self) -> List[Dict[str, Any]]:
        return [{"step": event.step, "content": dict(event.content)} for event in self.events]

