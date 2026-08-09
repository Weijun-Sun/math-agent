"""Small local long-term memory store kept separate from checkpoints."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from threading import RLock
from typing import Any, Mapping


@dataclass(frozen=True)
class MemoryRecord:
    namespace: str
    key: str
    value: Any
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "namespace": self.namespace,
            "key": self.key,
            "value": _json_copy(self.value, "memory.value"),
            "metadata": _json_copy(self.metadata, "memory.metadata"),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "MemoryRecord":
        return cls(
            namespace=str(value.get("namespace") or ""),
            key=str(value.get("key") or ""),
            value=_json_copy(value.get("value"), "memory.value"),
            metadata=_json_copy(value.get("metadata", {}), "memory.metadata"),
            created_at=str(value.get("created_at") or ""),
            updated_at=str(value.get("updated_at") or ""),
        )


class LocalMemoryStore:
    """Namespace/key memory store with optional JSONL persistence.

    The store is intentionally not a checkpoint store: writes replace one
    durable memory item, while SolveState snapshots remain immutable history.
    Search is a small deterministic token-overlap search suitable for offline
    routing; it is not an embedding or remote vector service.
    """

    def __init__(self, root: str | Path | None = None) -> None:
        self.root = Path(root) if root is not None else None
        self._records: dict[tuple[str, str], MemoryRecord] = {}
        self._lock = RLock()
        if self.root is not None:
            self.root.mkdir(parents=True, exist_ok=True)
            self._load()

    def put(
        self,
        namespace: str,
        key: str,
        value: Any,
        *,
        metadata: Mapping[str, Any] | None = None,
    ) -> MemoryRecord:
        ns, item_key = _identity(namespace, key)
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            previous = self._records.get((ns, item_key))
            record = MemoryRecord(
                namespace=ns,
                key=item_key,
                value=_json_copy(value, "memory.value"),
                metadata=_json_copy(dict(metadata or {}), "memory.metadata"),
                created_at=previous.created_at if previous else now,
                updated_at=now,
            )
            self._records[(ns, item_key)] = record
            self._persist()
            return deepcopy(record)

    def get(self, namespace: str, key: str) -> MemoryRecord | None:
        with self._lock:
            record = self._records.get(_identity(namespace, key))
            return deepcopy(record) if record else None

    def delete(self, namespace: str, key: str) -> bool:
        with self._lock:
            removed = self._records.pop(_identity(namespace, key), None) is not None
            if removed:
                self._persist()
            return removed

    def list(self, namespace: str = "") -> list[MemoryRecord]:
        ns = str(namespace or "").strip()
        with self._lock:
            values = [record for record in self._records.values() if not ns or record.namespace == ns]
            return deepcopy(sorted(values, key=lambda item: (item.namespace, item.key)))

    def search(self, namespace: str, query: str, *, limit: int = 8) -> list[MemoryRecord]:
        tokens = _tokens(query)
        candidates = self.list(namespace)
        scored: list[tuple[int, str, MemoryRecord]] = []
        for record in candidates:
            haystack = _tokens(json.dumps(record.to_dict(), ensure_ascii=False, default=str))
            score = len(tokens.intersection(haystack))
            if score:
                scored.append((score, record.updated_at, record))
        scored.sort(key=lambda item: (-item[0], item[1], item[2].key))
        return [record for _, _, record in scored[: max(0, int(limit))]]

    def _load(self) -> None:
        path = self._path()
        if not path.exists():
            return
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                record = MemoryRecord.from_dict(json.loads(line))
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
            if record.namespace and record.key:
                self._records[(record.namespace, record.key)] = record

    def _persist(self) -> None:
        if self.root is None:
            return
        path = self._path()
        temp = path.with_suffix(path.suffix + ".tmp")
        payload = "".join(
            json.dumps(record.to_dict(), ensure_ascii=False, sort_keys=True) + "\n"
            for record in self.list()
        )
        temp.write_text(payload, encoding="utf-8")
        temp.replace(path)

    def _path(self) -> Path:
        assert self.root is not None
        token = hashlib.sha256(str(self.root).encode("utf-8")).hexdigest()[:16]
        return self.root / f"memory_{token}.jsonl"


def _identity(namespace: str, key: str) -> tuple[str, str]:
    ns, item_key = str(namespace or "").strip(), str(key or "").strip()
    if not ns or not item_key:
        raise ValueError("memory namespace and key are required")
    return ns, item_key


def _tokens(value: Any) -> set[str]:
    return {token for token in "".join(ch.lower() if ch.isalnum() else " " for ch in str(value)).split() if len(token) > 1}


def _json_copy(value: Any, field_name: str) -> Any:
    try:
        return json.loads(json.dumps(value, ensure_ascii=False, sort_keys=True))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be JSON serializable: {exc}") from exc


__all__ = ["LocalMemoryStore", "MemoryRecord"]
