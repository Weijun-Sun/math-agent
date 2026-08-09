"""Lazy loader for the project-owned mathematics skill tree."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any, Iterable


SKILLS_ROOT = Path(__file__).resolve().parent
CARD_ROOT = SKILLS_ROOT / "cards"
# Cross-problem method packs are archived inside the existing cards tree, but
# remain a separate routing layer rather than additional top-level categories.
DERIVED_ROOT = CARD_ROOT / "derived"
TREE_PATH = SKILLS_ROOT / "skill_tree.json"


@dataclass(frozen=True)
class SkillDescriptor:
    name: str
    description: str
    path: Path
    category_dir: str
    layer: str = "category"
    when_to_use: str = ""
    when_not_to_use: str = ""
    user_invocable: bool = True
    model_invocable: bool = True
    metadata: dict[str, Any] | None = None


def _frontmatter(path: Path) -> tuple[dict[str, Any], str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        raise ValueError(f"{path}: missing frontmatter")
    parts = text.split("---", 2)
    if len(parts) != 3:
        raise ValueError(f"{path}: malformed frontmatter")
    metadata: dict[str, Any] = {}
    for line in parts[1].splitlines():
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line.strip())
        if match:
            key, value = match.group(1), match.group(2).strip().strip('"')
            if value.lower() in {"true", "yes", "on", "1"}:
                metadata[key] = True
            elif value.lower() in {"false", "no", "off", "0"}:
                metadata[key] = False
            else:
                metadata[key] = value
    if not metadata.get("name") or not metadata.get("description"):
        raise ValueError(f"{path}: name and description are required")
    return metadata, parts[2].lstrip()


def _frontmatter_metadata(path: Path) -> dict[str, Any]:
    """Read only frontmatter during discovery; the Skill body stays lazy."""

    metadata: dict[str, Any] = {}
    with path.open("r", encoding="utf-8") as stream:
        if stream.readline().strip() != "---":
            raise ValueError(f"{path}: missing frontmatter")
        for line in stream:
            if line.strip() == "---":
                break
            match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line.strip())
            if not match:
                continue
            key, value = match.group(1), match.group(2).strip().strip('"')
            if value.lower() in {"true", "yes", "on", "1"}:
                metadata[key] = True
            elif value.lower() in {"false", "no", "off", "0"}:
                metadata[key] = False
            else:
                metadata[key] = value
    if not metadata.get("name") or not metadata.get("description"):
        raise ValueError(f"{path}: name and description are required")
    return metadata


def _read_card(category: Path) -> dict[str, Any]:
    try:
        value = json.loads((category / "skill.json").read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _tree_payload() -> dict[str, Any]:
    try:
        value = json.loads(TREE_PATH.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _tree_nodes() -> dict[str, dict[str, Any]]:
    return {
        str(node.get("id") or "").strip().lower(): node
        for node in (_tree_payload().get("nodes") or [])
        if isinstance(node, dict) and str(node.get("id") or "").strip()
    }


def _routing_metadata(skill_name: str, card: dict[str, Any]) -> dict[str, str]:
    node = _tree_nodes().get(str(skill_name or "").lower(), {})
    routing = node.get("routing") if isinstance(node, dict) else {}
    routing = routing if isinstance(routing, dict) else {}
    return {
        "when_to_use": str(
            routing.get("when_to_use")
            or card.get("when_to_use")
            or "Use when the problem's dominant mathematical structure matches this category."
        ).strip(),
        "when_not_to_use": str(
            routing.get("when_not_to_use")
            or card.get("when_not_to_use")
            or "Do not use when another category more directly explains the target, objects, and constraints."
        ).strip(),
    }


def _canonical_name(category_dir: str) -> str:
    return category_dir.replace("_", "-").strip().lower()


def discover_skills(root: Path = CARD_ROOT) -> list[SkillDescriptor]:
    """Discover category metadata only; Skill bodies are never loaded here."""

    descriptors: list[SkillDescriptor] = []
    for category in sorted(root.iterdir()):
        skill_path = category / "SKILL.md"
        if not category.is_dir() or not skill_path.is_file():
            continue
        metadata = _frontmatter_metadata(skill_path)
        card = _read_card(category)
        routing = _routing_metadata(_canonical_name(category.name), card)
        descriptors.append(
            SkillDescriptor(
                name=_canonical_name(category.name),
                description=str(card.get("description") or metadata["description"]),
                path=skill_path,
                category_dir=category.name,
                when_to_use=routing["when_to_use"],
                when_not_to_use=routing["when_not_to_use"],
                user_invocable=bool(metadata.get("user-invocable", True)),
                model_invocable=not bool(metadata.get("disable-model-invocation", False)),
                metadata={"layer": "category", "card": card},
            )
        )
    return descriptors


def discover_skill_children(skill_name: str) -> list[SkillDescriptor]:
    """Return child topic cards without reading any child or parent body."""

    parent = next(
        (item for item in discover_skills() if item.name == str(skill_name or "").strip().lower()),
        None,
    )
    if parent is None:
        return []
    card = dict((parent.metadata or {}).get("card") or {})
    topic_entries = {
        str(item.get("topic") or "").strip(): item
        for item in card.get("topic_router") or []
        if isinstance(item, dict) and str(item.get("topic") or "").strip()
    }
    node = _tree_nodes().get(parent.name, {})
    configured_children = [
        str(item).strip()
        for item in node.get("children") or []
        if str(item).strip()
    ]
    topic_names = configured_children or list(topic_entries)
    siblings = [name for name in topic_names if name]
    result: list[SkillDescriptor] = []
    for topic in siblings:
        entry = topic_entries.get(topic, {})
        signals = str(entry.get("signals") or "").strip()
        methods = str(entry.get("primary_methods") or "").strip()
        when_to_use = (
            f"Use when the step contains signals such as {signals}."
            if signals
            else f"Use when the current step targets the {topic} topic."
        )
        sibling_text = ", ".join(name for name in siblings if name != topic)[:300]
        when_not_to_use = (
            f"Do not use when the dominant topic is another child of {parent.name}: {sibling_text}."
            if sibling_text
            else "Do not use when the current step does not match this topic's objects or target."
        )
        result.append(
            SkillDescriptor(
                name=topic.lower(),
                description=methods or f"Topic guidance for {topic} under {parent.name}.",
                path=parent.path,
                category_dir=parent.category_dir,
                layer="topic",
                when_to_use=when_to_use,
                when_not_to_use=when_not_to_use,
                user_invocable=False,
                model_invocable=True,
                metadata={
                    "layer": "topic",
                    "parent": parent.name,
                    "topic": topic,
                    "signals": signals,
                    "primary_methods": methods,
                    "required_conditions": str(entry.get("required_conditions") or ""),
                },
            )
        )
    return result


def discover_derived_skills(category: str = "") -> list[SkillDescriptor]:
    """Discover cross-category method Skills from derived Skill packs.

    This reads only each derived tree and SKILL.md frontmatter. Method bodies
    are loaded only after the route selects one.
    """

    descriptors: list[SkillDescriptor] = []
    allowed = _category_method_ids(category)
    if not DERIVED_ROOT.is_dir():
        return descriptors
    for pack in sorted(DERIVED_ROOT.iterdir()):
        tree_path = pack / "skill_tree.json"
        if not pack.is_dir() or not tree_path.is_file():
            continue
        try:
            payload = json.loads(tree_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            continue
        for node in payload.get("nodes") or []:
            if not isinstance(node, dict):
                continue
            skill_id = str(node.get("skill_id") or "").strip().lower()
            if not skill_id or (allowed is not None and skill_id not in allowed):
                continue
            skill_path = pack / skill_id / "SKILL.md"
            if not skill_path.is_file():
                continue
            try:
                metadata = _frontmatter_metadata(skill_path)
            except (OSError, ValueError, TypeError):
                continue
            routing = {
                key: node.get(key)
                for key in (
                    "recognition_signals",
                    "confusable_with",
                    "core_methods",
                    "method_selection_rules",
                    "code_opportunities",
                    "verification_methods",
                    "failure_patterns",
                    "supporting_references",
                    "category_affinity",
                )
                if node.get(key)
            }
            descriptors.append(
                SkillDescriptor(
                    name=skill_id,
                    description=str(metadata.get("description") or node.get("name") or skill_id),
                    path=skill_path,
                    category_dir=pack.name,
                    layer="derived",
                    when_to_use=str(node.get("when_to_use") or "").strip(),
                    when_not_to_use=str(node.get("when_not_to_use") or "").strip(),
                    user_invocable=False,
                    model_invocable=True,
                    metadata={
                        "layer": "derived",
                        "pack": pack.name,
                        "tree": routing,
                    },
                )
            )
    return descriptors


def _category_method_ids(category: str) -> set[str] | None:
    """Read the selected big class's method index without loading method bodies."""

    requested = _canonical_name(str(category or "").strip())
    if not requested:
        return None
    category_dir = next(
        (
            item
            for item in CARD_ROOT.iterdir()
            if item.is_dir() and _canonical_name(item.name) == requested
        ),
        None,
    )
    if category_dir is None:
        return None
    index_path = category_dir / "competition-skills" / "derived-methods" / "index.json"
    try:
        payload = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    values = payload.get("method_skills") if isinstance(payload, dict) else None
    if not isinstance(values, list):
        return None
    return {
        str(item).strip().lower()
        for item in values
        if str(item).strip()
    }


