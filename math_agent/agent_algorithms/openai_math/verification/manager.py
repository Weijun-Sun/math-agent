# OpenAI-Math 验证管理模块：协调结构检查、证据检查和数学一致性校验。
from __future__ import annotations

from typing import Any, Dict

from math_agent.mathmcp import claim_verifier


def verify(required_evidence, tool_feedback, claims):  # noqa: ANN001
    return claim_verifier.ClaimVerifier().verify(
        required_evidence=required_evidence,
        tool_feedback=tool_feedback,
        claims=claims,
    )


