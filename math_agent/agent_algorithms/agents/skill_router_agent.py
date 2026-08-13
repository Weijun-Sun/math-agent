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

from math_agent.agent_algorithms.agents.extract_agent import normalize_competition_category
from math_agent.agent_algorithms.state import ParsedProblem, RouteDecision
from math_agent.agent_algorithms.agents.model_response import normalize_model_response


CAPABILITY_ROOT = Path(__file__).resolve().parents[2] / "math-agent-capabilities"
SKILLS_ROOT = CAPABILITY_ROOT / "skills"
DOMAIN_ROOT = SKILLS_ROOT / "domains"
ROOT_SKILL_INDEX = SKILLS_ROOT / "SKILL.md"

HIGH_CONFIDENCE_THRESHOLD = 0.75
LOW_CONFIDENCE_THRESHOLD = 0.45

# 本文件内部按职责分成五段：
# 1. 能力库目录扫描：只把 SKILL.md / references/*.md 解析成轻量 SkillDescriptor。
# 2. 元数据召回：低置信或路径走错时，只用 name/description/识别信号做全库 Top-K。
# 3. 渐进路由：domain -> subfield -> method，每层只把当前层候选交给 LLM。
# 4. 路由结果组装：输出 SkillRouteDecision.selected_skills，而不是在路由阶段加载全文。
# 5. 内容加载：求解器命中某个 Skill 后，再调用 load_skill_context/load_derived_skill_context。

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
你是数学能力卡的渐进式窄路由器。
每一轮你只会看到“当前这一层的检索文件”和“这一层允许选择的候选 ID”。
你只能从候选 ID 中选择，不能发明新 ID，不能跳层，不能选择工具、工作流或 Agent。
必须根据题目的目标、对象、条件、证明/计算任务类型来判断，而不是只匹配表面关键词。
如果当前层要求单选，就只返回一个候选；如果当前层要求多选，就返回不超过要求数量的候选列表。
只返回严格 JSON。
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
    skill_label: str = ""
    subject: str = "general"
    subfield: str = "general"
    topic_name: str = ""
    topic_label: str = ""
    derived_skill: str = ""
    derived_skill_label: str = ""
    selected_skills: list[str] | None = None
    selected_skill_labels: list[str] | None = None
    confidence: float = 0.0
    reason: str = ""
    candidates: list[dict[str, Any]] | None = None
    route_trace: list[dict[str, Any]] | None = None
    excluded_skills: list[dict[str, Any]] | None = None


@dataclass(frozen=True)
class RankedSelection:
    skill_id: str
    confidence: float
    reason: str = ""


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


def _descriptor_id(descriptor: SkillDescriptor) -> str:
    return str(descriptor.name or "").strip().lower()


def _parent_id(descriptor: SkillDescriptor) -> str:
    metadata = descriptor.metadata or {}
    if descriptor.layer == "subfield":
        return str(metadata.get("domain") or "").strip().lower()
    if descriptor.layer == "method":
        return str(metadata.get("parent") or "").strip().lower()
    return ""


def _descriptor_label(descriptor: SkillDescriptor | None) -> str:
    if descriptor is None:
        return ""
    metadata = descriptor.metadata or {}
    return str(
        metadata.get("title")
        or metadata.get("subfield")
        or metadata.get("domain")
        or descriptor.category_dir
        or descriptor.name
    ).strip()


def _descriptor_payload(
    descriptor: SkillDescriptor,
    *,
    hinted: bool = False,
) -> dict[str, Any]:
    metadata = descriptor.metadata or {}
    return {
        "id": _descriptor_id(descriptor),
        "label": _descriptor_label(descriptor),
        "description": str(descriptor.description or "")[:900],
        "layer": descriptor.layer,
        "parent": _parent_id(descriptor),
        "hinted": bool(hinted),
    }


def _all_skill_descriptors(include_domains: bool = True) -> list[SkillDescriptor]:
    result: list[SkillDescriptor] = []
    for domain in _domain_descriptors():
        if include_domains:
            result.append(domain)
        for subfield in _subfield_descriptors(domain):
            result.append(subfield)
            result.extend(_method_descriptors(subfield))
    return result