def load_derived_skill_context(
    skill_name: str,
    max_chars: int = 5000,
) -> dict[str, Any]:
    """Load one selected derived method Skill body lazily."""

    descriptor = next(
        (
            item
            for item in discover_derived_skills()
            if item.name == str(skill_name or "").strip().lower()
        ),
        None,
    )
    if descriptor is None:
        raise KeyError(f"Unknown derived skill: {skill_name}")
    metadata, body = _frontmatter(descriptor.path)
    return {
        "name": descriptor.name,
        "description": descriptor.description,
        "when_to_use": descriptor.when_to_use,
        "when_not_to_use": descriptor.when_not_to_use,
        "layer": descriptor.layer,
        "metadata": descriptor.metadata or {},
        "body": body[: max(0, int(max_chars))],
        "path": descriptor.path,
    }


def discover_skill_layers(skill_name: str) -> list[SkillDescriptor]:
    """Discover nested knowledge layers without loading their bodies."""

    parent = next(
        (item for item in discover_skills() if item.name == str(skill_name or "").strip().lower()),
        None,
    )
    if parent is None:
        return []
    layers: list[SkillDescriptor] = []
    for layer_name in ("competition-skills", "error-cases"):
        path = parent.path.parent / layer_name / "SKILL.md"
        if not path.is_file():
            continue
        metadata = _frontmatter_metadata(path)
        layers.append(
            SkillDescriptor(
                name=f"{parent.name}:{layer_name}",
                description=metadata["description"],
                path=path,
                category_dir=parent.category_dir,
                layer=layer_name,
                when_to_use=str(metadata.get("when_to_use") or ""),
                user_invocable=bool(metadata.get("user-invocable", False)),
                model_invocable=not bool(metadata.get("disable-model-invocation", False)),
                metadata={"layer": layer_name, "parent": parent.name},
            )
        )
    return layers


