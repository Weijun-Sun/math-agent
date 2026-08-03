"""Offline knowledge graph for mathematical capability routing."""

from .graph import KnowledgeGraph, RouteCandidates


def build_project_graph(*args, **kwargs):
    """Build the graph lazily so module execution does not import the builder twice."""

    from .builder import build_project_graph as _build_project_graph

    return _build_project_graph(*args, **kwargs)

__all__ = ["KnowledgeGraph", "RouteCandidates", "build_project_graph"]
