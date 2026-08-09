"""Progressive, hierarchical routing for project-owned mathematics Skills."""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any, Iterable

from math_agent.schemas import ParsedProblem, RouteDecision

from .loader import (
    SkillDescriptor,
    discover_derived_skills,
    discover_skill_children,
    discover_skills,
    resolve_skill,
)


SKILL_ROUTER_SYSTEM_PROMPT = """
You are a narrow mathematics Skill router. The Harness has already retrieved
a small candidate list. Select exactly one ID from that list. Do not select
tools, agents, verifiers, or workflows. At the method layer, a derived Skill
ID is allowed, but it is still guidance rather than an executable tool. Use
both positive and negative routing evidence: choose a Skill when its
when_to_use matches the problem and reject it when its when_not_to_use
matches. Return strict JSON only. For category routing use skill_name, for
topic routing use topic_name, and for cross-category method routing use
derived_skill_name:
{"skill_name":"candidate-id","confidence":0.0,"reason":"short reason"}
Copy the ID exactly. If uncertain, choose the broadest candidate that still
matches the requested routing level.
""".strip()


@dataclass
class SkillRouteDecision:
    skill_name: str
    candidates: list[str]
    confidence: float
    method: str
    reason: str
    subject: str = "general"
    subfield: str = "general"
    reference_files: list[str] | None = None
    topic_name: str = ""
    topic_candidates: list[str] | None = None
    retrieval_candidates: list[str] | None = None
    derived_skill: str = ""
    derived_skill_candidates: list[str] | None = None
    derived_routing_method: str = ""
    derived_routing_reason: str = ""
    routing_trace: list[dict[str, Any]] | None = None


def route_skill(
    problem: str,
    parsed: ParsedProblem | None = None,
    *,
    subject_hint: str = "",
    subfield_hint: str = "",
    category_hint: str = "",
    router_llm: Any = None,
    use_llm: bool = True,
    top_k: int = 10,
    selection_top_k: int = 1,
    retrieval_top_k: int | None = None,
    max_tokens: int = 512,
    temperature: float = 0.0,
) -> SkillRouteDecision:
    """Retrieve and rerank category, topic, and (when applicable) method Skills.

    Only compact metadata is read here. Full SKILL.md bodies and references are
    loaded later by load_skill_context after this decision is committed.
    """

    from math_agent.knowledge.taxonomy import (
        classify_subject,
        competition_category_for_subject,
    )

    text = _routing_text(problem, parsed)
    subject = str(subject_hint or "").strip().lower()
    if not subject or subject == "general":
        subject = classify_subject(text)
    subfield = str(subfield_hint or "").strip().lower() or "general"
    category = str(category_hint or "").strip()
    if not category and subject and subject != "general":
        category = competition_category_for_subject(subject)

    retrieval_limit = max(1, int(retrieval_top_k or top_k or 10))
    selection_limit = max(1, int(selection_top_k or 1))
    ranked_categories = _rank_candidates(
        discover_skills(),
        text,
        subject=subject,
        subfield=subfield,
        category=category,
    )
    if not ranked_categories:
        return SkillRouteDecision(
            skill_name="advanced-mathematics-topics",
            candidates=["advanced-mathematics-topics"],
            confidence=0.1,
            method="fallback",
            reason="no Skill metadata candidate was available",
            subject=subject or "general",
            subfield=subfield,
            reference_files=[],
            topic_candidates=[],
            retrieval_candidates=[],
            routing_trace=[],
        )

    retrieved_categories = ranked_categories[:retrieval_limit]
    category_names = [item["name"] for item in retrieved_categories]
    chosen_category, category_method, category_reason, category_confidence = _choose_category(
        router_llm,
        use_llm=use_llm,
        text=text,
        candidates=retrieved_categories,
        max_tokens=max_tokens,
        temperature=temperature,
    )

    ranked_topics = _rank_topic_candidates(
        discover_skill_children(chosen_category["name"]),
        text,
        subfield=subfield,
    )
    retrieved_topics = ranked_topics[:retrieval_limit]
    topic_names = [item["name"] for item in retrieved_topics]
    chosen_topic, topic_method, topic_reason = _choose_topic(
        router_llm,
        use_llm=use_llm,
        text=text,
        parent=chosen_category["name"],
        candidates=retrieved_topics,
        max_tokens=max_tokens,
        temperature=temperature,
    )

    ranked_derived = _rank_derived_candidates(
        discover_derived_skills(chosen_category["name"]),
        text,
        category=chosen_category["name"],
        subject=subject,
        subfield=subfield,
    )
    retrieved_derived = ranked_derived[:retrieval_limit]
    derived_names = [item["name"] for item in retrieved_derived]
    chosen_derived, derived_method, derived_reason = _choose_derived(
        router_llm,
        use_llm=use_llm,
        text=text,
        parent=chosen_category["name"],
        candidates=retrieved_derived,
        max_tokens=max_tokens,
        temperature=temperature,
    )

    method = (
        "llm_semantic"
        if category_method == "llm_semantic"
        or topic_method == "llm_semantic"
        or derived_method == "llm_semantic"
        else category_method
    )
    reason = (
        f"category: {category_reason}; topic: {topic_reason}; "
        f"method: {derived_reason}"
    )
    references: list[str] = []
    if chosen_category["name"] == "discrete-mathematics":
        from math_agent.skills.discrete_math_runtime import classify as classify_discrete

        references = list(classify_discrete(text).reference_files)

    return SkillRouteDecision(
        skill_name=chosen_category["name"],
        candidates=category_names,
        confidence=float(category_confidence),
        method=method,
        reason=reason,
        subject=subject or str(chosen_category.get("subject") or "general"),
        subfield=subfield or "general",
        reference_files=references,
        topic_name=str(chosen_topic["name"] if chosen_topic else ""),
        topic_candidates=topic_names,
        retrieval_candidates=category_names,
        derived_skill=str(chosen_derived["name"] if chosen_derived else ""),
        derived_skill_candidates=derived_names,
        derived_routing_method=derived_method,
        derived_routing_reason=derived_reason,
        routing_trace=[
            {
                "level": "category",
                "retrieved": category_names,
                "selected": chosen_category["name"],
                "method": category_method,
                "retrieval_top_k": retrieval_limit,
                "selection_top_k": selection_limit,
            },
            {
                "level": "topic",
                "parent": chosen_category["name"],
                "retrieved": topic_names,
                "selected": str(chosen_topic["name"] if chosen_topic else ""),
                "method": topic_method,
                "retrieval_top_k": retrieval_limit,
                "selection_top_k": selection_limit,
            },
            {
                "level": "derived_method",
                "parent": chosen_category["name"],
                "retrieved": derived_names,
                "selected": str(chosen_derived["name"] if chosen_derived else ""),
                "method": derived_method,
                "retrieval_top_k": retrieval_limit,
                "selection_top_k": selection_limit,
            },
        ],
    )


