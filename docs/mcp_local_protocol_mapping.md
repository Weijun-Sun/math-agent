# MCP to Local Tool Protocol Mapping

The implementation is MCP-inspired, not a network MCP implementation.

| MCP concept | Local equivalent | Rule |
| --- | --- | --- |
| `tools/list` | `LocalToolRegistry.list_tools()` | The registry is the single source of tool definitions. |
| Tool definition | `LocalToolDefinition` | Includes name, title, description, input schema, output schema, annotations and metadata. |
| `tools/call` params | `LocalToolCallRequest` | Only name, arguments and explicit request identifiers are accepted. |
| Tool result | `LocalToolCallResult` | Contains content, optional structured content, result type and `is_error`. |
| Protocol error | `ToolProtocolError` | Raised before execution; no callable is invoked. |
| Execution error | `is_error=true` result | The call was valid, but the callable failed or returned an execution error. |
| MCP metadata | `meta` | Trace and local execution metadata are explicit and non-secret. |
| Stateless request | Explicit problem/step/attempt ids | No hidden connection or conversation state is required for deduplication. |
| Cancellation / timeout | Runtime policy hook | Local harness policy; no transport notification is implied. |

## Deliberate non-MCP extensions

- `ToolTransaction` records lifecycle and idempotency.
- `ToolArtifact` records raw candidate evidence.
- `problem_id`, `step_id`, `attempt_id` and `graph_version` bind a result to the
  mathematical solve graph.
- Artifact admission and Fact Ledger operations remain outside the tool
  protocol.
- Controller actions such as `submit_step_result`, `submit_answer`, `stop` and
  `request_reroute` remain project Actions. They are not disguised as tool
  calls.

## Error rule

Schema, unknown-tool, permission and request-shape failures are protocol errors.
They stop before execution. A callable exception, timeout or business-level
failure is an execution result with `is_error=true`. Neither category is a
mathematical contradiction and neither is allowed to trigger mathematical
replanning.

## Tool definition requirements

Every exposed definition must have:

- stable `name`;
- concise `title` and actionable `description`;
- object-valued `input_schema`;
- object-valued `output_schema` when structured output is promised;
- annotations that do not grant authority or imply correctness;
- local metadata such as capability, timeout and execution mode.

The model may propose a call, but only the local registry and runtime can
execute it.
