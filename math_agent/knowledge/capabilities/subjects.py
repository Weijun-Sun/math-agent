from __future__ import annotations

from math_agent.knowledge.capabilities.router_taxonomy import (
    classify_subfield,
    classify_subject,
    fallback_methods,
    fallback_methods_for_subfield,
    get_subfield_spec,
    is_medium_by_default,
    methods_for_subject,
    methods_for_subfield,
    normalize_problem_type,
    normalize_subfield,
    rule_priority_for_subject,
    rule_priority_for_subfield,
    subject_ids,
    subfield_ids,
    tools_for_subject,
    tools_for_subfield,
)

SUBJECTS = tuple(subject_ids())

__all__ = [
    "SUBJECTS",
    "classify_subfield",
    "classify_subject",
    "fallback_methods",
    "fallback_methods_for_subfield",
    "get_subfield_spec",
    "is_medium_by_default",
    "methods_for_subject",
    "methods_for_subfield",
    "normalize_problem_type",
    "normalize_subfield",
    "rule_priority_for_subject",
    "rule_priority_for_subfield",
    "subject_ids",
    "subfield_ids",
    "tools_for_subject",
    "tools_for_subfield",
]