def apply_skill_route(route: RouteDecision, decision: SkillRouteDecision) -> RouteDecision:
    """Apply Skill-only routing without changing tools or workflow fields."""

    subject = route.subject if route.subject != "general" else decision.subject
    subfield = route.subfield if route.subfield != "general" else decision.subfield
    references = route.reference_files or list(decision.reference_files or [])
    return RouteDecision(
        subject=subject or "general",
        subfield=subfield or "general",
        methods=list(route.methods),
        fallback_methods=list(route.fallback_methods),
        rules=list(route.rules),
        tools=list(route.tools),
        task_type=route.task_type,
        skill_name=decision.skill_name,
        reference_files=references,
        verifier_profile=route.verifier_profile,
        skill_confidence=decision.confidence,
        secondary_domains=list(route.secondary_domains),
        skill_review_required=route.skill_review_required
        or decision.method in {"llm_semantic", "deterministic_fallback"},
        skill_candidates=list(decision.candidates),
        skill_routing_method=decision.method,
        skill_routing_reason=decision.reason,
        skill_topic=decision.topic_name,
        skill_topic_candidates=list(decision.topic_candidates or []),
        skill_retrieval_candidates=list(decision.retrieval_candidates or []),
        derived_skill=decision.derived_skill,
        derived_skill_candidates=list(decision.derived_skill_candidates or []),
        derived_routing_method=decision.derived_routing_method,
        derived_routing_reason=decision.derived_routing_reason,
        skill_routing_trace=list(decision.routing_trace or []),
    )