def _exclusion_ids(excluded: Iterable[Any] | None) -> set[str]:
    result: set[str] = set()
    for item in excluded or []:
        if isinstance(item, dict):
            value = item.get("skill_id") or item.get("id") or item.get("skill_name")
        else:
            value = item
        text = str(value or "").strip().lower()
        if text:
            result.add(text)
    return result


def _excluded_records(excluded: Iterable[Any] | None) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for item in excluded or []:
        if isinstance(item, dict):
            skill_id = str(item.get("skill_id") or item.get("id") or item.get("skill_name") or "").strip().lower()
            reason = str(item.get("reason") or item.get("exclude_reason") or "").strip()
        else:
            skill_id = str(item or "").strip().lower()
            reason = ""
        if skill_id:
            records.append({"skill_id": skill_id, "reason": reason})
    return records


def _filter_excluded(
    descriptors: Iterable[SkillDescriptor],
    excluded_ids: set[str],
) -> list[SkillDescriptor]:
    return [
        descriptor
        for descriptor in descriptors
        if _descriptor_id(descriptor) not in excluded_ids
    ]


def _keyword_score(text: str, descriptor: SkillDescriptor) -> float:
    haystack = " ".join(
        [
            descriptor.name,
            descriptor.category_dir,
            descriptor.description,
            descriptor.when_to_use,
            str((descriptor.metadata or {}).get("title") or ""),
            str((descriptor.metadata or {}).get("subfield") or ""),
        ]
    ).casefold()
    signals = _search_signals(text)
    if not signals:
        return 0.0
    score = 0.0
    seen: set[str] = set()
    for signal in signals:
        if signal in seen:
            continue
        seen.add(signal)
        if signal in haystack:
            score += min(4.0, 0.4 + len(signal) / 6.0)
    score += _domain_prior_score(signals, descriptor)
    return score


def _domain_prior_score(signals: list[str], descriptor: SkillDescriptor) -> float:
    domain = str(descriptor.category_dir or (descriptor.metadata or {}).get("domain_dir") or "").strip()
    text = " ".join(signals)
    if domain == "高等代数" and any(
        token in text
        for token in (
            "矩阵", "matrix", "特征", "eigen", "行列式", "determinant",
            "jordan", "二次型", "svd", "cholesky", "qr", "矩阵指数", "矩阵函数",
        )
    ):
        return 8.0
    if domain == "数学分析" and any(token in text for token in ("极限", "导数", "积分", "级数", "连续")):
        return 8.0
    if domain == "复分析" and any(token in text for token in ("复数", "留数", "全纯", "解析", "cauchy")):
        return 8.0
    if domain == "概率论" and any(token in text for token in ("概率", "期望", "方差", "分布", "随机变量")):
        return 8.0
    if domain == "离散数学" and any(token in text for token in ("组合", "图论", "生成函数", "递推", "同余", "整除")):
        return 8.0
    if domain == "偏微分方程" and any(token in text for token in ("偏微分", "pde", "热方程", "波动方程", "laplace", "poisson")):
        return 8.0
    if domain == "常微分方程" and any(token in text for token in ("常微分", "ode", "微分方程", "初值问题")):
        return 8.0
    return 0.0


def _search_signals(text: str) -> list[str]:
    raw = str(text or "").casefold()
    tokens = [
        token
        for token in re.split(r"[\s,，。；;:：()（）\[\]{}<>《》/\\|]+", raw)
        if token
    ]
    signals: list[str] = []
    for token in tokens:
        if len(token) >= 2 and token not in signals:
            signals.append(token)
        if len(token) >= 3 and re.search(r"[\u4e00-\u9fff]", token):
            for index in range(len(token) - 1):
                gram = token[index : index + 2]
                if gram not in signals:
                    signals.append(gram)
        if len(token) >= 4 and token.isascii():
            for index in range(len(token) - 1):
                gram = token[index : index + 2]
                if gram not in signals:
                    signals.append(gram)
    return signals


def _metadata_recall(
    text: str,
    *,
    top_k: int,
    excluded_ids: set[str],
) -> list[SkillDescriptor]:
    descriptors = _filter_excluded(_all_skill_descriptors(include_domains=True), excluded_ids)
    ranked = sorted(
        descriptors,
        key=lambda item: (
            _keyword_score(text, item),
            1 if item.layer == "method" else 0,
            _descriptor_id(item),
        ),
        reverse=True,
    )
    selected = [item for item in ranked if _keyword_score(text, item) > 0]
    result: list[SkillDescriptor] = []
    seen: set[str] = set()
    for descriptor in (selected or ranked)[: max(1, int(top_k))]:
        for item in [descriptor, *_descriptor_ancestors(descriptor)]:
            item_id = _descriptor_id(item)
            if item_id and item_id not in excluded_ids and item_id not in seen:
                seen.add(item_id)
                result.append(item)
    return result


