from __future__ import annotations

from typing import Any, Dict

from math_agent.verification import answer_check


def validate(prediction: Any, gold: Any, **kwargs: Any) -> Dict[str, Any]:
    return answer_check.answers_match(prediction, gold, **kwargs).__dict__