def _descriptor_map() -> dict[str, SkillDescriptor]:
    descriptors = discover_skills()
    result: dict[str, SkillDescriptor] = {}
    for descriptor in descriptors:
        result[descriptor.name] = descriptor
        result[f"solve-{descriptor.name}"] = descriptor
        for child in discover_skill_children(descriptor.name):
            result[child.name] = child
        for layer in discover_skill_layers(descriptor.name):
            result[layer.name] = layer
            result[layer.name.replace(":", "-")] = layer
    return result


def _find_descriptor(skill_name: str) -> SkillDescriptor | None:
    """Resolve category/topic layers first, then a selected method Skill."""

    requested = str(skill_name or "").strip().lower()
    descriptor = _descriptor_map().get(requested)
    if descriptor is not None:
        return descriptor
    return next(
        (item for item in discover_derived_skills() if item.name == requested),
        None,
    )


def load_skill(skill_name: str, max_chars: int | None = None) -> dict[str, Any]:
    descriptor = _find_descriptor(skill_name)
    if descriptor is None:
        raise KeyError(f"Unknown skill: {skill_name}")
    metadata, body = _frontmatter(descriptor.path)
    if max_chars is not None:
        body = body[: max(0, int(max_chars))]
    return {
        "name": descriptor.name,
        "description": metadata["description"],
        "when_to_use": descriptor.when_to_use,
        "when_not_to_use": descriptor.when_not_to_use,
        "layer": descriptor.layer,
        "user_invocable": descriptor.user_invocable,
        "model_invocable": descriptor.model_invocable,
        "metadata": descriptor.metadata or {},
        "body": body,
        "path": descriptor.path,
        "references": {},
    }


def load_skill_context(
    skill_name: str,
    references: Iterable[str] | None = None,
    max_chars: int = 7000,
    layers: Iterable[str] | None = None,
    layer_max_chars: int = 1400,
) -> dict[str, Any]:
    loaded = load_skill(skill_name, max_chars=max_chars)
    loaded["layers"] = []
    layer_map = {item.name: item for item in discover_skill_layers(loaded["name"])}
    layer_map.update({item.name.replace(":", "-"): item for item in layer_map.values()})
    for requested in layers or ():
        descriptor = layer_map.get(str(requested).strip().lower())
        if descriptor is None:
            continue
        metadata, body = _frontmatter(descriptor.path)
        loaded["layers"].append(
            {
                "name": descriptor.name,
                "layer": descriptor.layer,
                "description": metadata["description"],
                "when_to_use": descriptor.when_to_use,
                "when_not_to_use": descriptor.when_not_to_use,
                "body": body[: max(0, int(layer_max_chars))],
                "path": descriptor.path,
                "metadata": descriptor.metadata or {},
            }
        )
    if references:
        reference_root = Path(loaded["path"]).parent / "references"
        for name in references:
            relative = Path(str(name))
            candidate = (reference_root / relative).resolve()
            if reference_root.resolve() not in candidate.parents or not candidate.is_file():
                raise FileNotFoundError(f"Skill reference not found: {name}")
            loaded["references"][relative.as_posix()] = candidate.read_text(
                encoding="utf-8"
            )
    return loaded


