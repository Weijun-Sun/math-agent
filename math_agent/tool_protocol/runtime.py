"""In-process Tool Protocol runtime with idempotent execution and artifacts."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from typing import Any, Mapping

from .errors import ToolInvariantError, ToolProtocolError
from .models import (
    LocalToolCallRequest,
    LocalToolCallResult,
    ToolArtifact,
    ToolContent,
    ToolEvent,
    ToolTransaction,
)
from .registry import LocalToolRegistry
from .schema import validate_json_schema


def _non_empty(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, (str, list, tuple, dict, set)):
        return bool(value)
    return True


def canonical_idempotency_key(request: LocalToolCallRequest) -> str:
    meta = request.meta
    payload = {
        "problem_id": str(meta.get("problem_id") or ""),
        "step_id": str(meta.get("step_id") or ""),
        "attempt_id": str(meta.get("attempt_id") or ""),
        "name": request.name,
        "arguments": request.arguments,
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class LocalToolRuntime:
    """Execute registered tools only after deterministic validation.

    The runtime owns protocol records, not mathematical truth.  The caller may
    inspect `artifacts` and pass them to an independent verifier/admission gate.
    """

    def __init__(self, registry: LocalToolRegistry) -> None:
        self.registry = registry
        self.transactions: dict[str, ToolTransaction] = {}
        self.artifacts: dict[str, ToolArtifact] = {}
        self._by_idempotency: dict[str, str] = {}
        self.events: list[ToolEvent] = []
        self.execution_count = 0
        self.current_graph_version = 0

    def set_graph_version(self, version: int) -> None:
        self.current_graph_version = max(self.current_graph_version, int(version))

    def execute(self, raw_request: Mapping[str, Any] | LocalToolCallRequest) -> LocalToolCallResult:
        request, definition = self.validate_only(raw_request)
        self._record("TOOL_CALL_RECEIVED", request=request)
        key = canonical_idempotency_key(request)
        existing_id = self._by_idempotency.get(key)
        if existing_id:
            existing = self.transactions[existing_id]
            if existing.status in {"MATERIALIZED", "CONSUMED"}:
                artifact = self.artifacts[existing.artifact_id]
                return self._success_result(request, artifact.raw_result, existing, cached=True)
            raise ToolProtocolError("DUPLICATE_CALL", "equivalent tool call is already in flight", details={"transaction_id": existing_id})

        transaction_id = f"tx_{key[:24]}"
        transaction = ToolTransaction(transaction_id, key, request)
        self.transactions[transaction_id] = transaction
        self._by_idempotency[key] = transaction_id
        transaction.transition("VALIDATED")
        self._record("TOOL_CALL_VALIDATED", request=request, transaction=transaction)
        transaction.transition("EXECUTING")
        self._record("TOOL_EXECUTION_STARTED", request=request, transaction=transaction)
        self.execution_count += 1
        try:
            raw_result = definition.executor(**request.arguments)  # type: ignore[misc]
        except Exception as exc:
            transaction.error_code = "TOOL_EXECUTION_ERROR"
            transaction.transition("FAILED")
            self._record("TOOL_EXECUTION_FAILED", request=request, transaction=transaction, details={"error_code": transaction.error_code})
            return LocalToolCallResult.failure(request, "TOOL_EXECUTION_ERROR", f"{type(exc).__name__}: {exc}", retryable=True, meta={"transaction_id": transaction_id})

        if not _non_empty(raw_result):
            transaction.error_code = "TOOL_EXECUTION_ERROR"
            transaction.transition("FAILED")
            self._record("TOOL_EXECUTION_FAILED", request=request, transaction=transaction, details={"error_code": transaction.error_code})
            return LocalToolCallResult.failure(request, "TOOL_EXECUTION_ERROR", "tool returned an empty result", meta={"transaction_id": transaction_id})
        if definition.output_schema is not None:
            try:
                validate_json_schema(raw_result, definition.output_schema, path="structured_content")
            except ToolProtocolError as exc:
                transaction.error_code = "OUTPUT_SCHEMA_VIOLATION"
                transaction.transition("FAILED")
                self._record("TOOL_RESULT_REJECTED", request=request, transaction=transaction, details={"error_code": transaction.error_code})
                return LocalToolCallResult.failure(request, "OUTPUT_SCHEMA_VIOLATION", exc.message, meta={"transaction_id": transaction_id})

        transaction.raw_result = deepcopy(raw_result)
        transaction.transition("SUCCEEDED")
        artifact_id = f"artifact_{transaction_id[3:]}"
        transaction.artifact_id = artifact_id
        try:
            artifact = ToolArtifact(
                artifact_id=artifact_id,
                transaction_id=transaction_id,
                request_id=request.request_id,
                tool_call_id=request.tool_call_id,
                name=request.name,
                raw_result=deepcopy(raw_result),
            )
            # Force the same JSON boundary here as at serialization time. A
            # successful callable result that cannot be materialized is fatal.
            artifact.to_dict()
        except Exception as exc:
            transaction.error_code = "HARNESS_INVARIANT_VIOLATION"
            raise ToolInvariantError(
                f"successful tool result could not be materialized: {exc}",
                details={"transaction_id": transaction_id, "tool_name": request.name},
            ) from exc
        self.artifacts[artifact_id] = artifact
        transaction.transition("MATERIALIZED")
        self._record("TOOL_ARTIFACT_CREATED", request=request, transaction=transaction, artifact=artifact)
        return self._success_result(request, raw_result, transaction, cached=False)

    def validate_only(
        self,
        raw_request: Mapping[str, Any] | LocalToolCallRequest,
    ) -> tuple[LocalToolCallRequest, Any]:
        """Validate a request without creating a transaction or executing it."""
        request = raw_request if isinstance(raw_request, LocalToolCallRequest) else LocalToolCallRequest.from_mapping(raw_request)
        try:
            definition = self.registry.get(request.name)
            self._validate_request_state(request)
            validate_json_schema(request.arguments, definition.input_schema, path="arguments")
        except ToolProtocolError as exc:
            self._record("TOOL_CALL_REJECTED", request=request, details=exc.to_dict())
            raise
        return request, definition

    def call(self, raw_request: Mapping[str, Any] | LocalToolCallRequest) -> LocalToolCallResult:
        """MCP-style name for one local `tools/call` operation."""
        return self.execute(raw_request)

    def context_for(self, *, problem_id: str, step_id: str) -> list[dict[str, Any]]:
        """Return explicit Artifact references for the next solver context."""
        result: list[dict[str, Any]] = []
        for artifact in self.artifacts.values():
            transaction = self.transactions.get(artifact.transaction_id)
            if transaction is None or transaction.request.meta.get("problem_id") != problem_id:
                continue
            if transaction.request.meta.get("step_id") != step_id:
                continue
            result.append({
                "artifact_id": artifact.artifact_id,
                "transaction_id": artifact.transaction_id,
                "tool_call_id": artifact.tool_call_id,
                "name": artifact.name,
                "raw_result": deepcopy(artifact.raw_result),
                "status": artifact.status,
                "usable_as_premise": False,
            })
        return result

    def consume(self, artifact_id: str) -> None:
        """Mark one materialized artifact as consumed without changing its data."""
        artifact = self.artifacts.get(str(artifact_id or ""))
        if artifact is None:
            raise ToolProtocolError("INVALID_REQUEST", f"unknown artifact: {artifact_id}")
        transaction = self.transactions[artifact.transaction_id]
        transaction.transition("CONSUMED")
        self._record("TOOL_ARTIFACT_CONSUMED", request=transaction.request, transaction=transaction, artifact=artifact)

    def _validate_request_state(self, request: LocalToolCallRequest) -> None:
        allowed_tools = request.meta.get("allowed_tools")
        if isinstance(allowed_tools, list) and request.name not in {str(item) for item in allowed_tools}:
            raise ToolProtocolError("TOOL_NOT_ALLOWED", f"tool is not enabled for this request: {request.name}")
        disabled_tools = request.meta.get("disabled_tools")
        if isinstance(disabled_tools, list) and request.name in {str(item) for item in disabled_tools}:
            raise ToolProtocolError("TOOL_NOT_ALLOWED", f"tool is disabled for this request: {request.name}")
        graph_version = request.meta.get("graph_version")
        if graph_version is not None:
            try:
                request_version = int(graph_version)
            except (TypeError, ValueError) as exc:
                raise ToolProtocolError("INVALID_REQUEST", "meta.graph_version must be an integer") from exc
            if request_version < self.current_graph_version:
                self._record("TOOL_CALL_REJECTED", request=request, details={"error_code": "STALE_GRAPH_VERSION"})
                raise ToolProtocolError("STALE_GRAPH_VERSION", "tool request was based on an older graph version", details={"request_version": request_version, "current_version": self.current_graph_version})

    def _record(
        self,
        event_type: str,
        *,
        request: LocalToolCallRequest | None = None,
        transaction: ToolTransaction | None = None,
        artifact: ToolArtifact | None = None,
        details: Mapping[str, Any] | None = None,
    ) -> None:
        self.events.append(
            ToolEvent(
                event_type=event_type,
                request_id=request.request_id if request else "",
                tool_call_id=request.tool_call_id if request else "",
                transaction_id=transaction.transaction_id if transaction else "",
                artifact_id=artifact.artifact_id if artifact else (transaction.artifact_id if transaction else ""),
                status=transaction.status if transaction else "",
                details=dict(details or {}),
            )
        )

    @staticmethod
    def _success_result(request: LocalToolCallRequest, raw_result: Any, transaction: ToolTransaction, *, cached: bool) -> LocalToolCallResult:
        return LocalToolCallResult.success(
            request,
            structured_content=raw_result,
            content=(ToolContent(text=str(raw_result)),),
            result_type="structured_result",
            meta={
                "transaction_id": transaction.transaction_id,
                "artifact_id": transaction.artifact_id,
                "idempotency_key": transaction.idempotency_key,
                "cached": cached,
            },
        )