def _choose_category(
    router_llm: Any,
    *,
    use_llm: bool,
    text: str,
    candidates: list[dict[str, Any]],
    max_tokens: int,
    temperature: float,
) -> tuple[dict[str, Any], str, str, float]:
    selected = None
    if use_llm and router_llm is not None:
        selected = _llm_select(
            router_llm,
            text=text,
            candidates=candidates,
            max_tokens=max_tokens,
            temperature=temperature,
            level="category",
            response_key="skill_name",
        )
    if selected:
        chosen = next(
            (item for item in candidates if item["name"] == selected["id"]),
            None,
        )
        if chosen is not None:
            return (
                chosen,
                "llm_semantic",
                selected["reason"] or "semantic reranking selected the category",
                selected["confidence"],
            )
    chosen = candidates[0]
    method = "deterministic" if not use_llm or router_llm is None else "deterministic_fallback"
    reason = (
        "metadata retrieval selected the highest-scoring category"
        if method == "deterministic"
        else "LLM returned an invalid category ID; metadata retrieval selected the category"
    )
    return chosen, method, reason, _confidence_from_score(chosen.get("score"))


def _choose_topic(
    router_llm: Any,
    *,
    use_llm: bool,
    text: str,
    parent: str,
    candidates: list[dict[str, Any]],
    max_tokens: int,
    temperature: float,
) -> tuple[dict[str, Any] | None, str, str]:
    if not candidates:
        return None, "none", "the selected category has no topic metadata"
    selected = None
    if use_llm and router_llm is not None:
        selected = _llm_select(
            router_llm,
            text=text,
            candidates=candidates,
            max_tokens=max_tokens,
            temperature=temperature,
            level=f"topic under {parent}",
            response_key="topic_name",
        )
    if selected:
        chosen = next(
            (item for item in candidates if item["name"] == selected["id"]),
            None,
        )
        if chosen is not None:
            return chosen, "llm_semantic", selected["reason"] or "semantic reranking selected the topic"
    method = "deterministic" if not use_llm or router_llm is None else "deterministic_fallback"
    reason = (
        "metadata retrieval selected the highest-scoring topic"
        if method == "deterministic"
        else "LLM returned an invalid topic ID; metadata retrieval selected the topic"
    )
    return candidates[0], method, reason


def _choose_derived(
    router_llm: Any,
    *,
    use_llm: bool,
    text: str,
    parent: str,
    candidates: list[dict[str, Any]],
    max_tokens: int,
    temperature: float,
) -> tuple[dict[str, Any] | None, str, str]:
    if not candidates:
        return None, "none", "no cross-category method Skill matched the selected category"
    selected = None
    if use_llm and router_llm is not None:
        selected = _llm_select(
            router_llm,
            text=text,
            candidates=candidates,
            max_tokens=max_tokens,
            temperature=temperature,
            level=f"method Skill under {parent}",
            response_key="derived_skill_name",
        )
    if selected:
        chosen = next(
            (item for item in candidates if item["name"] == selected["id"]),
            None,
        )
        if chosen is not None:
            return chosen, "llm_semantic", selected["reason"] or "semantic reranking selected the method Skill"
    method = "deterministic" if not use_llm or router_llm is None else "deterministic_fallback"
    reason = (
        "metadata retrieval selected the highest-scoring method Skill"
        if method == "deterministic"
        else "LLM returned an invalid method Skill ID; metadata retrieval selected the method Skill"
    )
    return candidates[0], method, reason


def _rank_candidates(
    descriptors: Iterable[SkillDescriptor],
    text: str,
    *,
    subject: str,
    subfield: str,
    category: str,
) -> list[dict[str, Any]]:
    requested = _safe_resolve_skill(category=category, subject=subject)
    text_tokens = _tokens(text)
    ranked: list[dict[str, Any]] = []
    for descriptor in descriptors:
        card = dict((descriptor.metadata or {}).get("card") or {}) or _read_card(descriptor)
        metadata_tokens = _tokens(
            " ".join(
                [
                    descriptor.name,
                    descriptor.description,
                    descriptor.when_to_use,
                    descriptor.when_not_to_use,
                    str(card.get("subject") or ""),
                    str(card.get("competition_categories") or ""),
                    str(card.get("subfields") or ""),
                    str(card.get("tags") or ""),
                ]
            )
        )
        score = sum(1 for token in text_tokens if token in metadata_tokens)
        if requested and descriptor.name == requested:
            score += 100
        if subject and subject != "general" and _subject_matches(descriptor, card, subject):
            score += 45
        if subfield and subfield != "general" and subfield in metadata_tokens:
            score += 20
        if descriptor.name == "advanced-mathematics-topics":
            score += 1
        ranked.append(
            {
                "name": descriptor.name,
                "description": descriptor.description,
                "when_to_use": descriptor.when_to_use,
                "when_not_to_use": descriptor.when_not_to_use,
                "subject": str(card.get("subject") or "general"),
                "subfields": list(card.get("subfields") or [])[:12],
                "tags": list(card.get("tags") or [])[:12],
                "score": score,
            }
        )
    return sorted(ranked, key=lambda item: (-int(item["score"]), item["name"]))


