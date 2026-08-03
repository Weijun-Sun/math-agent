"""Small, dependency-free graph used by the offline capability router.

The graph is an index over registered capabilities. It is deliberately not a
second tool registry: Python implementations and native tool contracts remain
the source of truth in their existing modules.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
from typing import Any, Iterable


NODE_TYPES = {"subject", "subfield", "goal_type", "skill", "rule", "tool"}


@dataclass(frozen=True)
class RouteCandidates:
    """Candidates exposed to a controller for one reasoning turn."""

    skills: list[str]
    rules: list[str]
    tools: list[str]
    confidence: float
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "skills": list(self.skills),
            "rules": list(self.rules),
            "tools": list(self.tools),
            "confidence": self.confidence,
            "reasons": list(self.reasons),
        }


class KnowledgeGraph:
    """An in-memory graph with JSON persistence and weighted routing queries."""

    def __init__(
        self,
        nodes: dict[str, dict[str, Any]] | None = None,
        edges: list[dict[str, Any]] | None = None,
    ) -> None:
        self.nodes: dict[str, dict[str, Any]] = nodes or {}
        self.edges: list[dict[str, Any]] = edges or []
        self._edge_keys: set[tuple[str, str, str]] = {
            (str(edge.get("source")), str(edge.get("relation")), str(edge.get("target")))
            for edge in self.edges
            if isinstance(edge, dict)
        }

    def add_node(
        self,
        node_id: str,
        node_type: str,
        label: str,
        **attributes: Any,
    ) -> str:
        if node_type not in NODE_TYPES:
            raise ValueError(f"unsupported node type: {node_type}")
        node_id = str(node_id).strip()
        if not node_id:
            raise ValueError("node_id must not be empty")
        current = self.nodes.setdefault(
            node_id,
            {"id": node_id, "type": node_type, "label": str(label)},
        )
        current.update({key: value for key, value in attributes.items() if value is not None})
        return node_id

    def add_edge(
        self,
        source: str,
        relation: str,
        target: str,
        *,
        weight: float = 1.0,
        **attributes: Any,
    ) -> None:
        key = (str(source), str(relation), str(target))
        if key in self._edge_keys:
            return
        if source not in self.nodes or target not in self.nodes:
            raise KeyError(f"edge endpoint is not registered: {source} -> {target}")
        edge = {
            "source": str(source),
            "relation": str(relation),
            "target": str(target),
            "weight": float(weight),
        }
        edge.update(attributes)
        self.edges.append(edge)
        self._edge_keys.add(key)

    def outgoing(self, node_id: str, relation: str | None = None) -> list[dict[str, Any]]:
        return [
            edge
            for edge in self.edges
            if edge.get("source") == node_id and (relation is None or edge.get("relation") == relation)
        ]

    def incoming(self, node_id: str, relation: str | None = None) -> list[dict[str, Any]]:
        return [
            edge
            for edge in self.edges
            if edge.get("target") == node_id and (relation is None or edge.get("relation") == relation)
        ]

    def route_candidates(
        self,
        *,
        subjects: Iterable[str] = (),
        subfields: Iterable[str] = (),
        goal_types: Iterable[str] = (),
        skills: Iterable[str] = (),
        keywords: Iterable[str] = (),
        limit: int = 8,
    ) -> RouteCandidates:
        """Rank tools and related capabilities from extracted problem features.

        The query only returns registered graph nodes. It never grants execution
        permission; the dispatcher still applies its own active-tool whitelist.
        """

        seed_ids = self._resolve_seeds(
            subjects=subjects,
            subfields=subfields,
            goal_types=goal_types,
            skills=skills,
            keywords=keywords,
        )
        scores: defaultdict[str, float] = defaultdict(float)
        reasons: defaultdict[str, list[str]] = defaultdict(list)
        for seed_id, seed_score in seed_ids.items():
            for edge in self.outgoing(seed_id):
                target = str(edge["target"])
                node = self.nodes.get(target, {})
                if node.get("type") != "tool":
                    continue
                tool_score = seed_score * float(edge.get("weight", 1.0))
                tool_score *= self._reliability_multiplier(node)
                scores[target] += tool_score
                reasons[target].append(f"{seed_id} -> {edge['relation']}")

        ordered_tools = sorted(scores, key=lambda item: (-scores[item], item))[: max(0, int(limit))]
        rule_ids: defaultdict[str, float] = defaultdict(float)
        skill_ids: defaultdict[str, float] = defaultdict(float)
        for seed_id, seed_score in seed_ids.items():
            for edge in self.outgoing(seed_id):
                node = self.nodes.get(str(edge["target"]), {})
                if node.get("type") == "rule":
                    rule_ids[str(edge["target"])] += seed_score * float(edge.get("weight", 1.0))
                elif node.get("type") == "skill":
                    skill_ids[str(edge["target"])] += seed_score * float(edge.get("weight", 1.0))

        max_score = max(scores.values(), default=0.0)
        confidence = min(1.0, round(max_score / 10.0, 3)) if max_score else 0.0
        flat_reasons = [reason for tool in ordered_tools for reason in reasons[tool]][:12]
        return RouteCandidates(
            skills=[self.nodes[item]["label"] for item in _ranked_ids(skill_ids)],
            rules=[self.nodes[item]["label"] for item in _ranked_ids(rule_ids)],
            tools=[self.nodes[item]["label"] for item in ordered_tools],
            confidence=confidence,
            reasons=flat_reasons,
        )

    def dynamic_whitelist(self, **features: Any) -> dict[str, Any]:
        """Return the graph result in the shape expected by a route state."""

        return self.route_candidates(**features).to_dict()

    def record_tool_result(self, tool_name: str, *, success: bool) -> None:
        """Update local reliability statistics after an execution result."""

        node_id = tool_name if tool_name in self.nodes else f"tool:{tool_name}"
        node = self.nodes.get(node_id)
        if node is None or node.get("type") != "tool":
            return
        node["call_count"] = int(node.get("call_count", 0)) + 1
        node["success_count"] = int(node.get("success_count", 0)) + (1 if success else 0)
        node["success_rate"] = round(node["success_count"] / node["call_count"], 4)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "node_types": sorted(NODE_TYPES),
            "nodes": sorted(self.nodes.values(), key=lambda item: item["id"]),
            "edges": sorted(
                self.edges,
                key=lambda item: (item["source"], item["relation"], item["target"]),
            ),
        }

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "KnowledgeGraph":
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if payload.get("schema_version") != "1.0":
            raise ValueError("unsupported knowledge graph schema")
        nodes = {str(node["id"]): dict(node) for node in payload.get("nodes", [])}
        return cls(nodes=nodes, edges=[dict(edge) for edge in payload.get("edges", [])])

    def _resolve_seeds(self, **features: Iterable[str]) -> dict[str, float]:
        seeds: dict[str, float] = {}
        mapping = {
            "subjects": "subject",
            "subfields": "subfield",
            "goal_types": "goal_type",
            "skills": "skill",
        }
        for field_name, node_type in mapping.items():
            for value in features.get(field_name, ()) or ():
                text = str(value).strip()
                if not text:
                    continue
                exact = self._find_node(text, node_type)
                if exact:
                    seeds[exact] = max(seeds.get(exact, 0.0), 3.0)
                    continue
                for node_id, node in self.nodes.items():
                    if node.get("type") == node_type and _text_matches(text, node):
                        seeds[node_id] = max(seeds.get(node_id, 0.0), 2.0)

        for keyword in features.get("keywords", ()) or ():
            text = str(keyword).strip().lower()
            if not text:
                continue
            for node_id, node in self.nodes.items():
                if _text_matches(text, node):
                    seeds[node_id] = max(seeds.get(node_id, 0.0), 1.0)
        return seeds

    def _find_node(self, value: str, node_type: str) -> str | None:
        candidate = value.lower().replace(" ", "_")
        for node_id, node in self.nodes.items():
            if node.get("type") != node_type:
                continue
            if node_id.lower() in {candidate, f"{node_type}:{candidate}"}:
                return node_id
            if str(node.get("label", "")).lower() == value.lower():
                return node_id
        return None

    @staticmethod
    def _reliability_multiplier(node: dict[str, Any]) -> float:
        count = int(node.get("call_count", 0) or 0)
        if count <= 0:
            return 1.0
        return 0.75 + 0.5 * float(node.get("success_rate", 0.0) or 0.0)


def _ranked_ids(scores: dict[str, float], limit: int = 8) -> list[str]:
    return sorted(scores, key=lambda item: (-scores[item], item))[:limit]


def _text_matches(value: str, node: dict[str, Any]) -> bool:
    terms = [str(node.get("label", "")), *[str(item) for item in node.get("keywords", []) or []]]
    value = value.lower()
    return any(value == term.lower() or value in term.lower() or term.lower() in value for term in terms if term)


__all__ = ["KnowledgeGraph", "NODE_TYPES", "RouteCandidates"]
