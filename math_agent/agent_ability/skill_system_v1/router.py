"""Conservative, deterministic router for the optional subject Skill layer.

The router is deliberately subject-first.  It can add a small amount of
domain knowledge or attention guidance, but it must also be willing to return
``NONE``.  It never reads answers, item indices, or previous model output.
"""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping


ROOT = Path(__file__).resolve().parent
CATALOG_PATH = ROOT / "catalog.json"
SUBJECTS_PATH = ROOT / "subjects"

_QUICK_TYPES = {"objective", "fill_blank"}
_TYPE_CATEGORIES = {
    "objective": "choice",
    "judgement": "judgement",
    "fill_blank": "fill_blank",
    "counting": "complex_determined",
    "exact_calculation": "complex_determined",
    "structural_reasoning": "complex_determined",
}
_SKILL_TYPES = {"KNOWLEDGE", "METHOD", "NONE"}

_SUBJECT_DISPLAY_NAMES = {
    "abstract_algebra": "Abstract algebra",
    "advanced_courses": "Advanced courses",
    "complex_analysis": "Complex analysis",
    "differential_geometry": "Differential geometry",
    "discrete_mathematics": "Discrete mathematics",
    "functional_analysis": "Functional analysis",
    "higher_algebra": "Higher algebra",
    "linear_regression": "Linear regression",
    "mathematical_analysis": "Mathematical analysis",
    "measure_integral": "Measure and integration",
    "numerical_analysis": "Numerical analysis",
    "operations_research": "Operations research",
    "ordinary_differential_equations": "Ordinary differential equations",
    "partial_differential_equations": "Partial differential equations",
    "probability": "Probability",
    "random_processes": "Random processes",
    "statistical_inference": "Statistical inference",
    "topology": "Topology",
}