def _descriptor_ancestors(descriptor: SkillDescriptor) -> list[SkillDescriptor]:
    if descriptor.layer == "domain":
        return []
    if descriptor.layer == "subfield":
        domain = _domain_descriptor(str((descriptor.metadata or {}).get("domain") or ""))
        return [domain] if domain is not None else []
    parent = _subfield_descriptor(str((descriptor.metadata or {}).get("parent") or ""))
    if parent is None:
        return []
    domain = _domain_descriptor(str((parent.metadata or {}).get("domain") or ""))
    return [item for item in (parent, domain) if item is not None]


def _coerce_confidence(value: Any, default: float = 0.5) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return default


def _selection_limit_for_confidence(confidence: float) -> int:
    if confidence >= HIGH_CONFIDENCE_THRESHOLD:
        return 1
    if confidence >= LOW_CONFIDENCE_THRESHOLD:
        return 2
    return 0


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
    max_chars: int = 7000,
    layers: Iterable[str] | None = None,
    layer_max_chars: int = 1400,
) -> dict[str, Any]:
    del layers, layer_max_chars
    loaded = load_skill(skill_name, max_chars=max_chars)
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
    excluded_skills: Iterable[Any] | None = None,
    max_tokens: int = 512,
    temperature: float = 0.0,
) -> SkillRouteDecision:
    """路由题目到可执行的 Skill 列表。

    输出的是 ``SkillRouteDecision``：
    - ``skill_name``：命中的一级领域 Skill。
    - ``topic_name/subfield``：命中的子领域 Skill。
    - ``selected_skills``：最终可加载的方法 Skill ID，按相关性排序。
    - ``candidates``：本轮各层保留下来的候选，供上层观察和调试。
    - ``route_trace``：domain/subfield/method/global 每一次选择的轨迹。
    - ``excluded_skills``：求解器回退时传入的排除记录，会在本轮路由中被过滤。

    本函数只读取轻量元数据做判断，不一次性加载所有 ``SKILL.md`` 正文。
    命中后由调用方通过 ``load_skill_context`` 或 ``load_derived_skill_context`` 加载全文。
    """
    del top_k
    text = _routing_text(problem, parsed)
    excluded_records = _excluded_records(excluded_skills)
    excluded_ids = _exclusion_ids(excluded_records)
    route_trace: list[dict[str, Any]] = []
    retrieval_limit = int(retrieval_top_k or 10)
    selection_limit = max(1, int(selection_top_k or 1))

    domain_choices = _progressive_route_domain_choices(
        router_llm=router_llm,
        text=text,
        subject_hint=subject_hint,
        category_hint=category_hint,
        use_llm=use_llm,
        max_tokens=max_tokens,
        temperature=temperature,
        excluded_ids=excluded_ids,
        selection_top_k=selection_limit,
    )
    if not domain_choices:
        return SkillRouteDecision(
            skill_name="",
            subject=subject_hint or "general",
            subfield="general",
            selected_skills=[],
            route_trace=route_trace,
            excluded_skills=excluded_records,
        )
    route_trace.extend(choice["trace"] for choice in domain_choices)

    primary_domain_choice = domain_choices[0]
    if _requires_global_rerank(domain_choices):
        return _global_rerank_route(
            router_llm=router_llm,
            text=text,
            subject_hint=subject_hint,
            excluded_records=excluded_records,
            excluded_ids=excluded_ids,
            use_llm=use_llm,
            retrieval_top_k=retrieval_limit,
            selection_top_k=selection_limit,
            max_tokens=max_tokens,
            temperature=temperature,
            route_trace=route_trace,
        )

    topic_choices = _progressive_route_subfield_choices(
        router_llm,
        text=text,
        domain=primary_domain_choice["descriptor"],
        subfield_hint=subfield_hint,
        use_llm=use_llm,
        max_tokens=max_tokens,
        temperature=temperature,
        excluded_ids=excluded_ids,
        selection_top_k=selection_limit,
    )
    route_trace.extend(choice["trace"] for choice in topic_choices)
    if not topic_choices:
        domain_descriptor = primary_domain_choice["descriptor"]
        subject = route_subject_for_category(domain_descriptor.category_dir)
        return SkillRouteDecision(
            skill_name=domain_descriptor.name,
            subject=subject,
            subfield="general",
            selected_skills=[],
            confidence=float(primary_domain_choice["confidence"]),
            reason=str(primary_domain_choice["reason"]),
            candidates=_choice_records(domain_choices),
            route_trace=route_trace,
            excluded_skills=excluded_records,
        )

    primary_topic_choice = topic_choices[0]
    if _requires_global_rerank(topic_choices):
        return _global_rerank_route(
            router_llm=router_llm,
            text=text,
            subject_hint=subject_hint,
            excluded_records=excluded_records,
            excluded_ids=excluded_ids,
            use_llm=use_llm,
            retrieval_top_k=retrieval_limit,
            selection_top_k=selection_limit,
            max_tokens=max_tokens,
            temperature=temperature,
            route_trace=route_trace,
        )

    method_choices = _progressive_route_methods_choices(
        router_llm,
        text=text,
        topic=primary_topic_choice["descriptor"],
        use_llm=use_llm,
        max_tokens=max_tokens,
        temperature=temperature,
        excluded_ids=excluded_ids,
        limit=selection_limit,
    )
    route_trace.extend(choice["trace"] for choice in method_choices)
    if not method_choices:
        return _decision_from_descriptor_path(
            primary_domain_choice["descriptor"],
            primary_topic_choice["descriptor"],
            [],
            confidence=min(float(primary_domain_choice["confidence"]), float(primary_topic_choice["confidence"])),
            reason=str(primary_topic_choice["reason"] or primary_domain_choice["reason"]),
            candidates=[*_choice_records(domain_choices), *_choice_records(topic_choices)],
            route_trace=route_trace,
            excluded_records=excluded_records,
            selection_top_k=selection_limit,
        )

    if _requires_global_rerank(method_choices):
        global_decision = _global_rerank_route(
            router_llm=router_llm,
            text=text,
            subject_hint=subject_hint,
            excluded_records=excluded_records,
            excluded_ids=excluded_ids,
            use_llm=use_llm,
            retrieval_top_k=retrieval_limit,
            selection_top_k=selection_limit,
            max_tokens=max_tokens,
            temperature=temperature,
            route_trace=route_trace,
        )
        if global_decision.selected_skills:
            return global_decision

    best_topic = primary_topic_choice["descriptor"]
    best_domain = primary_domain_choice["descriptor"]
    selected_methods = [choice["descriptor"] for choice in method_choices[:selection_limit]]
    confidence = min(
        float(primary_domain_choice["confidence"]),
        float(primary_topic_choice["confidence"]),
        float(method_choices[0]["confidence"]),
    )
    return _decision_from_descriptor_path(
        best_domain,
        best_topic,
        selected_methods,
        confidence=confidence,
        reason=str(method_choices[0]["reason"] or primary_topic_choice["reason"] or primary_domain_choice["reason"]),
        candidates=[
            *_choice_records(domain_choices),
            *_choice_records(topic_choices),
            *_choice_records(method_choices),
        ],
        route_trace=route_trace,
        excluded_records=excluded_records,
        selection_top_k=selection_limit,
    )


