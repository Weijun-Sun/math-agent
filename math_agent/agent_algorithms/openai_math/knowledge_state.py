"""Durable fact and provenance graph helpers for staged solving."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Iterable


def empty_solution_graph(problem: str = "") -> dict[str, Any]:
    graph = {
        "version": 1,
        "active_plan_id": "",
        "active_step_id": "",
        "nodes": {},
        "edges": [],
        "events": [],
        "artifact_index": {},
        "root_obligation_ids": [],
        "_failure_seq": 0,
    }
    if str(problem or "").strip():
        upsert_node(
            graph,
            "problem",
            "problem",
            status="active",
            content=str(problem).strip(),
        )
    return graph


def normalize_solution_graph(value: Any, *, problem: str = "") -> dict[str, Any]:
    graph = deepcopy(value) if isinstance(value, dict) else empty_solution_graph()
    graph.setdefault("version", 1)
    graph.setdefault("active_plan_id", "")
    graph.setdefault("active_step_id", "")
    graph.setdefault("nodes", {})
    graph.setdefault("edges", [])
    graph.setdefault("events", [])
    graph.setdefault("artifact_index", {})
    graph.setdefault("root_obligation_ids", [])
    graph.setdefault("_failure_seq", 0)
    if str(problem or "").strip():
        upsert_node(
            graph,
            "problem",
            "problem",
            status="active",
            content=str(problem).strip(),
        )
    return graph


def upsert_node(
    graph: dict[str, Any],
    node_id: str,
    node_type: str,
    **attributes: Any,
) -> dict[str, Any]:
    normalized_id = str(node_id or "").strip()
    if not normalized_id:
        raise ValueError("solution graph node_id is required")
    nodes = graph.setdefault("nodes", {})
    current = dict(nodes.get(normalized_id, {}) or {})
    current.update(
        {
            "node_id": normalized_id,
            "node_type": str(node_type or current.get("node_type") or "unknown"),
            **{key: value for key, value in attributes.items() if value is not None},
        }
    )
    nodes[normalized_id] = current
    return current


def add_edge(
    graph: dict[str, Any],
    source: str,
    target: str,
    relation: str,
    **attributes: Any,
) -> dict[str, Any]:
    source_id = str(source or "").strip()
    target_id = str(target or "").strip()
    relation_name = str(relation or "").strip()
    if not source_id or not target_id or not relation_name:
        raise ValueError("solution graph edges require source, target, and relation")
    edge_id = f"{source_id}|{relation_name}|{target_id}"
    edges = graph.setdefault("edges", [])
    for edge in edges:
        if isinstance(edge, dict) and edge.get("edge_id") == edge_id:
            edge.update({key: value for key, value in attributes.items() if value is not None})
            return edge
    edge = {
        "edge_id": edge_id,
        "source": source_id,
        "target": target_id,
        "relation": relation_name,
        **{key: value for key, value in attributes.items() if value is not None},
    }
    edges.append(edge)
    return edge


def record_plan(
    graph_value: Any,
    *,
    plan_version: int,
    strategy: str,
    steps: Iterable[Any],
    previous_plan_version: int = 0,
    inherited_fact_ids: Iterable[str] = (),
    status: str = "active",
    problem: str = "",
    parent_plan_id: str = "",
    created_from: str = "initial",
    creation_reason: str = "",
) -> dict[str, Any]:
    graph = normalize_solution_graph(graph_value, problem=problem)
    step_list = list(steps)
    plan_id = f"plan_v{int(plan_version)}"
    previous_plan_id = str(parent_plan_id or "").strip() or (
        f"plan_v{int(previous_plan_version)}" if previous_plan_version else ""
    )
    upsert_node(
        graph,
        plan_id,
        "plan",
        status=status,
        plan_version=int(plan_version),
        strategy=str(strategy or ""),
        parent_plan_id=previous_plan_id,
        created_from=str(created_from or "initial"),
        creation_reason=str(creation_reason or ""),
    )
    graph["active_plan_id"] = plan_id
    add_edge(graph, "problem", plan_id, "planned_as")
    if previous_plan_id:
        if previous_plan_id not in graph["nodes"]:
            upsert_node(
                graph,
                previous_plan_id,
                "plan",
                status="superseded",
                plan_version=int(previous_plan_version),
            )
        graph["nodes"][previous_plan_id]["status"] = "superseded"
        for node in graph["nodes"].values():
            if not isinstance(node, dict):
                continue
            if (
                node.get("node_type") == "step"
                and node.get("plan_version") == int(previous_plan_version)
                and node.get("status") in {"pending", "ready", "active", "verifying", "blocked"}
            ):
                node["status"] = "abandoned"
            if (
                node.get("node_type") == "proof_obligation"
                and node.get("plan_version") == int(previous_plan_version)
                and str(node.get("status") or "").lower() == "open"
            ):
                node["status"] = "superseded"
        add_edge(graph, previous_plan_id, plan_id, "replanned_as")

    step_ids: list[str] = []
    for step in step_list:
        step_id = str(getattr(step, "step_id", "") or "").strip()
        if not step_id:
            continue
        node_id = step_node_id(plan_version, step_id)
        step_ids.append(node_id)
        upsert_node(
            graph,
            node_id,
            "step",
            status=str(getattr(step, "status", "pending") or "pending"),
            trust_status="unverified_plan_hint",
            plan_version=int(plan_version),
            step_id=step_id,
            root_obligation_id=str(getattr(step, "root_obligation_id", "") or ""),
            task_type=str(getattr(step, "task_type", "unknown") or "unknown"),
            goal=str(getattr(step, "goal", "") or ""),
            input=str(getattr(step, "input", "") or ""),
            expected_output=str(getattr(step, "expected_output", "") or ""),
            output_schema=str(getattr(step, "output_schema", "") or ""),
            success_criteria=list(getattr(step, "success_criteria", []) or []),
            method_hints=list(getattr(step, "method_hints", []) or []),
            goal_claim=str(getattr(step, "goal_claim", "") or ""),
            obligation_type=str(getattr(step, "obligation_type", "") or ""),
            local_assumptions=list(getattr(step, "local_assumptions", []) or []),
            available_fact_ids=list(getattr(step, "available_fact_ids", []) or []),
            allowed_fact_ids=list(getattr(step, "allowed_fact_ids", []) or []),
            branch_id=str(getattr(step, "branch_id", "") or ""),
            risk_tags=list(getattr(step, "risk_tags", []) or []),
            verifier_profile=str(getattr(step, "verifier_profile", "llm_judge") or "llm_judge"),
            attempt_ids=list(getattr(step, "attempt_ids", []) or []),
            current_attempt_id=str(getattr(step, "current_attempt_id", "") or ""),
        )
        add_edge(graph, plan_id, node_id, "contains_step")
        if (
            str(getattr(step, "goal_claim", "") or "").strip()
            or str(getattr(step, "obligation_type", "") or "").strip()
            or str(getattr(step, "branch_id", "") or "").strip()
        ):
            obligation_id = proof_obligation_node_id(plan_version, step_id)
            upsert_node(
                graph,
                obligation_id,
                "proof_obligation",
                status="open",
                plan_version=int(plan_version),
                step_id=step_id,
                goal_claim=str(getattr(step, "goal_claim", "") or getattr(step, "goal", "") or ""),
                obligation_type=str(getattr(step, "obligation_type", "") or ""),
                local_assumptions=list(getattr(step, "local_assumptions", []) or []),
                branch_id=str(getattr(step, "branch_id", "") or ""),
            )
            add_edge(graph, node_id, obligation_id, "targets_obligation")
    for step in step_list:
        target_step_id = str(getattr(step, "step_id", "") or "").strip()
        if not target_step_id:
            continue
        target_node = step_node_id(plan_version, target_step_id)
        for dependency in list(getattr(step, "dependencies", []) or []):
            source_node = step_node_id(plan_version, str(dependency))
            if source_node in graph["nodes"]:
                add_edge(graph, source_node, target_node, "precedes")
            source_obligation = proof_obligation_node_id(plan_version, str(dependency))
            target_obligation = proof_obligation_node_id(plan_version, target_step_id)
            if source_obligation in graph["nodes"] and target_obligation in graph["nodes"]:
                add_edge(graph, source_obligation, target_obligation, "depends_on")

    for fact_id in _strings(inherited_fact_ids):
        fact_node = f"fact:{fact_id}"
        if fact_node in graph["nodes"]:
            add_edge(graph, fact_node, plan_id, "inherited_by")
    return graph


def record_artifact(
    graph_value: Any,
    *,
    artifact_id: str,
    step_id: str,
    plan_version: int,
    content: str,
    evidence_ids: Iterable[str] = (),
    status: str = "candidate",
    attempt_id: str = "",
    plan_id: str = "",
    claims: Iterable[Any] = (),
    artifact_uid: str = "",
) -> dict[str, Any]:
    graph = normalize_solution_graph(graph_value)
    normalized_uid = str(artifact_uid or artifact_id).strip()
    # Keep plan-v1 graph IDs backward compatible. Later plans must use the
    # globally scoped UID so a local ``step_1_artifact_1`` cannot overwrite
    # an Artifact retained from an earlier plan.
    graph_identity = artifact_id if int(plan_version) <= 1 else normalized_uid
    artifact_node = f"artifact:{graph_identity}"
    step_node = step_node_id(plan_version, step_id)
    upsert_node(
        graph,
        artifact_node,
        "artifact",
        status=status,
        artifact_id=artifact_id,
        artifact_uid=normalized_uid,
        step_id=step_id,
        plan_version=int(plan_version),
        content=str(content or ""),
        attempt_id=str(attempt_id or ""),
        plan_id=str(plan_id or f"plan_v{int(plan_version)}"),
        claims=[item for item in claims if isinstance(item, dict)],
    )
    graph.setdefault("artifact_index", {})[normalized_uid] = artifact_node
    if step_node in graph["nodes"]:
        add_edge(graph, step_node, artifact_node, "produced")
    if str(attempt_id or "").strip():
        attempt_node = attempt_node_id(plan_version, step_id, attempt_id)
        if attempt_node in graph["nodes"]:
            add_edge(graph, attempt_node, artifact_node, "produced")
    for evidence_id in _strings(evidence_ids):
        evidence_node = f"evidence:{evidence_id}"
        upsert_node(graph, evidence_node, "evidence", status="recorded", evidence_id=evidence_id)
        add_edge(graph, evidence_node, artifact_node, "supports")
    return graph


def record_attempt(
    graph_value: Any,
    *,
    attempt_id: str,
    step_id: str,
    plan_version: int,
    plan_id: str = "",
    method: str = "",
    model: str = "",
    status: str = "active",
    failure_reason: str = "",
) -> dict[str, Any]:
    """Record a solver attempt separately from its candidate artifacts."""

    graph = normalize_solution_graph(graph_value)
    normalized_id = str(attempt_id or "").strip()
    node_id = attempt_node_id(plan_version, step_id, normalized_id)
    upsert_node(
        graph,
        node_id,
        "attempt",
        attempt_id=normalized_id,
        plan_id=str(plan_id or f"plan_v{int(plan_version)}"),
        step_id=str(step_id or ""),
        plan_version=int(plan_version),
        method=str(method or ""),
        model=str(model or ""),
        status=str(status or "active"),
        failure_reason=str(failure_reason or ""),
    )
    step_node = step_node_id(plan_version, step_id)
    if step_node in graph["nodes"]:
        add_edge(graph, step_node, node_id, "attempted_as")
    return graph


def record_evidence(
    graph_value: Any,
    *,
    evidence_id: str,
    step_id: str,
    plan_version: int,
    tool_name: str,
    status: str,
    usable: bool,
) -> dict[str, Any]:
    graph = normalize_solution_graph(graph_value)
    evidence_node = f"evidence:{evidence_id}"
    upsert_node(
        graph,
        evidence_node,
        "evidence",
        status=status,
        evidence_id=evidence_id,
        step_id=step_id,
        plan_version=int(plan_version),
        tool_name=str(tool_name or ""),
        usable=bool(usable),
    )
    step_node = step_node_id(plan_version, step_id)
    if step_node in graph["nodes"]:
        add_edge(graph, step_node, evidence_node, "requested_evidence")
    return graph


def record_fact(
    graph_value: Any,
    fact: dict[str, Any],
) -> dict[str, Any]:
    graph = normalize_solution_graph(graph_value)
    fact_id = str(fact.get("fact_id") or "").strip()
    fact_node = f"fact:{fact_id}"
    node_attributes = dict(fact)
    node_attributes["status"] = str(fact.get("status") or "verified")
    upsert_node(
        graph,
        fact_node,
        "fact",
        **node_attributes,
    )
    artifact_id = str(fact.get("source_artifact_id") or "").strip()
    artifact_uid = str(fact.get("source_artifact_uid") or artifact_id).strip()
    if artifact_uid:
        artifact_node = str(
            graph.get("artifact_index", {}).get(artifact_uid)
            or f"artifact:{artifact_uid}"
        )
        if artifact_node not in graph["nodes"] and artifact_id:
            artifact_node = f"artifact:{artifact_id}"
        if artifact_node in graph["nodes"]:
            graph["nodes"][artifact_node]["status"] = "verified"
            add_edge(graph, artifact_node, fact_node, "verified_as")
    for dependency_id in _strings(fact.get("depends_on")):
        dependency_node = f"fact:{dependency_id}"
        if dependency_node in graph["nodes"]:
            add_edge(graph, dependency_node, fact_node, "supports_fact")
    for evidence_id in _strings(fact.get("evidence_ids")):
        evidence_node = f"evidence:{evidence_id}"
        upsert_node(graph, evidence_node, "evidence", status="recorded", evidence_id=evidence_id)
        add_edge(graph, evidence_node, fact_node, "supports_fact")
    return graph


def record_failure(
    graph_value: Any,
    *,
    step_id: str,
    plan_version: int,
    reason: str,
    issues: Iterable[Any] = (),
    attempt: int = 0,
    reason_type: str = "",
    verified_fact_ids: Iterable[str] = (),
    attempt_id: str = "",
) -> tuple[dict[str, Any], str]:
    graph = normalize_solution_graph(graph_value)
    sequence = int(graph.get("_failure_seq", 0) or 0) + 1
    graph["_failure_seq"] = sequence
    failure_id = f"failure_{sequence:03d}"
    failure_node = f"failure:{failure_id}"
    upsert_node(
        graph,
        failure_node,
        "failure",
        status="recorded",
        failure_id=failure_id,
        step_id=step_id,
        plan_version=int(plan_version),
        reason=str(reason or ""),
        reason_type=str(reason_type or ""),
        issues=list(issues or []),
        attempt=int(attempt or 0),
        verified_fact_ids=list(verified_fact_ids or []),
        attempt_id=str(attempt_id or ""),
    )
    step_node = step_node_id(plan_version, step_id)
    if step_node in graph["nodes"]:
        add_edge(graph, step_node, failure_node, "failed_with")
    if str(attempt_id or "").strip():
        attempt_node = next(
            (
                node_id
                for node_id, node in graph.get("nodes", {}).items()
                if isinstance(node, dict)
                and node.get("node_type") == "attempt"
                and node.get("attempt_id") == str(attempt_id)
            ),
            "",
        )
        if attempt_node:
            add_edge(graph, attempt_node, failure_node, "failed_with")
    return graph, failure_id


def mark_step_status(
    graph_value: Any,
    *,
    step_id: str,
    plan_version: int,
    status: str,
) -> dict[str, Any]:
    graph = normalize_solution_graph(graph_value)
    node_id = step_node_id(plan_version, step_id)
    if node_id in graph["nodes"]:
        graph["nodes"][node_id]["status"] = str(status or "")
    obligation_id = proof_obligation_node_id(plan_version, step_id)
    if obligation_id in graph["nodes"]:
        normalized_status = str(status or "open").lower()
        graph["nodes"][obligation_id]["status"] = (
            "closed" if normalized_status == "completed" else normalized_status
        )
    return graph


def abandon_dependent_steps(
    graph_value: Any,
    *,
    step_id: str,
    plan_version: int,
) -> tuple[dict[str, Any], list[str]]:
    """Abandon downstream steps whose prerequisite route is no longer valid."""

    graph = normalize_solution_graph(graph_value)
    root = step_node_id(plan_version, step_id)
    descendants: list[str] = []
    frontier = [root]
    seen = {root}
    while frontier:
        source = frontier.pop(0)
        for edge in graph.get("edges", []):
            if not isinstance(edge, dict) or edge.get("source") != source:
                continue
            if edge.get("relation") != "precedes":
                continue
            target = str(edge.get("target") or "")
            if target in seen:
                continue
            seen.add(target)
            frontier.append(target)
            node = graph.get("nodes", {}).get(target, {})
            if isinstance(node, dict) and node.get("node_type") == "step":
                node["status"] = "abandoned"
                descendants.append(str(node.get("step_id") or ""))
    return graph, descendants


def step_node_id(plan_version: int, step_id: str) -> str:
    return f"plan_v{int(plan_version)}:step:{str(step_id or '').strip()}"


def proof_obligation_node_id(plan_version: int, step_id: str) -> str:
    return f"plan_v{int(plan_version)}:obligation:{str(step_id or '').strip()}"


def attempt_node_id(plan_version: int, step_id: str, attempt_id: str) -> str:
    return (
        f"{step_node_id(plan_version, step_id)}:attempt:{str(attempt_id or '').strip()}"
    )


def _strings(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        items = [value]
    elif isinstance(value, dict):
        items = list(value)
    else:
        try:
            items = list(value)
        except TypeError:
            items = [value]
    return list(dict.fromkeys(str(item).strip() for item in items if str(item).strip()))


__all__ = [
    "add_edge",
    "abandon_dependent_steps",
    "attempt_node_id",
    "empty_solution_graph",
    "mark_step_status",
    "normalize_solution_graph",
    "record_artifact",
    "record_attempt",
    "record_evidence",
    "record_fact",
    "record_failure",
    "record_plan",
    "proof_obligation_node_id",
    "step_node_id",
    "upsert_node",
]