# The catalog remains the source of truth for the Skill inventory.  These
# rules only express high-information domain distinctions that are unsafe to
# infer from shared words such as "condition", "compact", or "random".
_DISAMBIGUATION_RULES: tuple[
    tuple[str, tuple[str, ...], tuple[str, ...]], ...
] = (
    (
        "partial_differential_equations",
        (
            "partial differential equation",
            "partial differential equations",
            "laplacian",
            "elliptic operator",
            "parabolic equation",
            "hyperbolic equation",
            "poisson equation",
            "weak solution",
            "偏微分方程",
            "拉普拉斯算子",
        ),
        ("numerical_analysis", "ordinary_differential_equations"),
    ),
    (
        "ordinary_differential_equations",
        (
            "ordinary differential equation",
            "ordinary differential equations",
            "ode",
            "initial value problem",
            "ode system",
            "常微分方程",
            "初值问题",
        ),
        ("partial_differential_equations",),
    ),
    (
        "numerical_analysis",
        (
            "finite difference",
            "central difference",
            "truncation error",
            "rounding error",
            "numerical approximation",
            "numerical method",
            "discretization",
            "convergence order",
            "差分公式",
            "截断误差",
            "舍入误差",
            "数值近似",
            "离散化",
        ),
        ("higher_algebra",),
    ),
    (
        "higher_algebra",
        (
            "matrix rank",
            "eigenvalue",
            "eigenvalues",
            "characteristic polynomial",
            "quadratic form",
            "matrix representation",
            "matrix a",
            "condition number",
            "condition number of a matrix",
            "矩阵秩",
            "特征值",
            "特征多项式",
            "二次型",
            "条件数",
        ),
        ("numerical_analysis",),
    ),
    (
        "random_processes",
        (
            "random walk",
            "markov chain",
            "stochastic process",
            "hitting time",
            "cover time",
            "transition probability",
            "random process",
            "随机游走",
            "马尔可夫链",
            "随机过程",
            "到达时间",
            "覆盖时间",
        ),
        ("probability", "statistical_inference"),
    ),
    (
        "probability",
        (
            "random variable",
            "conditional probability",
            "sample space",
            "independent events",
            "expectation",
            "binomial distribution",
            "probability distribution",
            "随机变量",
            "条件概率",
            "样本空间",
            "独立事件",
            "期望",
        ),
        ("statistical_inference",),
    ),
    (
        "statistical_inference",
        (
            "estimator",
            "confidence interval",
            "hypothesis test",
            "population parameter",
            "statistical inference",
            "估计量",
            "置信区间",
            "假设检验",
            "总体参数",
        ),
        ("probability", "linear_regression"),
    ),
    (
        "linear_regression",
        (
            "linear regression",
            "least squares",
            "ordinary least squares",
            "ols",
            "stepwise regression",
            "regression coefficient",
            "exogeneity",
            "linear model",
            "线性回归",
            "最小二乘",
            "回归系数",
            "外生性",
        ),
        ("statistical_inference",),
    ),
    (
        "measure_integral",
        (
            "lebesgue",
            "riemann integrable",
            "measurable function",
            "almost everywhere",
            "measure zero",
            "measure and integration",
            "勒贝格",
            "黎曼可积",
            "可测函数",
            "几乎处处",
            "零测集",
        ),
        ("mathematical_analysis",),
    ),
    (
        "topology",
        (
            "topological space",
            "open cover",
            "continuous map between spaces",
            "homeomorphism",
            "fundamental group",
            "topology",
            "拓扑空间",
            "开覆盖",
            "同胚",
            "基本群",
        ),
        ("mathematical_analysis",),
    ),
    (
        "mathematical_analysis",
        (
            "cauchy sequence",
            "uniform continuity",
            "uniform convergence",
            "complete metric space",
            "limit of a sequence",
            "mathematical analysis",
            "柯西列",
            "一致连续",
            "一致收敛",
            "完备度量空间",
            "数列极限",
        ),
        ("topology",),
    ),
    (
        "complex_analysis",
        (
            "holomorphic",
            "analytic function of a complex variable",
            "residue theorem",
            "contour integral",
            "complex analysis",
            "复变函数",
            "全纯函数",
            "留数定理",
            "围道积分",
        ),
        ("mathematical_analysis", "numerical_analysis"),
    ),
    (
        "differential_geometry",
        (
            "manifold",
            "tangent bundle",
            "curvature tensor",
            "geodesic",
            "differential form",
            "differential geometry",
            "流形",
            "切空间",
            "曲率张量",
            "测地线",
            "微分形式",
        ),
        ("mathematical_analysis",),
    ),
    (
        "functional_analysis",
        (
            "banach space",
            "hilbert space",
            "bounded linear operator",
            "weak convergence",
            "dual space",
            "functional analysis",
            "巴拿赫空间",
            "希尔伯特空间",
            "有界线性算子",
            "弱收敛",
            "对偶空间",
        ),
        ("partial_differential_equations", "mathematical_analysis"),
    ),
)


@lru_cache(maxsize=1)
def _catalog() -> dict[str, Any]:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def _normalized(value: object) -> str:
    return unicodedata.normalize("NFKC", str(value or "")).casefold()


def _text_variants(value: object) -> list[str]:
    """Return conservative normalizations, including common mojibake repairs."""

    original = str(value or "")
    variants = [_normalized(original)]
    for source, target in (("gbk", "utf-8"), ("latin1", "utf-8")):
        try:
            repaired = original.encode(source).decode(target)
        except (UnicodeError, LookupError):
            continue
        normalized = _normalized(repaired)
        if normalized and normalized not in variants:
            variants.append(normalized)
    return variants


def _contains(text: str, cue: str) -> bool:
    needle = _normalized(cue).strip()
    if not needle:
        return False
    if needle.startswith("regex:"):
        try:
            return any(
                re.search(needle[6:], variant, flags=re.IGNORECASE) is not None
                for variant in _text_variants(text)
            )
        except re.error:
            return False
    if ".*" in needle:
        try:
            return any(
                re.search(needle, variant, flags=re.IGNORECASE) is not None
                for variant in _text_variants(text)
            )
        except re.error:
            return False
    for variant in _text_variants(text):
        if re.fullmatch(r"[a-z0-9 .'-]+", needle):
            words = needle.split()
            pattern_words = [re.escape(word) for word in words]
            if pattern_words and not words[-1].endswith("s"):
                pattern_words[-1] += r"s?"
            pattern = r"\s+".join(pattern_words)
            if re.search(rf"(?<![a-z0-9]){pattern}(?![a-z0-9])", variant):
                return True
        elif needle in variant:
            return True
    return False


