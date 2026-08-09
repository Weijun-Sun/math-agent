"""Local JSON-capable checkpointer modeled after LangGraph snapshots."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from threading import RLock
from typing import Any, Mapping
from uuid import uuid4
from dataclasses import replace

from .state_schema import MATH_STATE_FIELDS, RUNTIME_STATE_FIELDS


class CheckpointSerializationError(ValueError):
    """State cannot safely be persisted as a JSON checkpoint."""


@dataclass(frozen=True)
class SolveStateSnapshot:
    checkpoint_id: str
    run_id: str
    problem_id: str
    graph_version: int
    current_node: str
    next_node: str
    current_step_id: str
    state: dict[str, Any]
    metadata: dict[str, Any] = field(default_factory=dict)
    math_state_hash: str = ""
    runtime_state_hash: str = ""
    parent_checkpoint_id: str = ""
    pending_writes: list[dict[str, Any]] = field(default_factory=list)
    source: str = "node_commit"
    # Physical write order is separate from graph_version. Several nodes may
    # commit without changing the mathematical graph version.
    sequence: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @classmethod
    def from_state(
        cls,
        state: Mapping[str, Any],
        *,
        run_id: str = "",
        problem_id: str = "",
        current_node: str = "",
        next_node: str = "",
        current_step_id: str = "",
        pending_writes: list[Mapping[str, Any]] | None = None,
        parent_checkpoint_id: str = "",
        source: str = "node_commit",
    ) -> "SolveStateSnapshot":
        copied = _json_copy(dict(state), "state")
        solve_state = copied.get("solve_state") if isinstance(copied.get("solve_state"), Mapping) else copied
        metadata = copied.get("metadata", {})
        if not isinstance(metadata, Mapping):
            metadata = {}
        resolved_run_id = str(
            run_id
            or solve_state.get("run_id", "")
            or metadata.get("run_id", "")
            or solve_state.get("session_id", "")
            or "run_unknown"
        )
        resolved_problem_id = str(
            problem_id
            or solve_state.get("problem_id", "")
            or metadata.get("problem_id", "")
            or metadata.get("idx", "")
            or "problem_unknown"
        )
        version = _safe_int(solve_state.get("graph_version"), 1)
        return cls(
            checkpoint_id=f"cp_{uuid4().hex[:16]}",
            run_id=resolved_run_id,
            problem_id=resolved_problem_id,
            graph_version=max(1, version),
            current_node=str(current_node or ""),
            next_node=str(next_node or ""),
            current_step_id=str(current_step_id or solve_state.get("current_step_id", "")),
            state=copied,
            metadata=_json_copy(dict(metadata), "metadata"),
            math_state_hash=_state_hash(solve_state, MATH_STATE_FIELDS),
            runtime_state_hash=_state_hash(solve_state, RUNTIME_STATE_FIELDS),
            parent_checkpoint_id=str(parent_checkpoint_id or ""),
            pending_writes=[_json_copy(dict(item), "pending_write") for item in (pending_writes or [])],
            source=str(source or "node_commit"),
            sequence=0,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "checkpoint_id": self.checkpoint_id,
            "run_id": self.run_id,
            "problem_id": self.problem_id,
            "graph_version": self.graph_version,
            "current_node": self.current_node,
            "next_node": self.next_node,
            "current_step_id": self.current_step_id,
            "state": _json_copy(self.state, "state"),
            "metadata": _json_copy(self.metadata, "metadata"),
            "math_state_hash": self.math_state_hash,
            "runtime_state_hash": self.runtime_state_hash,
            "parent_checkpoint_id": self.parent_checkpoint_id,
            "pending_writes": _json_copy(self.pending_writes, "pending_writes"),
            "source": self.source,
            "sequence": self.sequence,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "SolveStateSnapshot":
        data = dict(value)
        return cls(
            checkpoint_id=str(data.get("checkpoint_id") or ""),
            run_id=str(data.get("run_id") or ""),
            problem_id=str(data.get("problem_id") or ""),
            graph_version=_safe_int(data.get("graph_version"), 1),
            current_node=str(data.get("current_node") or ""),
            next_node=str(data.get("next_node") or ""),
            current_step_id=str(data.get("current_step_id") or ""),
            state=_json_copy(data.get("state", {}), "state"),
            metadata=_json_copy(data.get("metadata", {}), "metadata"),
            math_state_hash=str(data.get("math_state_hash") or ""),
            runtime_state_hash=str(data.get("runtime_state_hash") or ""),
            parent_checkpoint_id=str(data.get("parent_checkpoint_id") or ""),
            pending_writes=_json_copy(data.get("pending_writes", []), "pending_writes"),
            source=str(data.get("source") or "node_commit"),
            sequence=_safe_int(data.get("sequence"), 0),
            created_at=str(data.get("created_at") or ""),
        )


SolveCheckpoint = SolveStateSnapshot


class LocalCheckpointStore:
    """In-memory or JSONL-backed checkpointer scoped by local run identity."""

    def __init__(self, root: str | Path | None = None, *, retention: int = 128) -> None:
        self.root = Path(root) if root is not None else None
        self.retention = max(1, int(retention))
        self._records: dict[str, list[SolveStateSnapshot]] = {}
        self._lock = RLock()
        if self.root is not None:
            self.root.mkdir(parents=True, exist_ok=True)

    def save(self, snapshot: SolveStateSnapshot) -> SolveStateSnapshot:
        if not isinstance(snapshot, SolveStateSnapshot):
            raise TypeError("save expects SolveStateSnapshot")
        _json_copy(snapshot.to_dict(), "checkpoint")
        with self._lock:
            records = self._load_records(snapshot.run_id)
            latest_graph_version = max((item.graph_version for item in records), default=0)
            if snapshot.graph_version < latest_graph_version:
                # A delayed request from an older graph may still finish, but
                # it must never become the recoverable latest state.
                return records[-1] if records else snapshot
            if snapshot.sequence <= 0:
                snapshot = replace(
                    snapshot,
                    sequence=max((item.sequence for item in records), default=0) + 1,
                )
            records = [item for item in records if item.checkpoint_id != snapshot.checkpoint_id]
            records.append(snapshot)
            records.sort(key=_checkpoint_sort_key)
            records = records[-self.retention :]
            self._records[snapshot.run_id] = records
            self._persist(snapshot.run_id, records)
        return snapshot

    def save_state(self, state: Mapping[str, Any], **kwargs: Any) -> SolveStateSnapshot:
        snapshot = SolveStateSnapshot.from_state(state, **kwargs)
        return self.save(snapshot)

    def save_pending_write(
        self,
        state: Mapping[str, Any],
        *,
        node: str,
        update: Mapping[str, Any],
        **kwargs: Any,
    ) -> SolveStateSnapshot:
        pending_value = kwargs.pop("pending_writes", []) or []
        if isinstance(pending_value, Mapping):
            pending_list = [dict(pending_value)]
        else:
            pending_list = [dict(item) for item in pending_value if isinstance(item, Mapping)]
        pending_list.append({"node": str(node), "update": _json_copy(dict(update), "pending_update")})
        return self.save_state(
            state,
            current_node=node,
            pending_writes=pending_list,
            source="pending_write",
            **kwargs,
        )

    def load_latest(self, run_id: str) -> SolveStateSnapshot | None:
        with self._lock:
            records = self._load_records(str(run_id))
            return records[-1] if records else None

    def load_version(self, run_id: str, graph_version: int) -> SolveStateSnapshot | None:
        version = int(graph_version)
        with self._lock:
            return next(
                (item for item in self._load_records(str(run_id)) if item.graph_version == version),
                None,
            )

    def list_versions(self, run_id: str) -> list[int]:
        with self._lock:
            return [item.graph_version for item in self._load_records(str(run_id))]

    def list_snapshots(self, run_id: str) -> list[SolveStateSnapshot]:
        with self._lock:
            return list(self._load_records(str(run_id)))

    def restore_latest(self, run_id: str) -> dict[str, Any] | None:
        snapshot = self.load_latest(run_id)
        return deepcopy(snapshot.state) if snapshot is not None else None

    def _load_records(self, run_id: str) -> list[SolveStateSnapshot]:
        if run_id in self._records:
            return list(self._records[run_id])
        if self.root is None:
            self._records[run_id] = []
            return []
        path = self._path(run_id)
        if not path.exists():
            self._records[run_id] = []
            return []
        records: list[SolveStateSnapshot] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                records.append(SolveStateSnapshot.from_dict(json.loads(line)))
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
        records.sort(key=_checkpoint_sort_key)
        self._records[run_id] = records[-self.retention :]
        return list(self._records[run_id])

    def _persist(self, run_id: str, records: list[SolveStateSnapshot]) -> None:
        if self.root is None:
            return
        path = self._path(run_id)
        temp = path.with_suffix(path.suffix + ".tmp")
        payload = "".join(json.dumps(item.to_dict(), ensure_ascii=False, sort_keys=True) + "\n" for item in records)
        temp.write_text(payload, encoding="utf-8")
        temp.replace(path)

    def _path(self, run_id: str) -> Path:
        token = hashlib.sha256(str(run_id).encode("utf-8")).hexdigest()[:24]
        return self.root / f"{_safe_filename(run_id)}_{token}.jsonl"  # type: ignore[operator]


def _state_hash(state: Mapping[str, Any], keys: set[str] | frozenset[str]) -> str:
    payload = {key: state.get(key) for key in sorted(keys) if key in state}
    return hashlib.sha256(_json_bytes(payload)).hexdigest()


def _checkpoint_sort_key(snapshot: SolveStateSnapshot) -> tuple[int, str, int, str]:
    """Order same-version snapshots by commit semantics, not random UUID.

    A node boundary and its pending write can share the same timestamp on
    fast local runs. Pending writes must remain the recoverable latest record;
    final commits supersede both. The checkpoint id is only a deterministic
    last tie-breaker.
    """

    if snapshot.sequence > 0:
        return (snapshot.sequence, "", 0, snapshot.checkpoint_id)
    source_rank = {
        "node_boundary": 0,
        "node_commit": 1,
        "pending_write": 2,
        "final_commit": 3,
        "workflow_error": 4,
    }.get(snapshot.source, 1)
    return (snapshot.graph_version, snapshot.created_at, source_rank, snapshot.checkpoint_id)


def _json_copy(value: Any, field_name: str) -> Any:
    try:
        return json.loads(json.dumps(value, ensure_ascii=False, sort_keys=True))
    except (TypeError, ValueError) as exc:
        raise CheckpointSerializationError(f"{field_name} is not JSON serializable: {exc}") from exc


def _json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _safe_filename(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value or "run"))[:80] or "run"


__all__ = [
    "CheckpointSerializationError",
    "LocalCheckpointStore",
    "SolveCheckpoint",
    "SolveStateSnapshot",
]
