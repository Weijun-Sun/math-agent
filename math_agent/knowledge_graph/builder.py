"""Build the offline capability graph from the project's existing registries."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from typing import Any

from math_agent.knowledge.taxonomy.router_taxonomy import SUBJECT_SPECS, SUBFIELD_SPECS
from math_agent.math_tools.tool_manifests import load_tool_manifests
from math_agent.rule_tools.rule_solvers import RULE_SOLVER_REGISTRY

from .graph import KnowledgeGraph


GOAL_TYPES: tuple[dict[str, Any], ...] = (
    {"id": "compute_number", "label": "compute number", "keywords": ["count", "number", "integer", "value", "how many", "数量", "个数"]},
    {"id": "compute_expression", "label": "compute expression", "keywords": ["expression", "simplify", "expand", "factor", "表达式", "化简", "因式分解"]},
    {"id": "solve_equation", "label": "solve equation", "keywords": ["equation", "solve", "root", "方程", "解方程", "根"]},
    {"id": "calculus_operation", "label": "calculus operation", "keywords": ["limit", "derivative", "integral", "series", "极限", "导数", "积分", "级数"]},
    {"id": "matrix_operation", "label": "matrix operation", "keywords": ["matrix", "determinant", "rank", "eigen", "矩阵", "行列式", "秩", "特征值"]},
    {"id": "graph_operation", "label": "graph operation", "keywords": ["graph", "vertex", "edge", "path", "tree", "图", "顶点", "边", "路径", "生成树"]},
    {"id": "probability_operation", "label": "probability operation", "keywords": ["probability", "expectation", "random", "distribution", "概率", "期望", "随机", "分布"]},
    {"id": "prove_statement", "label": "prove statement", "keywords": ["prove", "show that", "theorem", "证明", "命题", "定理"]},
    {"id": "classify_or_bound", "label": "classify or bound", "keywords": ["classify", "maximum", "minimum", "bound", "upper", "lower", "分类", "最大", "最小", "上界", "下界"]},
    {"id": "construct_object", "label": "construct object", "keywords": ["construct", "exist", "构造", "存在"]},
)


def build_project_graph(project_root: str | Path | None = None) -> KnowledgeGraph:
    root = Path(project_root) if project_root else Path(__file__).resolve().parents[2]
    graph = KnowledgeGraph()
    _add_taxonomy(graph)
    _add_goal_types(graph)
    _add_rule_solvers(graph)
    _add_tools(graph)
    _add_skill_documents(graph, root / "math_agent" / "knowledge" / "skills")
    _connect_goal_types_to_tools(graph)
    return graph


def _add_taxonomy(graph: KnowledgeGraph) -> None:
    for spec in SUBJECT_SPECS:
        subject_id = graph.add_node(
            f"subject:{spec.subject}",
            "subject",
            spec.subject,
            labels=list(spec.labels),
            keywords=list(spec.patterns),
        )
        for method in (*spec.methods, *spec.fallback):
            skill_id = graph.add_node(
                f"skill:{_slug(method)}",
                "skill",
                method,
                source="router_taxonomy",
                keywords=[method],
            )
            graph.add_edge(subject_id, "suggests_skill", skill_id, weight=1.0)
        for subfield in (item for item in SUBFIELD_SPECS if item.subject == spec.subject):
            _add_subfield(graph, subject_id, subfield)


def _add_subfield(graph: KnowledgeGraph, subject_id: str, spec: Any) -> None:
    subfield_id = graph.add_node(
        f"subfield:{spec.subfield}",
        "subfield",
        spec.subfield,
        subject=spec.subject,
        labels=list(spec.labels),
        keywords=list(spec.patterns),
        answer_format=spec.answer_format,
    )
    graph.add_edge(subject_id, "contains", subfield_id, weight=1.0)
    for method in (*spec.methods, *spec.fallback):
        skill_id = graph.add_node(
            f"skill:{_slug(method)}",
            "skill",
            method,
            source="router_taxonomy",
            keywords=[method],
        )
        graph.add_edge(subfield_id, "requires_skill", skill_id, weight=1.25)


def _add_goal_types(graph: KnowledgeGraph) -> None:
    for item in GOAL_TYPES:
        graph.add_node(
            f"goal_type:{item['id']}",
            "goal_type",
            item["label"],
            keywords=item["keywords"],
        )


def _add_rule_solvers(graph: KnowledgeGraph) -> None:
    for registration in RULE_SOLVER_REGISTRY:
        rule_id = graph.add_node(
            f"rule:{registration.subfield}",
            "rule",
            registration.subfield,
            subject=registration.subject,
            description=registration.description,
            primary_rules=list(registration.primary_rules),
            support_rules=list(registration.support_rules),
            status=registration.status,
            keywords=[registration.subfield, *registration.primary_rules, *registration.support_rules],
        )
        subfield_id = f"subfield:{registration.subfield}"
        subject_id = f"subject:{registration.subject}"
        if subfield_id not in graph.nodes:
            graph.add_node(subfield_id, "subfield", registration.subfield, subject=registration.subject)
            if subject_id not in graph.nodes:
                graph.add_node(subject_id, "subject", registration.subject)
            graph.add_edge(subject_id, "contains", subfield_id)
        graph.add_edge(subfield_id, "handled_by", rule_id, weight=1.3)


def _add_tools(graph: KnowledgeGraph) -> None:
    for name, contract in load_tool_manifests().items():
        native = contract.native_tool.get("function", {})
        description = str(native.get("description", ""))
        tool_id = graph.add_node(
            f"tool:{name}",
            "tool",
            name,
            subject=contract.subject,
            description=description,
            parameters=native.get("parameters", {}),
            conditions=list(contract.conditions),
            return_type=contract.return_type,
            return_description=contract.return_description,
            call_count=0,
            success_count=0,
            success_rate=0.0,
            keywords=_keywords_from_text(f"{name} {description}"),
        )
        subject_id = f"subject:{contract.subject}"
        if subject_id not in graph.nodes:
            graph.add_node(subject_id, "subject", contract.subject)
        graph.add_edge(subject_id, "provides_tool", tool_id, weight=0.8)
        for subfield in _matching_subfields(graph, contract.subject, description):
            graph.add_edge(subfield, "provides_tool", tool_id, weight=1.0)
        tool_text = " ".join([name, description, *contract.conditions]).lower()
        for skill in graph.nodes.values():
            if skill.get("type") != "skill":
                continue
            skill_terms = [skill.get("label", ""), *skill.get("keywords", [])]
            if any(_contains_keyword(term, tool_text) for term in skill_terms):
                graph.add_edge(skill["id"], "can_use_tool", tool_id, weight=0.85)
        for rule in graph.nodes.values():
            if rule.get("type") != "rule":
                continue
            aliases = [*rule.get("primary_rules", []), *rule.get("support_rules", [])]
            if any(
                _slug(alias) == _slug(name)
                or _slug(alias) in _slug(name)
                or _slug(name) in _slug(alias)
                for alias in aliases
            ):
                graph.add_edge(rule["id"], "uses_tool", tool_id, weight=1.25)


def _matching_subfields(graph: KnowledgeGraph, subject: str, text: str) -> list[str]:
    lowered = text.lower()
    matches = []
    for node_id, node in graph.nodes.items():
        if node.get("type") != "subfield" or node.get("subject") != subject:
            continue
        values = [node.get("label", ""), *node.get("labels", []), *node.get("keywords", [])]
        if any(_contains_keyword(value, lowered) for value in values):
            matches.append(node_id)
    return matches[:8]


def _connect_goal_types_to_tools(graph: KnowledgeGraph) -> None:
    for goal in graph.nodes.values():
        if goal.get("type") != "goal_type":
            continue
        goal_terms = [str(goal.get("label", "")), *goal.get("keywords", [])]
        for tool in graph.nodes.values():
            if tool.get("type") != "tool":
                continue
            tool_text = " ".join(
                [str(tool.get("label", "")), str(tool.get("description", "")), *tool.get("keywords", [])]
            ).lower()
            overlap = sum(1 for term in goal_terms if _contains_keyword(term, tool_text))
            if overlap:
                graph.add_edge(goal["id"], "supports_goal", tool["id"], weight=min(1.2, 0.55 + overlap * 0.15))


def _add_skill_documents(graph: KnowledgeGraph, skills_root: Path) -> None:
    if not skills_root.is_dir():
        return
    for path in skills_root.rglob("*.skill.md"):
        relative = path.relative_to(skills_root).as_posix()
        label = path.stem.removesuffix(".skill")
        node_id = graph.add_node(
            f"skill_doc:{_slug(relative)}",
            "skill",
            label,
            source=relative,
            keywords=_keywords_from_text(path.read_text(encoding="utf-8", errors="ignore")[:4000]),
        )
        for subject_id, subject in graph.nodes.items():
            if subject.get("type") != "subject":
                continue
            if _contains_keyword(subject.get("label", ""), relative) or _contains_keyword(subject.get("label", ""), label):
                graph.add_edge(subject_id, "has_skill_document", node_id, weight=0.7)


def _keywords_from_text(text: str) -> list[str]:
    words = re.findall(r"[A-Za-z][A-Za-z0-9_+-]{2,}|[\u4e00-\u9fff]{2,}", text.lower())
    return list(dict.fromkeys(words))[:40]


def _contains_keyword(value: Any, text: str) -> bool:
    candidate = str(value or "").strip().lower()
    return bool(candidate and (candidate in text or _slug(candidate) in _slug(text)))


def _slug(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"[^a-z0-9]+", "_", text).strip("_")
    return text or "unnamed"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the offline OpenAI-Math capability graph")
    parser.add_argument("--root", default=None, help="repository root; defaults to the current project")
    parser.add_argument(
        "--output",
        default=str(Path(__file__).with_name("graph.json")),
        help="output JSON graph path",
    )
    args = parser.parse_args()
    graph = build_project_graph(args.root)
    graph.save(args.output)
    print(json.dumps({"output": args.output, "nodes": len(graph.nodes), "edges": len(graph.edges)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
