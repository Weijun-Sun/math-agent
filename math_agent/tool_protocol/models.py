"""Typed local representations of MCP-like tool messages and records."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .errors import ToolProtocolError


JsonObject = dict[str, Any]


def _copy_json(value: Any, *, field_name: str) -> Any:
    try:
        encoded = json.dumps(value, ensure_ascii=False, sort_keys=True)
        return json.loads(encoded)
    except (TypeError, ValueError) as exc:
        raise ToolProtocolError(
            "INVALID_REQUEST",
            f"{field_name} must contain JSON-compatible values: {exc}",
        ) from exc


def _object(value: Any, *, field_name: str) -> JsonObject:
    if not isinstance(value, Mapping):
        raise ToolProtocolError(
            "INVALID_REQUEST",
            f"{field_name} must be an object",
        )
    copied = _copy_json(dict(value), field_name=field_name)
    if not isinstance(copied, dict):
        raise ToolProtocolError("INVALID_REQUEST", f"{field_name} must be an object")
    return copied


@dataclass(frozen=True)
class ToolContent:
    type: str = "text"
    text: str = ""
    data: Any = None

    def to_dict(self) -> JsonObject:
        value: JsonObject = {"type": self.type}
        if self.text:
            value["text"] = self.text
        if self.data is not None:
            value["data"] = _copy_json(self.data, field_name="content.data")
        return value


@dataclass(frozen=True)
class LocalToolDefinition:
    name: str
    title: str
    description: str
    input_schema: JsonObject
    output_schema: JsonObject | None = None
    annotations: JsonObject = field(default_factory=dict)
    meta: JsonObject = field(default_factory=dict)
    executor: Callable[..., Any] | None = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        name = str(self.name or "").strip()
        if not name:
            raise ValueError("tool definition name cannot be empty")
        if not isinstance(self.input_schema, Mapping):
            raise ValueError("tool definition input_schema must be an object")
        if self.output_schema is not None and not isinstance(self.output_schema, Mapping):
            raise ValueError("tool definition output_schema must be an object")

    def to_dict(self, *, include_executor: bool = False) -> JsonObject:
        value: JsonObject = {
            "name": self.name,
            "title": self.title or self.name,
            "description": self.description,
            "inputSchema": _copy_json(dict(self.input_schema), field_name="inputSchema"),
            "annotations": _copy_json(self.annotations, field_name="annotations"),
            "_meta": _copy_json(self.meta, field_name="meta"),
        }
        if self.output_schema is not None:
            value["outputSchema"] = _copy_json(self.output_schema, field_name="outputSchema")
        if include_executor:
            value["executor"] = self.executor
        return value


@dataclass(frozen=True)
class LocalToolCallRequest:
    request_id: str
    tool_call_id: str
    name: str
    arguments: JsonObject
    meta: JsonObject = field(default_factory=dict)

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "LocalToolCallRequest":
        if not isinstance(value, Mapping):
            raise ToolProtocolError("INVALID_REQUEST", "tool call must be an object")
        supported = {"request_id", "id", "tool_call_id", "name", "tool_name", "arguments", "meta"}
        unknown = sorted(set(value).difference(supported))
        if unknown:
            raise ToolProtocolError(
                "INVALID_REQUEST",
                f"unsupported tool call fields: {', '.join(str(item) for item in unknown)}",
            )
        name = str(value.get("name") or value.get("tool_name") or "").strip()
        if not name:
            raise ToolProtocolError("INVALID_REQUEST", "tool call requires name")
        request_id = str(value.get("request_id") or value.get("id") or "").strip()
        if not request_id:
            raise ToolProtocolError("INVALID_REQUEST", "tool call requires request_id")
        tool_call_id = str(value.get("tool_call_id") or request_id).strip()
        return cls(
            request_id=request_id,
            tool_call_id=tool_call_id,
            name=name,
            arguments=_object(value.get("arguments"), field_name="arguments"),
            meta=_object(value.get("meta", {}), field_name="meta"),
        )

    def to_dict(self) -> JsonObject:
        return {
            "request_id": self.request_id,
            "tool_call_id": self.tool_call_id,
            "name": self.name,
            "arguments": _copy_json(self.arguments, field_name="arguments"),
            "meta": _copy_json(self.meta, field_name="meta"),
        }


@dataclass(frozen=True)
class LocalToolCallResult:
    request_id: str
    tool_call_id: str
    name: str
    is_error: bool
    content: tuple[ToolContent, ...] = ()
    structured_content: Any = None
    result_type: str = ""
    meta: JsonObject = field(default_factory=dict)

    @classmethod
    def success(
        cls,
        request: LocalToolCallRequest,
        *,
        structured_content: Any,
        content: tuple[ToolContent, ...] = (),
        result_type: str = "",
        meta: Mapping[str, Any] | None = None,
    ) -> "LocalToolCallResult":
        return cls(
            request_id=request.request_id,
            tool_call_id=request.tool_call_id,
            name=request.name,
            is_error=False,
            content=tuple(content),
            structured_content=_copy_json(structured_content, field_name="structured_content"),
            result_type=result_type,
            meta=_object(meta or {}, field_name="meta"),
        )

    @classmethod
    def failure(
        cls,
        request: LocalToolCallRequest,
        error_code: str,
        message: str,
        *,
        retryable: bool = False,
        meta: Mapping[str, Any] | None = None,
    ) -> "LocalToolCallResult":
        result_meta = _object(meta or {}, field_name="meta")
        result_meta["error"] = {
            "error_code": str(error_code or "TOOL_EXECUTION_ERROR").upper(),
            "message": str(message or "tool execution failed"),
            "retryable": bool(retryable),
            "affects_math_state": False,
            "replan_allowed": False,
        }
        return cls(
            request_id=request.request_id,
            tool_call_id=request.tool_call_id,
            name=request.name,
            is_error=True,
            content=(ToolContent(text=str(message or "tool execution failed")),),
            result_type="error",
            meta=result_meta,
        )

    def to_dict(self) -> JsonObject:
        value: JsonObject = {
            "request_id": self.request_id,
            "tool_call_id": self.tool_call_id,
            "name": self.name,
            "isError": self.is_error,
            "content": [item.to_dict() for item in self.content],
            "resultType": self.result_type,
            "_meta": _copy_json(self.meta, field_name="meta"),
        }
        if self.structured_content is not None:
            value["structuredContent"] = _copy_json(
                self.structured_content,
                field_name="structured_content",
            )
        return value


@dataclass
class ToolTransaction:
    transaction_id: str
    idempotency_key: str
    request: LocalToolCallRequest
    status: str = "CREATED"
    raw_result: Any = None
    artifact_id: str = ""
    error_code: str = ""
    status_history: list[str] = field(default_factory=lambda: ["CREATED"])

    def transition(self, status: str) -> None:
        normalized = str(status or "").upper()
        allowed = {"CREATED", "VALIDATED", "EXECUTING", "SUCCEEDED", "MATERIALIZED", "CONSUMED", "FAILED"}
        if normalized not in allowed:
            raise ValueError(f"unsupported transaction status: {status}")
        transitions = {
            "CREATED": {"VALIDATED", "FAILED"},
            "VALIDATED": {"EXECUTING", "FAILED"},
            "EXECUTING": {"SUCCEEDED", "FAILED"},
            "SUCCEEDED": {"MATERIALIZED", "FAILED"},
            "MATERIALIZED": {"CONSUMED"},
            "CONSUMED": set(),
            "FAILED": set(),
        }
        if normalized != self.status and normalized not in transitions.get(self.status, set()):
            raise ValueError(f"invalid transaction transition: {self.status} -> {normalized}")
        self.status = normalized
        if not self.status_history or self.status_history[-1] != normalized:
            self.status_history.append(normalized)


@dataclass(frozen=True)
class ToolArtifact:
    artifact_id: str
    transaction_id: str
    request_id: str
    tool_call_id: str
    name: str
    raw_result: Any
    status: str = "candidate"
    verification_status: str = "pending"

    def to_dict(self) -> JsonObject:
        value = asdict(self)
        value["raw_result"] = _copy_json(self.raw_result, field_name="raw_result")
        return value


@dataclass(frozen=True)
class ToolEvent:
    event_type: str
    request_id: str = ""
    tool_call_id: str = ""
    transaction_id: str = ""
    artifact_id: str = ""
    status: str = ""
    details: JsonObject = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> JsonObject:
        return {
            "event_type": self.event_type,
            "request_id": self.request_id,
            "tool_call_id": self.tool_call_id,
            "transaction_id": self.transaction_id,
            "artifact_id": self.artifact_id,
            "status": self.status,
            "details": _copy_json(self.details, field_name="event.details"),
            "timestamp": self.timestamp,
        }
