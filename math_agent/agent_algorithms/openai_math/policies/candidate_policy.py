# OpenAI-Math 候选策略模块：管理候选答案筛选、保留和选择规则。
from __future__ import annotations

from typing import Any, Dict


def build_candidate_policy(state: Dict[str, Any]) -> Dict[str, Any]:
    return {"state": state}

