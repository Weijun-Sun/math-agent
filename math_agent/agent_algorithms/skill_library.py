"""加载并路由规范数学能力库。

能力树属于数据而非 Python 包。本模块是 Intern 与
``math-agent-capabilities`` 之间唯一的运行时适配器。
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any, Iterable

from math_agent.agent_algorithms.nodes.extract import normalize_competition_category
from math_agent.agent_algorithms.schemas import ParsedProblem, RouteDecision


CAPABILITY_ROOT = Path(__file__).resolve().parents[1] / "math-agent-capabilities"
SKILLS_ROOT = CAPABILITY_ROOT / "skills"
DOMAIN_ROOT = SKILLS_ROOT / "domains"

CATEGORY_TO_SUBJECT = {
    "离散数学": "discrete_math",
    "数值分析": "numerical_analysis",
    "测度积分": "real_analysis",
    "微分几何": "differential_geometry",
    "概率论": "probability_statistics",
    "抽象代数": "abstract_algebra",
    "随机过程": "probability_statistics",
    "复分析": "complex_analysis",
    "常微分方程": "ordinary_differential_equations",
    "统计推断": "probability_statistics",
    "泛函分析": "functional_analysis",
    "线性回归": "probability_statistics",
    "偏微分方程": "partial_differential_equations",
    "非基础及进阶课程": "general",
    "高等代数": "linear_algebra",
    "运筹学": "operations_research",
    "数学分析": "calculus",
    "拓扑学": "topology",
}

SUBJECT_TO_CATEGORY = {
    "discrete_math": "离散数学",
    "combinatorics": "离散数学",
    "numerical_analysis": "数值分析",
    "real_analysis": "测度积分",
    "differential_geometry": "微分几何",
    "geometry": "微分几何",
    "probability_statistics": "概率论",
    "abstract_algebra": "抽象代数",
    "complex_analysis": "复分析",
    "ordinary_differential_equations": "常微分方程",
    "functional_analysis": "泛函分析",
    "partial_differential_equations": "偏微分方程",
    "linear_algebra": "高等代数",
    "operations_research": "运筹学",
    "optimization": "运筹学",
    "calculus": "数学分析",
    "inequality": "数学分析",
    "topology": "拓扑学",
}


def route_subject_for_category(category: str) -> str:
    normalized = normalize_competition_category(category)
    return CATEGORY_TO_SUBJECT.get(normalized, "general")


def competition_category_for_subject(subject: str) -> str:
    return SUBJECT_TO_CATEGORY.get(str(subject or "").strip(), "非基础及进阶课程")


SKILL_ROUTER_SYSTEM_PROMPT = """
你是数学能力卡的窄路由器。候选项已经由系统限定；你只能从候选 ID 中
选择一个，不能发明 ID，也不能选择工具、工作流或 Agent。根据题目的目标、
对象、假设和所需证明层次判断，而不是只匹配关键词。只返回严格 JSON。
领域层使用 skill_name，子领域层使用 topic_name，方法卡层使用
derived_skill_name，例如：
{"skill_name":"候选ID","confidence":0.8,"reason":"简短依据"}
""".strip()


@dataclass(frozen=True)
class SkillDescriptor:
    name: str
    description: str
    path: Path
    category_dir: str
    layer: str
    when_to_use: str = ""
    when_not_to_use: str = ""
    metadata: dict[str, Any] | None = None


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


def _read_utf8(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def _frontmatter(path: Path) -> tuple[dict[str, str], str]:
    text = _read_utf8(path)
    if not text.startswith("---"):
        raise ValueError(f"{path}: 缺少 YAML frontmatter")
    parts = text.split("---", 2)
    if len(parts) != 3:
        raise ValueError(f"{path}: YAML frontmatter 不完整")
    metadata: dict[str, str] = {}
    for line in parts[1].splitlines():
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line.strip())
        if match:
            metadata[match.group(1)] = match.group(2).strip().strip('"').strip("'")
    if not metadata.get("name") or not metadata.get("description"):
        raise ValueError(f"{path}: frontmatter 必须包含 name 和 description")
    return metadata, parts[2].lstrip()


def _first_section(text: str, heading: str, limit: int = 900) -> str:
    match = re.search(
        rf"^##\s+{re.escape(heading)}\s*$\n(.*?)(?=^##\s+|\Z)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    return str(match.group(1) if match else "").strip()[:limit]


def _domain_descriptors() -> list[SkillDescriptor]:
    if not DOMAIN_ROOT.is_dir():
        raise FileNotFoundError(f"数学能力库不存在：{DOMAIN_ROOT}")
    result: list[SkillDescriptor] = []
    for domain in sorted(DOMAIN_ROOT.iterdir(), key=lambda item: item.name):
        skill_path = domain / "SKILL.md"
        if not domain.is_dir() or not skill_path.is_file():
            continue
        metadata, body = _frontmatter(skill_path)
        result.append(
            SkillDescriptor(
                name=metadata["name"].strip().lower(),
                description=metadata["description"],
                path=skill_path,
                category_dir=domain.name,
                layer="domain",
                when_to_use=_first_section(body, "主流程"),
                metadata={"domain": domain.name},
            )
        )
    return result


def discover_skills() -> list[SkillDescriptor]:
    """发现规范的顶层领域卡片。"""

    return _domain_descriptors()


def _domain_descriptor(skill_name: str) -> SkillDescriptor | None:
    requested = str(skill_name or "").strip().lower()
    return next(
        (
            descriptor
            for descriptor in _domain_descriptors()
            if descriptor.name == requested or descriptor.category_dir == skill_name
        ),
        None,
    )


def _subfield_descriptors(domain: SkillDescriptor) -> list[SkillDescriptor]:
    result: list[SkillDescriptor] = []
    root = domain.path.parent / "subfields"
    if not root.is_dir():
        return result
    for subfield in sorted(root.iterdir(), key=lambda item: item.name):
        skill_path = subfield / "SKILL.md"
        if not subfield.is_dir() or not skill_path.is_file():
            continue
        metadata, body = _frontmatter(skill_path)
        reference_names = [
            path.name
            for path in sorted((subfield / "references").glob("*.md"))
        ] if (subfield / "references").is_dir() else []
        result.append(
            SkillDescriptor(
                name=metadata["name"].strip().lower(),
                description=metadata["description"],
                path=skill_path,
                category_dir=domain.category_dir,
                layer="subfield",
                when_to_use=_first_section(body, "路由与执行纪律"),
                metadata={
                    "domain": domain.name,
                    "domain_dir": domain.category_dir,
                    "subfield": subfield.name,
                    "references": reference_names,
                },
            )
        )
    return result


def discover_skill_children(skill_name: str) -> list[SkillDescriptor]:
    domain = _domain_descriptor(skill_name)
    return _subfield_descriptors(domain) if domain is not None else []


def _all_subfields() -> Iterable[SkillDescriptor]:
    for domain in _domain_descriptors():
        yield from _subfield_descriptors(domain)


def _subfield_descriptor(skill_name: str) -> SkillDescriptor | None:
    requested = str(skill_name or "").strip().lower()
    return next(
        (
            descriptor
            for descriptor in _all_subfields()
            if descriptor.name == requested
            or str((descriptor.metadata or {}).get("subfield", "")).lower() == requested
        ),
        None,
    )


def _method_descriptors(subfield: SkillDescriptor) -> list[SkillDescriptor]:
    reference_root = subfield.path.parent / "references"
    if not reference_root.is_dir():
        return []
    result: list[SkillDescriptor] = []
    for path in sorted(reference_root.glob("*.md"), key=lambda item: item.name):
        body = _read_utf8(path)
        title_match = re.search(r"^#\s+(.+)$", body, flags=re.MULTILINE)
        title = str(title_match.group(1) if title_match else path.stem).strip()
        method_id = f"{subfield.name}::{path.stem}".lower()
        recognition = _first_section(body, "识别信号", limit=1200)
        failure = _first_section(body, "检查与失败条件", limit=800)
        core_match = re.search(r"^>\s*\*\*核心任务\*\*[:：]\s*(.+)$", body, re.MULTILINE)
        description = str(core_match.group(1) if core_match else recognition or title).strip()[:700]
        result.append(
            SkillDescriptor(
                name=method_id,
                description=description,
                path=path,
                category_dir=subfield.category_dir,
                layer="method",
                when_to_use=recognition,
                when_not_to_use=failure,
                metadata={
                    "title": title,
                    "parent": subfield.name,
                    "reference": path.name,
                },
            )
        )
    return result


def discover_derived_skills(category: str = "") -> list[SkillDescriptor]:
    """发现某个领域或选定子领域下的方法卡片。"""

    subfield = _subfield_descriptor(category)
    if subfield is not None:
        return _method_descriptors(subfield)
    domain = _domain_descriptor(category)
    if domain is None:
        return []
    return [
        method
        for child in _subfield_descriptors(domain)
        for method in _method_descriptors(child)
    ]


def _find_descriptor(skill_name: str) -> SkillDescriptor | None:
    requested = str(skill_name or "").strip().lower()
    domain = _domain_descriptor(requested)
    if domain is not None:
        return domain
    subfield = _subfield_descriptor(requested)
    if subfield is not None:
        return subfield
    if "::" in requested:
        parent_name, _ = requested.split("::", 1)
        parent = _subfield_descriptor(parent_name)
        if parent is not None:
            return next(
                (item for item in _method_descriptors(parent) if item.name == requested),
                None,
            )
    for domain in _domain_descriptors():
        for child in _subfield_descriptors(domain):
            method = next(
                (item for item in _method_descriptors(child) if item.name == requested),
                None,
            )
            if method is not None:
                return method
    return None


def load_skill(skill_name: str, max_chars: int | None = None) -> dict[str, Any]:
    descriptor = _find_descriptor(skill_name)
    if descriptor is None or descriptor.layer == "method":
        raise KeyError(f"未知领域或子领域 Skill：{skill_name}")
    metadata, body = _frontmatter(descriptor.path)
    if max_chars is not None:
        body = body[: max(0, int(max_chars))]
    return {
        "name": descriptor.name,
        "description": metadata["description"],
        "layer": descriptor.layer,
        "body": body,
        "path": descriptor.path,
        "metadata": descriptor.metadata or {},
        "references": {},
        "layers": [],
    }


def load_skill_context(
    skill_name: str,
    references: Iterable[str] | None = None,
    max_chars: int = 7000,
    layers: Iterable[str] | None = None,
    layer_max_chars: int = 1400,
) -> dict[str, Any]:
    del layers, layer_max_chars
    loaded = load_skill(skill_name, max_chars=max_chars)
    reference_root = Path(loaded["path"]).parent / "references"
    for name in references or ():
        relative = Path(str(name))
        candidate = (reference_root / relative).resolve()
        if reference_root.resolve() not in candidate.parents or not candidate.is_file():
            raise FileNotFoundError(f"Skill 方法卡不存在：{name}")
        loaded["references"][relative.as_posix()] = _read_utf8(candidate)
    return loaded


def load_derived_skill_context(skill_name: str, max_chars: int = 5000) -> dict[str, Any]:
    descriptor = _find_descriptor(skill_name)
    if descriptor is None or descriptor.layer != "method":
        raise KeyError(f"未知方法 Skill：{skill_name}")
    return {
        "name": descriptor.name,
        "description": descriptor.description,
        "when_to_use": descriptor.when_to_use,
        "when_not_to_use": descriptor.when_not_to_use,
        "layer": descriptor.layer,
        "metadata": descriptor.metadata or {},
        "body": _read_utf8(descriptor.path)[: max(0, int(max_chars))],
        "path": descriptor.path,
    }


def resolve_skill_layers(
    skill_name: str,
    task_type: str = "",
    has_failures: bool = False,
) -> list[str]:
    del skill_name, task_type, has_failures
    return []


def resolve_skill(
    skill_name: str = "",
    category: str = "",
    subject: str = "",
) -> dict[str, Any]:
    descriptor = _domain_descriptor(skill_name)
    normalized_category = normalize_competition_category(category)
    if descriptor is None and normalized_category:
        descriptor = next(
            (item for item in _domain_descriptors() if item.category_dir == normalized_category),
            None,
        )
    if descriptor is None and subject:
        subject_category = competition_category_for_subject(subject)
        descriptor = next(
            (item for item in _domain_descriptors() if item.category_dir == subject_category),
            None,
        )
    if descriptor is None:
        descriptor = _domain_descriptor("advanced-mathematics-topics")
    if descriptor is None:
        raise KeyError("新数学能力库缺少非基础及进阶课程总卡")
    return {
        "skill": descriptor.name,
        "name": descriptor.name,
        "description": descriptor.description,
        "path": descriptor.path,
    }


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
    del top_k, selection_top_k, retrieval_top_k
    text = _routing_text(problem, parsed)
    domains = _domain_candidates(subject_hint, category_hint)
    chosen_domain, domain_method, domain_reason, confidence = _choose(
        router_llm,
        text=text,
        candidates=domains,
        response_key="skill_name",
        use_llm=use_llm,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    if not chosen_domain:
        return SkillRouteDecision(
            skill_name="",
            candidates=[item["name"] for item in domains],
            confidence=0.0,
            method=domain_method,
            reason=domain_reason,
            subject=subject_hint or "general",
            subfield="general",
            reference_files=[],
            topic_candidates=[],
            retrieval_candidates=[item["name"] for item in domains],
            derived_skill_candidates=[],
            routing_trace=[],
        )
    domain_descriptor = _domain_descriptor(chosen_domain["name"])
    if domain_descriptor is None:
        raise KeyError(f"领域 Skill 不存在：{chosen_domain['name']}")

    topics = _topic_candidates(domain_descriptor, subfield_hint)
    chosen_topic, topic_method, topic_reason, _ = _choose(
        router_llm,
        text=text,
        candidates=topics,
        response_key="topic_name",
        use_llm=use_llm,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    topic_name = str(chosen_topic.get("name") or "")
    methods = _method_candidates(topic_name)
    chosen_method, method_method, method_reason, _ = _choose(
        router_llm,
        text=text,
        candidates=methods,
        response_key="derived_skill_name",
        use_llm=use_llm,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    method_name = str(chosen_method.get("name") or "")
    subject = route_subject_for_category(domain_descriptor.category_dir)
    combined_method = (
        "llm_semantic"
        if "llm_semantic" in {domain_method, topic_method, method_method}
        else domain_method
    )
    return SkillRouteDecision(
        skill_name=domain_descriptor.name,
        candidates=[item["name"] for item in domains],
        confidence=confidence,
        method=combined_method,
        reason=(
            f"领域：{domain_reason}；子领域：{topic_reason}；方法卡：{method_reason}"
        ),
        subject=subject,
        subfield=topic_name or "general",
        reference_files=[],
        topic_name=topic_name,
        topic_candidates=[item["name"] for item in topics],
        retrieval_candidates=[item["name"] for item in domains],
        derived_skill=method_name,
        derived_skill_candidates=[item["name"] for item in methods],
        derived_routing_method=method_method,
        derived_routing_reason=method_reason,
        routing_trace=[
            {
                "level": "domain",
                "retrieved": [item["name"] for item in domains],
                "selected": domain_descriptor.name,
                "method": domain_method,
            },
            {
                "level": "subfield",
                "parent": domain_descriptor.name,
                "retrieved": [item["name"] for item in topics],
                "selected": topic_name,
                "method": topic_method,
            },
            {
                "level": "method",
                "parent": topic_name,
                "retrieved": [item["name"] for item in methods],
                "selected": method_name,
                "method": method_method,
            },
        ],
    )


def apply_skill_route(route: RouteDecision, decision: SkillRouteDecision) -> RouteDecision:
    route.subject = decision.subject or route.subject
    route.subfield = decision.subfield or route.subfield
    route.skill_name = decision.skill_name
    route.reference_files = list(decision.reference_files or [])
    route.skill_confidence = decision.confidence
    route.skill_review_required = decision.method in {
        "semantic_unavailable",
    }
    route.skill_candidates = list(decision.candidates)
    route.skill_routing_method = decision.method
    route.skill_routing_reason = decision.reason
    route.skill_topic = decision.topic_name
    route.skill_topic_candidates = list(decision.topic_candidates or [])
    route.skill_retrieval_candidates = list(decision.retrieval_candidates or [])
    route.derived_skill = decision.derived_skill
    route.derived_skill_candidates = list(decision.derived_skill_candidates or [])
    route.derived_routing_method = decision.derived_routing_method
    route.derived_routing_reason = decision.derived_routing_reason
    route.skill_routing_trace = list(decision.routing_trace or [])
    return route


def _domain_candidates(subject: str, category: str) -> list[dict[str, Any]]:
    explicit = ""
    normalized_category = normalize_competition_category(category)
    if normalized_category:
        explicit = str(resolve_skill(category=normalized_category).get("skill") or "")
    elif subject and str(subject).lower() not in {"general", "unknown"}:
        explicit = str(resolve_skill(subject=subject).get("skill") or "")
    return [
        {
            "name": item.name,
            "description": item.description,
            "when_to_use": item.when_to_use,
            "when_not_to_use": item.when_not_to_use,
            "domain": item.category_dir,
            "explicit": item.name == explicit,
        }
        for item in _domain_descriptors()
    ]


def _topic_candidates(
    domain: SkillDescriptor,
    subfield_hint: str,
) -> list[dict[str, Any]]:
    hint = re.sub(r"[\s_-]+", "", str(subfield_hint or "")).casefold()
    result: list[dict[str, Any]] = []
    for item in _subfield_descriptors(domain):
        folder = str((item.metadata or {}).get("subfield") or "")
        searchable = re.sub(r"[\s_-]+", "", f"{item.name}{folder}").casefold()
        result.append(
            {
                "name": item.name,
                "description": item.description,
                "when_to_use": item.when_to_use,
                "when_not_to_use": item.when_not_to_use,
                "subfield": folder,
                "explicit": bool(hint and hint not in {"general", "unknown"} and hint in searchable),
            }
        )
    return result


def _method_candidates(topic_name: str) -> list[dict[str, Any]]:
    return [
        {
            "name": item.name,
            "description": item.description,
            "when_to_use": item.when_to_use,
            "when_not_to_use": item.when_not_to_use,
            "title": str((item.metadata or {}).get("title") or ""),
            "explicit": False,
        }
        for item in discover_derived_skills(topic_name)
    ] if topic_name else []


def _choose(
    router_llm: Any,
    *,
    text: str,
    candidates: list[dict[str, Any]],
    response_key: str,
    use_llm: bool,
    max_tokens: int,
    temperature: float,
) -> tuple[dict[str, Any], str, str, float]:
    if not candidates:
        return {}, "none", "没有可用候选项", 0.0
    explicit = next((item for item in candidates if item.get("explicit")), None)
    if explicit is not None:
        return explicit, "explicit_metadata", "题目分类信息精确命中", 1.0
    if use_llm and router_llm is not None:
        selected = _llm_select(
            router_llm,
            text=text,
            candidates=candidates,
            response_key=response_key,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        if selected is not None:
            chosen = next(
                (item for item in candidates if item["name"] == selected["id"]),
                None,
            )
            if chosen is not None:
                return chosen, "llm_semantic", selected["reason"], selected["confidence"]
    return {}, "semantic_unavailable", "语义路由无有效结果，不猜测能力卡", 0.0


def _llm_select(
    router_llm: Any,
    *,
    text: str,
    candidates: list[dict[str, Any]],
    response_key: str,
    max_tokens: int,
    temperature: float,
) -> dict[str, Any] | None:
    payload = {
        "problem": text[:12000],
        "response_key": response_key,
        "candidates": [
            {
                response_key: item["name"],
                "description": str(item.get("description") or "")[:700],
                "when_to_use": str(item.get("when_to_use") or "")[:1000],
                "when_not_to_use": str(item.get("when_not_to_use") or "")[:700],
                "domain": item.get("domain", ""),
                "subfield": item.get("subfield", ""),
                "title": item.get("title", ""),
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
            "reason": str(data.get("reason") or "语义结构匹配")[:500],
        }
    except Exception:
        return None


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


def _routing_text(problem: str, parsed: ParsedProblem | None) -> str:
    values: list[Any] = [problem]
    if parsed is not None:
        values.extend(
            [
                parsed.subject,
                *parsed.subfield_candidates,
                parsed.problem,
                parsed.target,
                parsed.answer_type,
                *parsed.variables,
                *parsed.conditions,
            ]
        )
    return "\n".join(str(value).strip() for value in values if str(value).strip())


__all__ = [
    "CAPABILITY_ROOT",
    "DOMAIN_ROOT",
    "SKILLS_ROOT",
    "SKILL_ROUTER_SYSTEM_PROMPT",
    "SkillDescriptor",
    "SkillRouteDecision",
    "apply_skill_route",
    "discover_derived_skills",
    "discover_skill_children",
    "discover_skills",
    "load_derived_skill_context",
    "load_skill",
    "load_skill_context",
    "resolve_skill",
    "resolve_skill_layers",
    "route_skill",
]
