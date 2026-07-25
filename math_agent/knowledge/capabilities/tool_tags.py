from __future__ import annotations

from math_agent.mathmcp.protocol import CLAIM_TYPES_REQUIRING_EVIDENCE

TOOL_TAGS = tuple(sorted(CLAIM_TYPES_REQUIRING_EVIDENCE))

__all__ = ["TOOL_TAGS"]