def apply_skill_route(route: RouteDecision, decision: SkillRouteDecision) -> RouteDecision:
    route.subject = decision.subject or route.subject
    route.subfield = decision.subfield or route.subfield
    route.skill_topic = decision.topic_name
    route.derived_skill = decision.derived_skill
    route.methods = list(decision.selected_skills or [])
    return route


def _root_index_body() -> str:
    if not ROOT_SKILL_INDEX.is_file():
        raise FileNotFoundError(f"数学能力库总索引不存在：{ROOT_SKILL_INDEX}")
    _, body = _frontmatter(ROOT_SKILL_INDEX)
    return body


def _progressive_route_domain_choices(
    *,
    router_llm: Any,
    text: str,
    subject_hint: str,
    category_hint: str,
    use_llm: bool,
    max_tokens: int,
    temperature: float,
    excluded_ids: set[str],
    selection_top_k: int,
) -> list[dict[str, Any]]:
    descriptors = _filter_excluded(_domain_descriptors(), excluded_ids)
    if not descriptors:
        return []
    normalized_category = normalize_competition_category(category_hint)
    hinted_domain = None
    if normalized_category:
        hinted_domain = next(
            (item for item in descriptors if item.category_dir == normalized_category),
            None,
        )
    if hinted_domain is None and subject_hint and str(subject_hint).lower() not in {"", "general", "unknown"}:
        subject_category = competition_category_for_subject(subject_hint)
        hinted_domain = next(
            (item for item in descriptors if item.category_dir == subject_category),
            None,
        )
    if not use_llm or router_llm is None:
        chosen = hinted_domain or max(descriptors, key=lambda item: _keyword_score(text, item))
        return [_route_choice(chosen, "domain", 0.72 if chosen is hinted_domain else 0.55, "metadata_or_keyword_route")]
    selections = _llm_rank_layer(
        router_llm=router_llm,
        text=text,
        layer_name="domain",
        layer_body=_root_index_body(),
        candidates=[
            _descriptor_payload(
                item,
                hinted=bool(hinted_domain is not None and item.name == hinted_domain.name),
            )
            for item in descriptors
        ],
        response_key="skill_name",
        max_tokens=max_tokens,
        temperature=temperature,
        limit=max(2, int(selection_top_k)),
    )
    return _choices_from_selections(
        descriptors,
        selections,
        layer="domain",
        fallback=hinted_domain,
        text=text,
    )


