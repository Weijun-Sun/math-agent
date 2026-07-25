from __future__ import annotations

from typing import Any

from math_agent.answering import answer_extractor


def repair(problem: str, text: str, route=None, recover_fn=None):  # noqa: ANN001
    return answer_extractor.llm_recovery(problem, text, route, recover_fn)