def _rank_topic_candidates(
    descriptors: Iterable[SkillDescriptor],
    text: str,
    *,
    subfield: str,
) -> list[dict[str, Any]]:
    text_tokens = _tokens(text)
    requested = str(subfield or "").lower().replace("-", "_")
    ranked: list[dict[str, Any]] = []
    for descriptor in descriptors:
        metadata = descriptor.metadata or {}
        signals = str(metadata.get("signals") or "")
        methods = str(metadata.get("primary_methods") or "")
        topic = str(metadata.get("topic") or descriptor.name)
        tokens = _tokens(" ".join([topic, signals, methods, descriptor.when_to_use]))
        score = sum(1 for token in text_tokens if token in tokens)
        if requested and requested not in {"general", "unknown"} and (
            requested == topic.lower().replace("-", "_") or requested in tokens
        ):
            score += 30
        ranked.append(
            {
                "name": descriptor.name,
                "description": descriptor.description,
                "when_to_use": descriptor.when_to_use,
                "when_not_to_use": descriptor.when_not_to_use,
                "signals": signals,
                "primary_methods": methods,
                "required_conditions": str(metadata.get("required_conditions") or ""),
                "score": score,
            }
        )
    return sorted(ranked, key=lambda item: (-int(item["score"]), item["name"]))


def _rank_derived_candidates(
    descriptors: Iterable[SkillDescriptor],
    text: str,
    *,
    category: str,
    subject: str,
    subfield: str,
) -> list[dict[str, Any]]:
    """Retrieve method Skills by compact metadata, constrained by category affinity."""

    text_tokens = _tokens(text)
    category_key = str(category or "").strip().lower().replace("_", "-")
    subject_key = str(subject or "").strip().lower().replace("_", "-")
    subfield_key = str(subfield or "").strip().lower().replace("_", "-")
    ranked: list[dict[str, Any]] = []
    for descriptor in descriptors:
        tree = dict((descriptor.metadata or {}).get("tree") or {})
        affinities = {
            str(item).strip().lower().replace("_", "-")
            for item in tree.get("category_affinity") or []
            if str(item).strip()
        }
        affinity_match = category_key in affinities or subject_key in affinities
        if affinities and not affinity_match:
            continue
        signals = _metadata_text(tree.get("recognition_signals"))
        methods = _metadata_text(tree.get("core_methods"))
        selection = _metadata_text(tree.get("method_selection_rules"))
        negatives = _metadata_text(tree.get("confusable_with"))
        metadata_text = " ".join(
            [descriptor.name, descriptor.description, descriptor.when_to_use,
             descriptor.when_not_to_use, signals, methods, selection, negatives,
             " ".join(affinities)]
        )
        score = sum(1 for token in text_tokens if token in _tokens(metadata_text))
        if affinity_match:
            score += 35
        if subfield_key and subfield_key not in {"general", "unknown"}:
            if subfield_key in _tokens(metadata_text):
                score += 12
        ranked.append(
            {
                "name": descriptor.name,
                "description": descriptor.description,
                "when_to_use": descriptor.when_to_use,
                "when_not_to_use": descriptor.when_not_to_use,
                "category_affinity": sorted(affinities),
                "recognition_signals": signals,
                "core_methods": methods,
                "method_selection_rules": selection,
                "confusable_with": negatives,
                "code_opportunities": _metadata_text(tree.get("code_opportunities")),
                "verification_methods": _metadata_text(tree.get("verification_methods")),
                "failure_patterns": _metadata_text(tree.get("failure_patterns")),
                "score": score,
            }
        )
    return sorted(ranked, key=lambda item: (-int(item["score"]), item["name"]))


