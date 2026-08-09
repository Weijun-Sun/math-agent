# Local Tool Protocol Migration Report

## Implemented in v1

- Added `math_agent.tool_protocol` with explicit Definition, Call Request, Call
  Result, Registry, Runtime, Transaction and Artifact objects.
- Added deterministic JSON Schema validation for request arguments and optional
  structured output.
- Added `tools/list`-shaped discovery through `LocalToolRegistry.list_tools()`.
- Added scoped SHA-256 idempotency using problem, step, attempt, tool name and
  canonical arguments.
- Added explicit allowed/disabled tool gates and stale graph-version rejection.
- Added execution-error results with `is_error=true`; protocol errors stop before
  the executor.
- Added Artifact creation before a successful call can be consumed. A
  successful result that cannot be materialized raises
  `HARNESS_INVARIANT_VIOLATION`.
- Added an adapter from the existing `MathToolDispatcher` registry so the
  existing mathematical callable catalog is reused.
- Added a dispatcher export that never emits the unsupported top-level
  `tool_choice` field.
- Added a strict protocol precheck in `openai_math.nodes.execute` before the
  legacy Dispatcher call. The precheck validates the same registered schema and
  active-tool gate, but leaves transaction and Solve Graph mutation to the
  existing compatibility materializer.

## Deliberately retained

- The existing `execute.py` transaction layer remains the compatibility owner
  for the current Solve Graph and Fact Ledger state fields.
- Existing controller Actions are not converted into fake tools.
- The official `solve(problem, metadata)` boundary and `final_response` remain
  unchanged.

## Deliberately deferred

The existing Dispatcher is not replaced wholesale. It still owns timeout
wrapping and the current result shape, while the new protocol owns the strict
pre-execution boundary and the standalone protocol runtime. This avoids a
second state store or an accidental change to the competition solver's
`final_response` path.