def _progressive_route_subfield_choices(
    router_llm: Any,
    *,
    text: str,
    domain: SkillDescriptor,
    subfield_hint: str,
    use_llm: bool,
    max_tokens: int,
    temperature: float,
    excluded_ids: set[str],
    selection_top_k: int,
) -> list[dict[str, Any]]:
    descriptors = _filter_excluded(_subfield_descriptors(domain), excluded_ids)
    if not descriptors:
        return []
    hint = re.sub(r"[\s_-]+", "", str(subfield_hint or "")).casefold()
    hinted_topic = None
    if hint and hint not in {"general", "unknown"}:
        hinted_topic = next(
            (
                item
                for item in descriptors
                if hint in re.sub(
                    r"[\s_-]+",
                    "",
                    f"{item.name}{(item.metadata or {}).get('subfield', '')}{item.description}",
                ).casefold()
            ),
            None,
        )
    if not use_llm or router_llm is None:
        chosen = hinted_topic or max(descriptors, key=lambda item: _keyword_score(text, item))
        return [_route_choice(chosen, "subfield", 0.72 if chosen is hinted_topic else 0.55, "metadata_or_keyword_route")]
    _, body = _frontmatter(domain.path)
    selections = _llm_rank_layer(
        router_llm=router_llm,
        text=text,
        layer_name="subfield",
        layer_body=body,
        candidates=[
            _descriptor_payload(
                item,
                hinted=bool(hinted_topic is not None and item.name == hinted_topic.name),
            )
            for item in descriptors
        ],
        response_key="topic_name",
        max_tokens=max_tokens,
        temperature=temperature,
        limit=max(2, int(selection_top_k)),
    )
    return _choices_from_selections(
        descriptors,
        selections,
        layer="subfield",
        fallback=hinted_topic,
        text=text,
    )


def _progressive_route_methods_choices(
    router_llm: Any,
    *,
    text: str,
    topic: SkillDescriptor | None,
    use_llm: bool,
    max_tokens: int,
    temperature: float,
    excluded_ids: set[str],
    limit: int,
) -> list[dict[str, Any]]:
    if topic is None:
        return []
    descriptors = _filter_excluded(_method_descriptors(topic), excluded_ids)
    if not descriptors:
        return []
    if not use_llm or router_llm is None:
        ranked = sorted(descriptors, key=lambda item: (_keyword_score(text, item), _descriptor_id(item)), reverse=True)
        return [
            _route_choice(item, "method", 0.55 if index else 0.65, "keyword_route")
            for index, item in enumerate(ranked[: max(1, int(limit))])
        ]
    _, body = _frontmatter(topic.path)
    selections = _llm_rank_layer(
        router_llm=router_llm,
        text=text,
        layer_name="method",
        layer_body=body,
        candidates=[_descriptor_payload(item) for item in descriptors],
        response_key="derived_skill_names",
        max_tokens=max_tokens,
        temperature=temperature,
        limit=max(1, int(limit)),
    )
    return _choices_from_selections(
        descriptors,
        selections,
        layer="method",
        fallback=None,
        text=text,
        limit=max(1, int(limit)),
    )


