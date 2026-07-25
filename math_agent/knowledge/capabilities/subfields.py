from __future__ import annotations

from math_agent.knowledge.capabilities.router_taxonomy import classify_subfield, get_subfield_spec, subfield_ids

SUBFIELDS = tuple(subfield_ids())

__all__ = ["SUBFIELDS", "classify_subfield", "get_subfield_spec", "subfield_ids"]
