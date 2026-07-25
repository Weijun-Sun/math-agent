from __future__ import annotations

from typing import Any, Dict

from math_agent.mathmcp import claim_verifier


def verify(required_evidence, tool_feedback, claims):  # noqa: ANN001
    return claim_verifier.ClaimVerifier().verify(
        required_evidence=required_evidence,
        tool_feedback=tool_feedback,
        claims=claims,
    )

