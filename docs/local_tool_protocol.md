# Local Tool Protocol v1

## Purpose

This protocol is the in-process harness boundary between a controller and a
local mathematical tool. It follows the useful MCP ideas of explicit tool
discovery, structured calls, schema validation and separate tool results while
remaining a local Python API.

## Request

```json
{
  "request_id": "req-1",
  "tool_call_id": "call-1",
  "name": "determinant",
  "arguments": {"matrix": [[1, 0], [0, 1]]},
  "meta": {
    "problem_id": "p-1",
    "step_id": "s-1",
    "attempt_id": "a-1",
    "graph_version": 3,
    "idempotency_key": "sha256..."
  }
}
```

`name` and `arguments` are the only model-controlled execution fields. The
request must contain a JSON object for arguments. No top-level `tool_choice` is
part of this protocol.

## Result

```json
{
  "request_id": "req-1",
  "tool_call_id": "call-1",
  "name": "determinant",
  "is_error": false,
  "content": [{"type": "text", "text": "1"}],
  "structured_content": {"value": 1},
  "result_type": "structured_result",
  "meta": {"transaction_id": "tx-1", "artifact_id": "art-1"}
}
```

Execution errors use the same result envelope with `is_error=true` and an
error object in `meta`. Protocol errors use `ToolProtocolError` and do not
invoke a tool.

## Lifecycle

```text
CREATED -> VALIDATED -> EXECUTING -> SUCCEEDED -> MATERIALIZED -> CONSUMED
                                      \-> FAILED
```

`SUCCEEDED` without a non-empty raw result and Artifact is a fatal harness
invariant violation. A result is a candidate Artifact only; it is never a Fact
by implication.

## Validation order

1. Request shape and strict JSON-compatible values.
2. Tool exists in the registry and is exposed for the current request.
3. Input schema and output schema.
4. Permission, graph version and idempotency checks.
5. Executor invocation.
6. Result normalization and Artifact materialization.

No prompt instruction is a substitute for these checks.

## Error contract

| Code | Layer | Executor called | Math replan |
| --- | --- | ---: | ---: |
| `INVALID_REQUEST` | protocol | no | no |
| `INVALID_ARGUMENTS` | protocol | no | no |
| `UNKNOWN_TOOL` | protocol | no | no |
| `TOOL_NOT_ALLOWED` | protocol | no | no |
| `OUTPUT_SCHEMA_VIOLATION` | protocol/result | no Artifact | no |
| `DUPLICATE_CALL` | runtime | no second call | no |
| `STALE_GRAPH_VERSION` | runtime | no state overwrite | no |
| `TOOL_EXECUTION_ERROR` | execution | yes | no |
| `TOOL_TIMEOUT` | execution | yes | no |
| `RATE_LIMIT` | execution | yes or provider-defined | no |
| `MATERIALIZATION_ERROR` | harness | result retained in error record | no |
| `HARNESS_INVARIANT_VIOLATION` | harness | stop immediately | no |

All error records include `error_code`, `message`, `retryable`, `affects_math_state`
and `replan_allowed`. Runtime failures may change runtime counters, but never
delete or reject existing mathematical facts.