def resolve_skill_layers(
    skill_name: str,
    task_type: str = "",
    has_failures: bool = False,
) -> list[str]:
    """Select nested layers deterministically while keeping bodies lazy."""

    available = {item.name for item in discover_skill_layers(skill_name)}
    selected: list[str] = []
    competition = f"{skill_name}:competition-skills"
    if task_type and competition in available:
        selected.append(competition)
    if has_failures:
        errors = f"{skill_name}:error-cases"
        if errors in available:
            selected.append(errors)
    return selected


def _category_skill(category: str) -> str:
    text = str(category or "").strip()
    if not text:
        return ""
    direct_aliases = {
        "离散数学": "discrete-mathematics",
        "绂绘暎鏁板": "discrete-mathematics",
        "统计推断": "statistical-inference",
        "缁熻鎺ㄦ柇": "statistical-inference",
        "随机过程": "stochastic-processes",
        "闅忔満杩囩▼": "stochastic-processes",
        "数学分析": "mathematical-analysis",
        "数值分析": "numerical-analysis",
        "拓扑学": "topology",
    }
    if text in direct_aliases:
        return direct_aliases[text]
    try:
        from math_agent.knowledge.taxonomy.competition_categories import CATEGORY_TO_SUBJECT

        subject = CATEGORY_TO_SUBJECT.get(text, "")
        subject_to_skill = {
            "discrete_math": "discrete-mathematics",
            "numerical_analysis": "numerical-analysis",
            "real_analysis": "measure-integration",
            "differential_geometry": "differential-geometry",
            "abstract_algebra": "abstract-algebra",
            "complex_analysis": "complex-analysis",
            "ordinary_differential_equations": "ordinary-differential-equations",
            "functional_analysis": "functional-analysis",
            "partial_differential_equations": "partial-differential-equations",
            "linear_algebra": "advanced-algebra",
            "operations_research": "operations-research",
            "calculus": "mathematical-analysis",
            "topology": "topology",
        }
        if subject in subject_to_skill:
            return subject_to_skill[subject]
        if subject == "probability_statistics":
            if text in {"统计推断", "缁熻鎺ㄦ柇"}:
                return "statistical-inference"
            if text in {"随机过程", "闅忔満杩囩▼"}:
                return "stochastic-processes"
            return "probability-theory"
    except Exception:
        pass
    return _canonical_name(text) if _canonical_name(text) in _CATEGORY_NAMES else ""


_CATEGORY_NAMES = tuple(
    category.name.replace("_", "-")
    for category in sorted(CARD_ROOT.iterdir())
    if category.is_dir() and (category / "SKILL.md").is_file()
)

_SUBJECT_ALIASES = {
    "calculus": "mathematical-analysis",
    "inequality": "mathematical-analysis",
    "real_analysis": "measure-integration",
    "discrete_math": "discrete-mathematics",
    "combinatorics": "discrete-mathematics",
    "number_theory": "discrete-mathematics",
    "probability_statistics": "probability-theory",
    "linear_algebra": "advanced-algebra",
    "geometry": "differential-geometry",
    "optimization": "operations-research",
}


def resolve_skill(
    skill_name: str = "",
    category: str = "",
    subject: str = "",
) -> dict[str, Any]:
    """Resolve one first-level category without loading its body."""

    descriptors = _descriptor_map()
    requested = str(skill_name or "").strip().lower()
    selected = requested if requested in descriptors else ""
    if not selected:
        selected = _category_skill(category)
    if not selected:
        selected = _SUBJECT_ALIASES.get(str(subject or "").strip().lower(), "")
    if not selected:
        selected = "advanced-mathematics-topics"
    if selected not in descriptors:
        selected = selected.removeprefix("solve-")
    descriptor = descriptors.get(selected)
    if descriptor is None:
        raise KeyError(f"Unknown skill: {selected}")
    return {
        "skill": descriptor.name,
        "name": descriptor.name,
        "description": descriptor.description,
        "path": descriptor.path,
    }


__all__ = [
    "CARD_ROOT",
    "DERIVED_ROOT",
    "SKILLS_ROOT",
    "TREE_PATH",
    "SkillDescriptor",
    "discover_skills",
    "discover_skill_children",
    "discover_derived_skills",
    "discover_skill_layers",
    "load_skill",
    "load_skill_context",
    "load_derived_skill_context",
    "resolve_skill",
    "resolve_skill_layers",
]
