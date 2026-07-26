from __future__ import annotations

from typing import Any, Dict


def build_policy_prompt(state: Dict[str, Any]) -> Dict[str, Any]:
    return {"state": state}