def _route_choice(
    descriptor: SkillDescriptor,
    layer: str,
    confidence: float,
    reason: str,
) -> dict[str, Any]:
    return {
        "descriptor": descriptor,
        "confidence": _coerce_confidence(confidence),
        "reason": str(reason or "")[:500],
        "trace": {
            "layer": layer,
            "skill_id": _descriptor_id(descriptor),
            "confidence": _coerce_confidence(confidence),
            "reason": str(reason or "")[:500],
        },
    }


def _choices_from_selections(
    descriptors: list[SkillDescriptor],
    selections: list[RankedSelection],
    *,
    layer: str,
    fallback: SkillDescriptor | None,
    text: str,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    by_id = {_descriptor_id(item): item for item in descriptors}
    result: list[dict[str, Any]] = []
    for selection in selections:
        descriptor = by_id.get(selection.skill_id)
        if descriptor is None:
            continue
        result.append(_route_choice(descriptor, layer, selection.confidence, selection.reason))
    if not result:
        descriptor = fallback or max(descriptors, key=lambda item: _keyword_score(text, item))
        confidence = 0.42 if fallback is None else 0.55
        result.append(_route_choice(descriptor, layer, confidence, "router_unavailable_keyword_or_hint_fallback"))
    result = _dedupe_route_choices(result)
    result.sort(key=lambda item: float(item["confidence"]), reverse=True)
    keep = _selection_limit_for_confidence(float(result[0]["confidence"]))
    if keep <= 0:
        return result[:1]
    requested = max(1, int(limit)) if limit is not None else keep
    return result[: min(keep, requested, len(result))]


def _dedupe_route_choices(choices: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for choice in choices:
        descriptor = choice.get("descriptor")
        if not isinstance(descriptor, SkillDescriptor):
            continue
        skill_id = _descriptor_id(descriptor)
        if skill_id in seen:
            continue
        seen.add(skill_id)
        result.append(choice)
    result.sort(key=lambda item: float(item.get("confidence", 0.0)), reverse=True)
    return result


def _requires_global_rerank(choices: list[dict[str, Any]]) -> bool:
    if not choices:
        return True
    return float(choices[0].get("confidence", 0.0)) < LOW_CONFIDENCE_THRESHOLD


def _choice_records(choices: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for choice in choices:
        descriptor = choice.get("descriptor")
        if not isinstance(descriptor, SkillDescriptor):
            continue
        records.append(
            {
                "skill_id": _descriptor_id(descriptor),
                "skill_label": _descriptor_label(descriptor),
                "layer": descriptor.layer,
                "confidence": _coerce_confidence(choice.get("confidence"), 0.0),
                "reason": str(choice.get("reason") or "")[:500],
                "parent": _parent_id(descriptor),
            }
        )
    return records


def _decision_from_descriptor_path(
    domain: SkillDescriptor,
    topic: SkillDescriptor | None,
    methods: list[SkillDescriptor],
    *,
    confidence: float,
    reason: str,
    candidates: list[dict[str, Any]],
    route_trace: list[dict[str, Any]],
    excluded_records: list[dict[str, Any]],
    selection_top_k: int = 1,
) -> SkillRouteDecision:
    topic_name = _descriptor_id(topic) if topic is not None else ""
    limit = max(1, int(selection_top_k or 1))
    method_names = [_descriptor_id(item) for item in methods][:limit]
    method_labels = [_descriptor_label(item) for item in methods][:limit]
    method_name = method_names[0] if method_names else ""
    method_label = method_labels[0] if method_labels else ""
    subject = route_subject_for_category(domain.category_dir)
    return SkillRouteDecision(
        skill_name=_descriptor_id(domain),
        skill_label=_descriptor_label(domain),
        subject=subject,
        subfield=topic_name or "general",
        topic_name=topic_name,
        topic_label=_descriptor_label(topic),
        derived_skill=method_name,
        derived_skill_label=method_label,
        selected_skills=method_names,
        selected_skill_labels=method_labels,
        confidence=_coerce_confidence(confidence, 0.0),
        reason=str(reason or "")[:500],
        candidates=candidates,
        route_trace=route_trace,
        excluded_skills=excluded_records,
    )


def _global_rerank_route(
    *,
    router_llm: Any,
    text: str,
    subject_hint: str,
    excluded_records: list[dict[str, Any]],
    excluded_ids: set[str],
    use_llm: bool,
    retrieval_top_k: int,
    selection_top_k: int,
    max_tokens: int,
    temperature: float,
    route_trace: list[dict[str, Any]],
) -> SkillRouteDecision:
    recalled = _metadata_recall(text, top_k=retrieval_top_k, excluded_ids=excluded_ids)
    if not recalled:
        return SkillRouteDecision(
            skill_name="",
            subject=subject_hint or "general",
            subfield="general",
            selected_skills=[],
            route_trace=route_trace,
            excluded_skills=excluded_records,
        )
    if use_llm and router_llm is not None:
        selections = _llm_rank_layer(
            router_llm=router_llm,
            text=text,
            layer_name="global_skill_rerank",
            layer_body="全库轻量元数据召回结果。请只根据候选 name/description 判断最相关 Skill。",
            candidates=[_descriptor_payload(item) for item in recalled],
            response_key="skill_id",
            max_tokens=max_tokens,
            temperature=temperature,
            limit=max(1, int(selection_top_k or 1)),
        )
        choices = _choices_from_selections(
            recalled,
            selections,
            layer="global",
            fallback=None,
            text=text,
            limit=max(1, int(selection_top_k or 1)),
        )
    else:
        choices = [
            _route_choice(item, "global", 0.5 + max(0.0, min(0.3, _keyword_score(text, item) / 10.0)), "metadata_recall")
            for item in recalled[: max(1, int(selection_top_k or 1))]
        ]
    choices = _dedupe_route_choices(choices)
    route_trace.extend(choice["trace"] for choice in choices)
    best = choices[0]["descriptor"]
    domain, topic, methods = _path_for_descriptor(best, choices)
    if best.layer == "method":
        best_topic = topic or _subfield_descriptor(_parent_id(best))
        best_domain = domain
        return _decision_from_descriptor_path(
            best_domain,
            best_topic,
            [best, *[item for item in methods if item.name != best.name]],
            confidence=float(choices[0]["confidence"]),
            reason=str(choices[0]["reason"] or "global_metadata_rerank"),
            candidates=_choice_records(choices),
            route_trace=route_trace,
            excluded_records=excluded_records,
            selection_top_k=selection_top_k,
        )
    return _decision_from_descriptor_path(
        domain,
        topic,
        methods,
        confidence=float(choices[0]["confidence"]),
        reason=str(choices[0]["reason"] or "global_metadata_rerank"),
        candidates=_choice_records(choices),
        route_trace=route_trace,
        excluded_records=excluded_records,
        selection_top_k=selection_top_k,
    )


def _path_for_descriptor(
    descriptor: SkillDescriptor,
    choices: list[dict[str, Any]] | None = None,
) -> tuple[SkillDescriptor, SkillDescriptor | None, list[SkillDescriptor]]:
    if descriptor.layer == "domain":
        return descriptor, None, []
    if descriptor.layer == "subfield":
        domain = _domain_descriptor(str((descriptor.metadata or {}).get("domain") or ""))
        if domain is None:
            domain = _domain_descriptors()[0]
        methods = [
            choice["descriptor"]
            for choice in choices or []
            if isinstance(choice.get("descriptor"), SkillDescriptor)
            and choice["descriptor"].layer == "method"
            and _parent_id(choice["descriptor"]) == _descriptor_id(descriptor)
        ][:3]
        return domain, descriptor, methods
    parent = _subfield_descriptor(str((descriptor.metadata or {}).get("parent") or ""))
    if parent is None:
        domain = _domain_descriptors()[0]
        return domain, None, [descriptor]
    domain = _domain_descriptor(str((parent.metadata or {}).get("domain") or ""))
    if domain is None:
        domain = _domain_descriptors()[0]
    sibling_methods = [
        choice["descriptor"]
        for choice in choices or []
        if isinstance(choice.get("descriptor"), SkillDescriptor)
        and choice["descriptor"].layer == "method"
        and _parent_id(choice["descriptor"]) == _descriptor_id(parent)
    ]
    methods = [descriptor, *[item for item in sibling_methods if item.name != descriptor.name]][:3]
    return domain, parent, methods


def _llm_rank_layer(
    *,
    router_llm: Any,
    text: str,
    layer_name: str,
    layer_body: str,
    candidates: list[dict[str, Any]],
    response_key: str,
    max_tokens: int,
    temperature: float,
    limit: int,
) -> list[RankedSelection]:
    payload = {
        "problem": text[:12000],
        "layer": layer_name,
        "instruction": (
            f"请只根据当前层候选项判断语义相关性，按相关性返回 1 到 {max(1, int(limit))} 个 skill_id。"
            "每个结果必须包含 skill_id、confidence 和 reason。"
            "只能选择候选 ID，不要发明 ID；只返回严格 JSON，例如："
            + json.dumps(
                {
                    "selections": [
                        {"skill_id": "candidate_id", "confidence": 0.82, "reason": "简短依据"}
                    ]
                },
                ensure_ascii=False,
            )
            + f"。兼容字段 {response_key} 也可以返回，但优先使用 selections。"
        ),
        "current_layer_skill": layer_body[:12000],
        "candidates": candidates,
    }
    try:
        response = _call_router_llm(
            router_llm,
            json.dumps(payload, ensure_ascii=False),
            temperature=float(temperature),
            max_tokens=max(192, int(max_tokens)),
        )
        if bool(getattr(response, "was_truncated", False)):
            return []
        data = _parse_json_object(str(getattr(response, "content", "") or ""))
        if not isinstance(data, dict):
            return []
        return _parse_ranked_selections(
            data,
            response_key=response_key,
            allowed_ids={str(item["id"]).strip().lower() for item in candidates},
            limit=limit,
        )
    except Exception:
        return []


def _call_router_llm(
    router_llm: Any,
    user_content: str,
    *,
    temperature: float,
    max_tokens: int,
) -> Any:
    chat = getattr(router_llm, "chat", None)
    if callable(chat):
        return normalize_model_response(
            chat(
                messages=[
                    {"role": "system", "content": SKILL_ROUTER_SYSTEM_PROMPT},
                    {"role": "user", "content": user_content},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                thinking_mode=False,
            )
        )
    return router_llm(
        user_content,
        conversation_messages=None,
        temperature=temperature,
        max_tokens=max_tokens,
        thinking_mode=False,
    )


def _parse_ranked_selections(
    data: dict[str, Any],
    *,
    response_key: str,
    allowed_ids: set[str],
    limit: int,
) -> list[RankedSelection]:
    raw = data.get("selections")
    selections: list[RankedSelection] = []
    if isinstance(raw, list):
        for index, item in enumerate(raw):
            if not isinstance(item, dict):
                continue
            skill_id = str(item.get("skill_id") or item.get("id") or item.get(response_key) or "").strip().lower()
            if skill_id not in allowed_ids or any(prev.skill_id == skill_id for prev in selections):
                continue
            selections.append(
                RankedSelection(
                    skill_id=skill_id,
                    confidence=_coerce_confidence(item.get("confidence"), 0.5),
                    reason=str(item.get("reason") or "语义相关")[:500],
                )
            )
    else:
        raw_ids = data.get(response_key)
        if isinstance(raw_ids, list):
            for index, item in enumerate(raw_ids):
                skill_id = str(item or "").strip().lower()
                if skill_id in allowed_ids and not any(prev.skill_id == skill_id for prev in selections):
                    selections.append(
                        RankedSelection(
                            skill_id=skill_id,
                            confidence=max(0.1, 0.7 - index * 0.1),
                            reason=str(data.get("reason") or "语义相关")[:500],
                        )
                    )
        else:
            skill_id = str(raw_ids or "").strip().lower()
            if skill_id in allowed_ids:
                selections.append(
                    RankedSelection(
                        skill_id=skill_id,
                        confidence=_coerce_confidence(data.get("confidence"), 0.5),
                        reason=str(data.get("reason") or "语义相关")[:500],
                    )
                )
    return sorted(selections, key=lambda item: item.confidence, reverse=True)[: max(1, int(limit))]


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
