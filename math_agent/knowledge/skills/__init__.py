from __future__ import annotations

from .discrete_math import (
    DISCRETE_SUBJECTS,
    DiscreteClassification,
    SKILL_NAME,
    classify,
    classify_subtype,
    classify_task_type,
    get_spec,
    is_discrete_subject,
    load_references,
    subject_for_subtype,
)
from .registry import SkillRegistry

__all__ = [
    "DISCRETE_SUBJECTS",
    "DiscreteClassification",
    "SKILL_NAME",
    "SkillRegistry",
    "classify",
    "classify_subtype",
    "classify_task_type",
    "get_spec",
    "is_discrete_subject",
    "load_references",
    "subject_for_subtype",
]
