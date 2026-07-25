from __future__ import annotations

from typing import Any, Dict


def run(agent: Any, state: Dict[str, Any]) -> Dict[str, Any]:
    return agent._graph_score_candidates(state)
