# OpenAI-Math 答案校验辅助模块：检查抽取出的答案是否为空、占位或结构异常。
from __future__ import annotations

from typing import Any, Dict

from math_agent.verification import answer_check


def validate(prediction: Any, gold: Any, **kwargs: Any) -> Dict[str, Any]:
    return answer_check.answers_match(prediction, gold, **kwargs).__dict__