def _metadata_text(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        return "; ".join(str(item).strip() for item in value if str(item).strip())
    return str(value or "").strip()


def _llm_select(
    router_llm: Any,
    *,
    text: str,
    candidates: list[dict[str, Any]],
    max_tokens: int,
    temperature: float,
    level: str,
    response_key: str,
) -> dict[str, Any] | None:
    payload = {
        "routing_level": level,
        "problem": text[:12000],
        "candidates": [
            {
                response_key: item["name"],
                "description": item["description"][:500],
                "when_to_use": item["when_to_use"][:500],
                "when_not_to_use": item["when_not_to_use"][:500],
                "subject": item.get("subject", ""),
                "subfields": item.get("subfields", []),
                "tags": item.get("tags", []),
                "signals": item.get("signals", ""),
                "primary_methods": item.get("primary_methods", ""),
                "category_affinity": item.get("category_affinity", []),
                "recognition_signals": item.get("recognition_signals", ""),
                "core_methods": item.get("core_methods", ""),
                "method_selection_rules": item.get("method_selection_rules", ""),
                "confusable_with": item.get("confusable_with", ""),
                "code_opportunities": item.get("code_opportunities", ""),
                "verification_methods": item.get("verification_methods", ""),
                "failure_patterns": item.get("failure_patterns", ""),
            }
            for item in candidates
        ],
    }
    try:
        response = router_llm(
            json.dumps(payload, ensure_ascii=False),
            conversation_messages=None,
            temperature=float(temperature),
            max_tokens=max(128, int(max_tokens)),
            thinking_mode=False,
        )
        if bool(getattr(response, "was_truncated", False)):
            return None
        data = _parse_json_object(str(getattr(response, "content", "") or ""))
        if not isinstance(data, dict):
            return None
        selected = str(data.get(response_key) or "").strip().lower()
        allowed = {str(item["name"]).lower() for item in candidates}
        if selected not in allowed:
            return None
        try:
            confidence = max(0.0, min(1.0, float(data.get("confidence", 0.5))))
        except (TypeError, ValueError):
            confidence = 0.5
        return {
            "id": selected,
            "confidence": confidence,
            "reason": str(data.get("reason") or "").strip()[:500],
        }
    except Exception:
        return None


def _confidence_from_score(score: Any) -> float:
    value = int(score or 0)
    return 0.9 if value >= 100 else 0.75 if value >= 25 else 0.35


def _routing_text(problem: str, parsed: ParsedProblem | None) -> str:
    values = [problem]
    if parsed is not None:
        values.extend(
            [
                parsed.problem_type,
                *parsed.subfield_candidates,
                parsed.target,
                parsed.domain,
                parsed.answer_type,
                *parsed.variables,
                *parsed.conditions,
            ]
        )
    return "\n".join(str(value).strip() for value in values if str(value).strip())


def _tokens(value: Any) -> set[str]:
    return set(re.findall(r"[a-z][a-z0-9]+", str(value or "").lower()))


def _subject_matches(descriptor: SkillDescriptor, card: dict[str, Any], subject: str) -> bool:
    subject = str(subject or "").lower().replace("_", "-")
    values = {
        descriptor.name.lower(),
        str(card.get("subject") or "").lower().replace("_", "-"),
        *[
            str(item).lower().replace("_", "-")
            for item in card.get("subject_aliases", []) or []
        ],
    }
    return subject in values or subject in descriptor.name.lower()


def _safe_resolve_skill(*, category: str, subject: str) -> str:
    if str(subject or "").strip().lower() in {"", "general", "unknown"} and str(
        category or ""
    ).strip().lower() in {"", "general", "unknown"}:
        return ""
    try:
        return str(resolve_skill(category=category, subject=subject).get("skill") or "")
    except (KeyError, ValueError):
        return ""


def _read_card(descriptor: SkillDescriptor) -> dict[str, Any]:
    path = descriptor.path.parent / "skill.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _parse_json_object(raw: str) -> dict[str, Any] | None:
    candidates = [raw]
    inline = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    if inline:
        candidates.append(inline.group(0))
    for candidate in candidates:
        try:
            value = json.loads(candidate)
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
        if isinstance(value, dict):
            return value
    return None


__all__ = [
    "SKILL_ROUTER_SYSTEM_PROMPT",
    "SkillRouteDecision",
    "apply_skill_route",
    "route_skill",
]