def _metadata_subject(metadata: Mapping[str, Any] | None) -> str:
    if not isinstance(metadata, Mapping):
        return ""
    for key in ("subject", "discipline", "course", "domain"):
        value = metadata.get(key)
        if isinstance(value, (list, tuple)):
            value = " ".join(str(item) for item in value)
        if str(value or "").strip():
            return _normalized(value)
    return ""


def _subject_aliases(subject: Mapping[str, Any]) -> list[str]:
    subject_id = str(subject.get("id") or "")
    display = _SUBJECT_DISPLAY_NAMES.get(subject_id, str(subject.get("name") or subject_id))
    return [subject_id, display, *(str(item) for item in subject.get("aliases", []) or [])]


def _declared_match(declared: str, subject: Mapping[str, Any]) -> bool:
    if not declared:
        return False
    return any(
        declared == _normalized(alias)
        or declared in _normalized(alias)
        or _normalized(alias) in declared
        for alias in _subject_aliases(subject)
        if str(alias).strip()
    )


def _hits(text: str, cues: list[str] | tuple[str, ...]) -> list[str]:
    return [str(cue) for cue in cues if _contains(text, str(cue))]


def _specific_hits(text: str, subject_id: str) -> list[str]:
    for winner, cues, _losers in _DISAMBIGUATION_RULES:
        if winner == subject_id:
            return _hits(text, cues)
    return []


def _subject_scores(
    problem: str,
    metadata: Mapping[str, Any] | None,
    catalog: Mapping[str, Any],
) -> list[dict[str, Any]]:
    declared = _metadata_subject(metadata)
    ranked: list[dict[str, Any]] = []
    for subject in catalog.get("subjects", []) or []:
        subject_id = str(subject.get("id") or "")
        name = _SUBJECT_DISPLAY_NAMES.get(subject_id, str(subject.get("name") or subject_id))
        evidence: list[str] = []
        declared_match = _declared_match(declared, subject)
        if declared_match:
            raw_score = 10.0
            evidence.append("allowlisted_subject_metadata")
        else:
            priority_hits = _hits(problem, tuple(str(x) for x in subject.get("priority_cues", []) or []))
            group_hits: list[tuple[float, list[str]]] = []
            raw_score = 0.0
            for group in subject.get("signal_groups", []) or []:
                cues = tuple(str(x) for x in group.get("cues", []) or [])
                found = _hits(problem, cues)
                if found:
                    weight = float(group.get("weight", 0.0) or 0.0)
                    raw_score += weight * (1.0 + min(len(found) - 1, 3) * 0.12)
                    group_hits.append((weight, found))
            if priority_hits:
                raw_score += 1.25 + min(len(priority_hits) - 1, 3) * 0.15
                evidence.extend(priority_hits[:4])
            for _weight, found in group_hits:
                evidence.extend(found[:4])
            specific = _specific_hits(problem, subject_id)
            if specific:
                raw_score += 0.75 + min(len(specific) - 1, 2) * 0.12
                evidence.extend(specific[:3])
        if raw_score <= 0:
            continue
        # Keep score in the public [0, 1] range while preserving ordering.
        confidence = 1.0 if declared_match else min(0.99, 0.42 + raw_score * 0.34)
        ranked.append(
            {
                "id": subject_id,
                "name": name,
                "score": round(confidence, 4),
                "raw_score": raw_score,
                "evidence": list(dict.fromkeys(evidence))[:8],
                "declared": declared_match,
                "source_coverage": str(subject.get("source_coverage") or "unknown"),
                "injectable": bool(subject.get("injectable")),
            }
        )
    return _apply_disambiguation(problem, ranked)


