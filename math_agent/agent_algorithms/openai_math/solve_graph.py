"""Deterministic ownership layer for the staged mathematical solve graph.

The graph is durable mathematical state. LLM components may propose plans,
actions, artifacts, and reviews, but only this manager may activate a search
frontier or commit graph lifecycle changes in the main solving workflow.
"""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from typing import Any, Iterable

from .knowledge_state import (
    abandon_dependent_steps,
    add_edge,
    mark_step_status,
    normalize_solution_graph,
    record_artifact,
    record_attempt,
    record_evidence,
    record_fact,
    record_failure,
    record_plan,
    step_node_id,
    upsert_node,
)


class SolveGraphInvariantError(ValueError):
    """Raised before an invalid graph mutation can become durable state."""

    def __init__(self, code: str, message: str) -> None:
        self.code = str(code or "SOLVE_GRAPH_INVARIANT_VIOLATION")
        super().__init__(f"{self.code}: {message}")


class StaleGraphMutationError(SolveGraphInvariantError):
    """An asynchronous result was based on an older graph version."""

    def __init__(self, base_version: int, current_version: int) -> None:
        super().__init__(
            "STALE_GRAPH_RESULT",
            f"request used graph version {base_version}, current version is {current_version}",
        )


class SolveGraphManager:
    """Apply checked, versioned mutations to one solve graph snapshot."""

    def __init__(
        self,
        graph: Any,
        *,
        problem: str = "",
        problem_id: str = "",
        base_graph_version: int | None = None,
    ) -> None:
        self.graph = normalize_solution_graph(graph, problem=problem)
        self.problem_id = str(problem_id or "")
        current_version = int(self.graph.get("version", 0) or 0)
        if base_graph_version is not None and int(base_graph_version) != current_version:
            raise StaleGraphMutationError(int(base_graph_version), current_version)
        self.graph.setdefault("events", [])
        self.graph.setdefault("active_step_id", "")
        self.graph.setdefault("artifact_index", {})
        self.graph.setdefault("root_obligation_ids", [])

    @property
    def version(self) -> int:
        return int(self.graph.get("version", 0) or 0)

    def snapshot(self) -> dict[str, Any]:
        return deepcopy(self.graph)

    def record_root_obligations(self, obligations: Iterable[Any]) -> dict[str, Any]:
        root_ids: list[str] = []
        for index, raw in enumerate(obligations, start=1):
            item = dict(raw) if isinstance(raw, dict) else {"goal": str(raw or "")}
            obligation_id = str(
                item.get("obligation_id") or item.get("id") or f"root_{index}"
            ).strip()
            if not obligation_id:
                obligation_id = f"root_{index}"
            node_id = f"root_obligation:{obligation_id}"
            root_ids.append(node_id)
            upsert_node(
                self.graph,
                node_id,
                "root_obligation",
                obligation_id=obligation_id,
                goal=str(item.get("goal") or item.get("description") or "").strip(),
                status=str(item.get("status") or "open").strip().lower(),
                required=bool(item.get("required", True)),
                closure_fact_ids=list(item.get("closure_fact_ids", []) or []),
            )
            if "problem" in self.graph.get("nodes", {}):
                add_edge(self.graph, "problem", node_id, "requires")
        self.graph["root_obligation_ids"] = list(dict.fromkeys(root_ids))
        return self._commit(
            "ROOT_OBLIGATIONS_CREATED",
            root_obligation_ids=self.graph["root_obligation_ids"],
        )

    def compile_plan(self, **kwargs: Any) -> dict[str, Any]:
        self.graph = record_plan(self.graph, **kwargs)
        return self._commit(
            "PLAN_CREATED",
            plan_id=self.graph.get("active_plan_id", ""),
            parent_plan_id=str(kwargs.get("parent_plan_id") or ""),
        )

    def activate_step(self, *, plan_version: int, step_id: str) -> dict[str, Any]:
        target_id = step_node_id(plan_version, step_id)
        target = self.graph.get("nodes", {}).get(target_id)
        if not isinstance(target, dict):
            # Reconcile legacy/test snapshots that predate graph compilation.
            target = upsert_node(
                self.graph,
                target_id,
                "step",
                step_id=str(step_id),
                plan_version=int(plan_version),
                status="pending",
                trust_status="unverified_plan_hint",
            )
        for node_id, node in self.graph.get("nodes", {}).items():
            if not isinstance(node, dict) or node.get("node_type") != "step":
                continue
            if str(node.get("status") or "").lower() == "active" and node_id != target_id:
                raise SolveGraphInvariantError(
                    "MULTIPLE_ACTIVE_STEPS",
                    f"{node_id} is already active while activating {target_id}",
                )
        target["status"] = "active"
        self.graph["active_step_id"] = target_id
        return self._commit("STEP_ACTIVATED", step_id=step_id, node_id=target_id)

    def reconcile_plan_step_statuses(
        self,
        *,
        plan_version: int,
        statuses: dict[str, str],
    ) -> dict[str, Any]:
        """Import a legacy PlanState snapshot at a deterministic boundary.

        New workflow mutations already update both representations. This is
        only a compatibility bridge for older checkpoints and callers that
        predate SolveGraphManager.
        """

        changed: list[str] = []
        active_nodes: list[str] = []
        for step_id, raw_status in statuses.items():
            node_id = step_node_id(plan_version, step_id)
            node = self.graph.get("nodes", {}).get(node_id)
            if not isinstance(node, dict):
                node = upsert_node(
                    self.graph,
                    node_id,
                    "step",
                    step_id=str(step_id),
                    plan_version=int(plan_version),
                    trust_status="unverified_plan_hint",
                )
            status = str(raw_status or "pending").lower()
            if str(node.get("status") or "").lower() != status:
                node["status"] = status
                changed.append(node_id)
            if status == "active":
                active_nodes.append(node_id)
        if len(active_nodes) > 1:
            raise SolveGraphInvariantError(
                "MULTIPLE_ACTIVE_STEPS",
                f"PlanState contains multiple active Steps: {active_nodes}",
            )
        self.graph["active_step_id"] = active_nodes[0] if active_nodes else ""
        if changed:
            return self._commit(
                "LEGACY_PLAN_STATE_RECONCILED",
                plan_version=int(plan_version),
                step_node_ids=changed,
            )
        return self.snapshot()

    def clear_active_step(self, *, expected_step_id: str = "") -> dict[str, Any]:
        active_node_id = str(self.graph.get("active_step_id") or "")
        if expected_step_id and active_node_id:
            node = self.graph.get("nodes", {}).get(active_node_id, {})
            actual = str(node.get("step_id") or "") if isinstance(node, dict) else ""
            if actual and actual != str(expected_step_id):
                raise SolveGraphInvariantError(
                    "ACTIVE_STEP_MISMATCH",
                    f"expected {expected_step_id}, graph frontier is {actual}",
                )
        self.graph["active_step_id"] = ""
        return self._commit("ACTIVE_STEP_CLEARED", step_id=expected_step_id)

    def add_attempt(self, **kwargs: Any) -> dict[str, Any]:
        self.graph = record_attempt(self.graph, **kwargs)
        return self._commit(
            "ATTEMPT_CREATED",
            step_id=str(kwargs.get("step_id") or ""),
            attempt_id=str(kwargs.get("attempt_id") or ""),
        )

    def add_artifact(self, **kwargs: Any) -> dict[str, Any]:
        self.graph = record_artifact(self.graph, **kwargs)
        return self._commit(
            "ARTIFACT_CREATED",
            step_id=str(kwargs.get("step_id") or ""),
            artifact_id=str(kwargs.get("artifact_id") or ""),
            artifact_uid=str(kwargs.get("artifact_uid") or ""),
        )

    def add_evidence(self, **kwargs: Any) -> dict[str, Any]:
        self.graph = record_evidence(self.graph, **kwargs)
        return self._commit(
            "EVIDENCE_RECORDED",
            step_id=str(kwargs.get("step_id") or ""),
            evidence_id=str(kwargs.get("evidence_id") or ""),
        )

    def add_fact(self, fact: dict[str, Any]) -> dict[str, Any]:
        if str(fact.get("status") or "").lower() != "verified":
            raise SolveGraphInvariantError(
                "UNVERIFIED_FACT_COMMIT",
                f"Fact {fact.get('fact_id', '')} is not verified",
            )
        self.graph = record_fact(self.graph, fact)
        return self._commit(
            "FACT_ADDED",
            fact_id=str(fact.get("fact_id") or ""),
            step_id=str(fact.get("step_id") or ""),
            artifact_id=str(fact.get("source_artifact_id") or ""),
        )

    def set_step_status(
        self,
        *,
        step_id: str,
        plan_version: int,
        status: str,
    ) -> dict[str, Any]:
        normalized_status = str(status or "").lower()
        self.graph = mark_step_status(
            self.graph,
            step_id=step_id,
            plan_version=plan_version,
            status=normalized_status,
        )
        node_id = step_node_id(plan_version, step_id)
        if normalized_status == "active":
            self.graph["active_step_id"] = node_id
        elif str(self.graph.get("active_step_id") or "") == node_id:
            self.graph["active_step_id"] = ""
        event_type = {
            "completed": "STEP_COMPLETED",
            "blocked": "STEP_BLOCKED",
            "abandoned": "STEP_SUPERSEDED",
            "verifying": "STEP_VERIFYING",
        }.get(normalized_status, "STEP_STATUS_CHANGED")
        return self._commit(
            event_type,
            step_id=step_id,
            node_id=node_id,
            status=normalized_status,
        )

    def set_plan_status(self, *, plan_id: str, status: str) -> dict[str, Any]:
        node = self.graph.get("nodes", {}).get(str(plan_id or ""))
        if not isinstance(node, dict) or node.get("node_type") != "plan":
            raise SolveGraphInvariantError(
                "ACTIVE_PLAN_MISSING",
                f"cannot update missing graph Plan {plan_id}",
            )
        node["status"] = str(status or "").lower()
        return self._commit(
            "PLAN_STATUS_CHANGED",
            plan_id=plan_id,
            status=node["status"],
        )

    def add_failure(self, **kwargs: Any) -> tuple[dict[str, Any], str]:
        self.graph, failure_id = record_failure(self.graph, **kwargs)
        self._commit(
            "FAILURE_RECORDED",
            failure_id=failure_id,
            step_id=str(kwargs.get("step_id") or ""),
            reason_type=str(kwargs.get("reason_type") or ""),
        )
        return self.snapshot(), failure_id

    def abandon_suffix(self, **kwargs: Any) -> tuple[dict[str, Any], list[str]]:
        self.graph, impacted = abandon_dependent_steps(self.graph, **kwargs)
        self._commit(
            "PLAN_SUFFIX_SUPERSEDED",
            step_id=str(kwargs.get("step_id") or ""),
            impacted_step_ids=impacted,
        )
        return self.snapshot(), impacted

    def close_root_obligations(
        self,
        obligation_ids: Iterable[str] = (),
        *,
        fact_ids: Iterable[str] = (),
        close_all_required: bool = False,
    ) -> dict[str, Any]:
        requested = {str(item).strip() for item in obligation_ids if str(item).strip()}
        supporting = list(dict.fromkeys(str(item) for item in fact_ids if str(item)))
        closed: list[str] = []
        for node_id in list(self.graph.get("root_obligation_ids", []) or []):
            node = self.graph.get("nodes", {}).get(node_id)
            if not isinstance(node, dict):
                continue
            obligation_id = str(node.get("obligation_id") or "")
            if not close_all_required and obligation_id not in requested and node_id not in requested:
                continue
            if close_all_required and not bool(node.get("required", True)):
                continue
            node["status"] = "closed"
            node["closure_fact_ids"] = supporting
            closed.append(node_id)
            for fact_id in supporting:
                fact_node = f"fact:{fact_id}"
                if fact_node in self.graph.get("nodes", {}):
                    add_edge(self.graph, fact_node, node_id, "closes")
        if closed:
            return self._commit(
                "ROOT_OBLIGATION_CLOSED",
                root_obligation_ids=closed,
                fact_ids=supporting,
            )
        return self.snapshot()

    def open_required_root_obligations(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for node_id in list(self.graph.get("root_obligation_ids", []) or []):
            node = self.graph.get("nodes", {}).get(node_id)
            if not isinstance(node, dict) or not bool(node.get("required", True)):
                continue
            if str(node.get("status") or "open").lower() != "closed":
                result.append(dict(node))
        return result

    def signature(self, *, failed_method_fingerprints: Iterable[str] = ()) -> str:
        nodes = self.graph.get("nodes", {})
        payload = {
            "active_step_id": str(self.graph.get("active_step_id") or ""),
            "active_fact_ids": sorted(
                str(node.get("fact_id") or node_id)
                for node_id, node in nodes.items()
                if isinstance(node, dict)
                and node.get("node_type") == "fact"
                and str(node.get("status") or "").lower() == "verified"
            ),
            "open_obligations": sorted(
                str(node.get("obligation_id") or node_id)
                for node_id, node in nodes.items()
                if isinstance(node, dict)
                and node.get("node_type") == "root_obligation"
                and str(node.get("status") or "open").lower() != "closed"
            ),
            "failed_methods": sorted(
                str(item) for item in failed_method_fingerprints if str(item)
            ),
        }
        encoded = json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    def validate(self, *, root_closed: bool = False) -> list[dict[str, str]]:
        issues: list[dict[str, str]] = []
        nodes = self.graph.get("nodes", {})
        active_steps = [
            node_id
            for node_id, node in nodes.items()
            if isinstance(node, dict)
            and node.get("node_type") == "step"
            and str(node.get("status") or "").lower() == "active"
        ]
        if len(active_steps) > 1:
            issues.append({
                "code": "MULTIPLE_ACTIVE_STEPS",
                "message": f"multiple active graph steps: {active_steps}",
            })
        active_pointer = str(self.graph.get("active_step_id") or "")
        if active_pointer and active_pointer not in active_steps:
            issues.append({
                "code": "ACTIVE_STEP_POINTER_INVALID",
                "message": f"active_step_id does not point to an ACTIVE Step: {active_pointer}",
            })
        open_roots = self.open_required_root_obligations()
        if root_closed and open_roots:
            issues.append({
                "code": "ROOT_CLOSED_WITH_OPEN_OBLIGATIONS",
                "message": f"root is closed but {len(open_roots)} required obligations remain open",
            })
        return issues

    def _commit(self, event_type: str, **payload: Any) -> dict[str, Any]:
        before = self.version
        self.graph["version"] = before + 1
        events = self.graph.setdefault("events", [])
        event = {
            "event_id": f"graph_event_{len(events) + 1:05d}",
            "event_type": str(event_type or "GRAPH_MUTATED"),
            "problem_id": self.problem_id,
            "graph_version_before": before,
            "graph_version_after": before + 1,
            **{key: value for key, value in payload.items() if value not in (None, "")},
        }
        events.append(event)
        self.graph["last_event"] = event
        return self.snapshot()


__all__ = [
    "SolveGraphInvariantError",
    "SolveGraphManager",
    "StaleGraphMutationError",
]
