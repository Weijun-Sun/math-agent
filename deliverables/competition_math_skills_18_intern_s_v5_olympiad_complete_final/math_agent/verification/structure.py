from __future__ import annotations

from math_agent.verification.answer_check import answers_match


def verify_structure(prediction: str, gold: str) -> bool:
    return answers_match(prediction, gold).gold_match