def _apply_disambiguation(text: str, ranked: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_id = {str(item.get("id")): item for item in ranked}
    for winner, cues, losers in _DISAMBIGUATION_RULES:
        if not _hits(text, cues) or winner not in by_id:
            continue
        for loser in losers:
            item = by_id.get(loser)
            if not item or bool(item.get("declared")):
                continue
            item["raw_score"] = float(item.get("raw_score") or 0.0) * 0.2
            item["score"] = round(min(0.99, 0.42 + item["raw_score"] * 0.34), 4)
            evidence = list(item.get("evidence") or [])
            evidence.append(f"suppressed_by:{winner}")
            item["evidence"] = list(dict.fromkeys(evidence))[:8]
    return sorted(
        [item for item in ranked if float(item.get("score") or 0.0) > 0],
        key=lambda item: (-float(item.get("score") or 0.0), -float(item.get("raw_score") or 0.0), str(item.get("id"))),
    )


def _question_type(problem: str, catalog: Mapping[str, Any]) -> dict[str, Any] | None:
    raw = str(problem or "")
    text = _normalized(raw)
    if re.search(r"(?m)^\s*(?:[\[(]?[a-e][\])]?[.)、]|[a-e][：:])", raw, re.I):
        return {
            "id": "objective",
            "skill": "type.quick_objective",
            "category": "choice",
            "score": 1.0,
            "evidence": ["explicit answer options"],
            "guidance": "Identify the requested object, quantifiers, conditions, and answer format; perform only the minimum checks needed to reject incompatible options.",
        }
    if any(_contains(text, cue) for cue in ("true or false", "判断题", "判断下列", "正确的是", "错误的是")):
        return {
            "id": "judgement",
            "skill": "type.quick_objective",
            "category": "judgement",
            "score": 1.0,
            "evidence": ["judgement wording"],
            "guidance": "Check the quantifier and the exact conditions; a single counterexample defeats a universal claim, while a local example does not establish one.",
        }
    ranked: list[dict[str, Any]] = []
    for item in catalog.get("problem_types", []) or []:
        item_id = str(item.get("id") or "")
        hits = _hits(text, tuple(str(x) for x in item.get("cues", []) or []))
        if not hits:
            continue
        ranked.append(
            {
                "id": item_id,
                "skill": str(item.get("skill") or ""),
                "category": _TYPE_CATEGORIES.get(item_id, "complex_determined"),
                "score": float(item.get("weight", 0.0) or 0.0),
                "evidence": list(dict.fromkeys(hits))[:5],
                "guidance": str(item.get("guidance") or "").strip(),
            }
        )
    if not ranked:
        return None
    ranked.sort(key=lambda item: (-float(item["score"]), str(item["id"])))
    return ranked[0] if float(ranked[0]["score"]) >= 0.68 else None


def _subject_skill_text(subject_id: str) -> str:
    path = SUBJECTS_PATH / subject_id / "SKILL.md"
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8").strip()
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            text = parts[2].strip()
    return text


def _subject_candidate_records(ranked: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    return [
        {
            "id": item["id"],
            "name": item["name"],
            "score": item["score"],
            "evidence": item["evidence"],
            "source_coverage": item["source_coverage"],
            "injectable": item["injectable"],
        }
        for item in ranked[:limit]
    ]


def _skill_ids_for_subject(
    subject: Mapping[str, Any],
    question_type: Mapping[str, Any] | None,
) -> tuple[list[str], str]:
    enhancements = subject.get("enhancements", {}) or {}
    knowledge = [str(item) for item in enhancements.get("knowledge", []) or []]
    methods = [str(item) for item in enhancements.get("methods", []) or []]
    problem_types = [str(item) for item in enhancements.get("problem_types", []) or []]
    category = str((question_type or {}).get("category") or "complex_determined")
    if category in {"choice", "judgement", "fill_blank"}:
        core = knowledge or methods
    else:
        core = methods or knowledge
    skill_type = "METHOD" if core and core[0].startswith("method.") else "KNOWLEDGE" if core else "NONE"
    ordered = list(core)
    domain_id = f"domain.{subject.get('id')}"
    if domain_id not in ordered and subject.get("id"):
        ordered.append(domain_id)
    type_skill = str((question_type or {}).get("skill") or "")
    if type_skill and type_skill in problem_types and type_skill not in ordered:
        ordered.append(type_skill)
    return ordered, skill_type


def _candidate_ids(
    ranked: list[dict[str, Any]],
    question_type: Mapping[str, Any] | None,
    catalog: Mapping[str, Any],
    limit: int,
) -> list[str]:
    by_id = {str(item.get("id")): item for item in catalog.get("subjects", []) or []}
    result: list[str] = []
    for ranked_subject in ranked:
        subject = by_id.get(str(ranked_subject.get("id")))
        if not subject or not bool(subject.get("injectable")):
            continue
        ids, _skill_type = _skill_ids_for_subject(subject, question_type)
        for skill_id in ids:
            if skill_id not in result:
                result.append(skill_id)
            if len(result) >= limit:
                return result
    return result


def _empty_route(*, enabled: bool, reason: str) -> dict[str, Any]:
    return {
        "version": "2.1",
        "enabled": enabled,
        "decision": "NONE",
        "primary_skill": "NONE",
        "skill_type": "NONE",
        "selected_skill_ids": [],
        "candidate_skill_ids": [],
        "subject_id": "NONE",
        "subject_name": "NONE",
        "matched_subject": "NONE",
        "subject_confidence": 0.0,
        "subject_candidates": [],
        "question_type": "NONE",
        "question_type_category": "complex_determined",
        "confidence": 0.0,
        "source_coverage": "NONE",
        "enhancements": {"domain": [], "knowledge": [], "methods": [], "problem_type": [], "process": []},
        "process_profile": "NONE",
        "evidence": [],
        "reason": reason,
        "context": "",
    }


def route_problem(
    problem: str,
    metadata: Mapping[str, Any] | None = None,
    *,
    enabled: bool = True,
) -> dict[str, Any]:
    """Route a problem to an optional subject bundle or return ``NONE``."""

    if not enabled:
        return _empty_route(enabled=False, reason="skill routing disabled")
    problem_text = str(problem or "").strip()
    if not problem_text:
        return _empty_route(enabled=True, reason="empty problem")

    catalog = _catalog()
    ranked = _subject_scores(problem_text, metadata, catalog)
    abstention = catalog.get("abstention", {}) or {}
    min_score = float(abstention.get("domain_min_score", 0.58) or 0.58)
    margin = float(abstention.get("ambiguity_margin", 0.16) or 0.16)
    candidate_limit = max(1, int(abstention.get("max_subject_candidates", 3) or 3))
    question_type = _question_type(problem_text, catalog)
    subject_candidates = _subject_candidate_records(ranked, candidate_limit)
    candidate_skill_ids = _candidate_ids(
        ranked,
        question_type,
        catalog,
        max(1, int(abstention.get("max_candidate_skills", 3) or 3)),
    )
    selected_subject = ranked[0] if ranked and ranked[0]["score"] >= min_score else None
    if (
        selected_subject
        and not selected_subject.get("declared")
        and len(ranked) > 1
        and ranked[1]["score"] >= min_score
        and selected_subject["score"] - ranked[1]["score"] < margin
    ):
        selected_subject = None
    question_id = str(question_type.get("id")) if question_type else "NONE"
    question_category = str(question_type.get("category")) if question_type else "complex_determined"

    if not selected_subject:
        result = _empty_route(enabled=True, reason="no sufficiently supported or unambiguous subject match")
        result["subject_candidates"] = subject_candidates
        result["candidate_skill_ids"] = candidate_skill_ids
        result["question_type"] = question_id
        result["question_type_category"] = question_category
        return result

    subject_by_id = {str(item.get("id")): item for item in catalog.get("subjects", []) or []}
    subject = subject_by_id.get(str(selected_subject["id"])) or {}
    subject_id = str(subject.get("id") or "")
    if not bool(subject.get("injectable")):
        result = _empty_route(enabled=True, reason="subject is present but has no source-supported Skill bundle")
        result["subject_candidates"] = subject_candidates
        result["candidate_skill_ids"] = candidate_skill_ids
        result["question_type"] = question_id
        result["question_type_category"] = question_category
        result["subject_confidence"] = selected_subject["score"]
        result["confidence"] = selected_subject["score"]
        result["matched_subject"] = subject_id
        return result

    skill_text = _subject_skill_text(subject_id)
    if not skill_text:
        result = _empty_route(enabled=True, reason="selected subject folder is unavailable")
        result["subject_candidates"] = subject_candidates
        result["candidate_skill_ids"] = candidate_skill_ids
        result["question_type"] = question_id
        result["question_type_category"] = question_category
        return result

    selected, skill_type = _skill_ids_for_subject(subject, question_type)
    max_selected = max(1, int(abstention.get("max_selected_skills", 3) or 3))
    selected = selected[:max_selected]
    if not selected:
        result = _empty_route(enabled=True, reason="subject has no optional enhancement bundle")
        result["subject_candidates"] = subject_candidates
        result["candidate_skill_ids"] = candidate_skill_ids
        result["question_type"] = question_id
        result["question_type_category"] = question_category
        return result

    enhancements = subject.get("enhancements", {}) or {}
    knowledge_ids = {str(item) for item in enhancements.get("knowledge", []) or []}
    method_ids = {str(item) for item in enhancements.get("methods", []) or []}
    type_ids = {str(item) for item in enhancements.get("problem_types", []) or []}
    selected_knowledge = [item for item in selected if item in knowledge_ids]
    selected_methods = [item for item in selected if item in method_ids]
    selected_domain = [item for item in selected if item == f"domain.{subject_id}"]
    selected_types = [item for item in selected if item in type_ids]
    primary = next((item for item in selected if item.startswith(("knowledge.", "method."))), selected[0])
    process_profile = str(subject.get("process_profile") or "").strip() or "NONE"
    bundle = [
        "This is an optional subject Skill, not a prerequisite or a solution.",
        "Follow the problem statement and verified evidence if they conflict with this guidance.",
        f"[subject:{subject_id}]\n{skill_text}",
        f"[process_profile]\n{process_profile}",
    ]
    if question_type and question_type.get("guidance"):
        bundle.append(f"[problem_type_profile]\n{question_type['guidance']}")
    return {
        "version": "2.1",
        "enabled": True,
        "decision": "INJECT",
        "primary_skill": primary,
        "skill_type": skill_type if skill_type in _SKILL_TYPES else "NONE",
        "selected_skill_ids": selected,
        "candidate_skill_ids": candidate_skill_ids,
        "subject_id": subject_id,
        "subject_name": _SUBJECT_DISPLAY_NAMES.get(subject_id, str(subject.get("name") or subject_id)),
        "matched_subject": subject_id,
        "subject_confidence": selected_subject["score"],
        "subject_candidates": subject_candidates,
        "question_type": question_id,
        "question_type_category": question_category,
        "confidence": round(max(selected_subject["score"], question_type["score"] if question_type else 0.0), 4),
        "source_coverage": str(subject.get("source_coverage") or "unknown"),
        "enhancements": {
            "domain": selected_domain,
            "knowledge": selected_knowledge,
            "methods": selected_methods,
            "problem_type": selected_types,
            "process": [],
        },
        "process_profile": process_profile,
        "evidence": list(dict.fromkeys(selected_subject.get("evidence", []) + (question_type or {}).get("evidence", [])))[:10],
        "reason": "subject-first route with internal optional enhancements",
        "context": "\n\n".join(bundle),
    }


__all__ = ["route_problem"]
