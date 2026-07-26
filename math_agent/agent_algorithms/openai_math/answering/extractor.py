# OpenAI-Math 答案抽取模块：从模型输出或协议字段中提取候选最终答案。
from __future__ import annotations

from math_agent.answering import answer_extractor


def extract(text, route=None):  # noqa: ANN001
    return answer_extractor.extract_final_answer_details(text, route)


