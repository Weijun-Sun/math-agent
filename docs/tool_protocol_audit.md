# Local Tool / Action Protocol Audit

## Scope

This audit covers the local tool boundary used by the OpenAI-Math workflow. It
does not treat the competition client's transport as part of the local tool
protocol.

## Current chain

```text
model response
  -> model_response_adapter
  -> controller Action
  -> action_validator
  -> execute.py
  -> MathToolDispatcher
  -> tool_transactions.py
  -> tool_artifacts / tool_evidence / SolveState
```

## Findings

### A. The existing transaction layer already protects important invariants

- Tool intents are checked before registration.
- The allowed-tool set is filtered by current state and disabled tools.
- Idempotency is scoped by problem, step, attempt, tool and canonical arguments.
- A successful transaction is required to have a non-empty raw result and an
  Artifact entry.
- Model-assisted results are stored as candidate evidence and are not directly
  promoted to verified mathematical facts.
- Runtime failures are represented with `affects_math_state=false` and
  `replan_allowed=false`.

These protections should be retained, not replaced by a second implementation.

### B. Protocol responsibilities are still mixed

`MathMCPActionRequest` contains controller actions, tool calls, conclusions and
state-transition proposals. `MathToolDispatcher` contains the registry,
definition export, argument validation, caching, execution and result
normalization. This makes it difficult to prove that an invalid model response
cannot reach a real executor.

The first refactor therefore introduces a local protocol boundary with explicit
objects. Existing Action and Solver code remains compatible through adapters.

### C. The existing dispatcher cache is not a transaction protocol

The dispatcher cache is useful for deterministic tool results, but it is not a
complete cross-step transaction record. It must not be the source of truth for
problem-scoped idempotency or Artifact propagation. Those remain owned by the
transaction layer.

### D. MCP semantic distinctions that must be preserved

The local protocol must distinguish:

1. Protocol validation failure: no executor call is allowed.
2. Tool execution failure: a valid call reached the executor, and the result is
   returned with `isError=true`.
3. Candidate evidence: a successful result that is not yet a mathematical Fact.

The third category is a project extension. MCP does not decide mathematical
truth and must not be presented as doing so.

## Required invariants

- Unknown or unavailable tools are never executed.
- Malformed arguments are never executed.
- Every successful execution has raw result, result id and trace ids.
- A successful result is materialized before it can be consumed.
- Duplicate idempotency keys do not execute the underlying callable twice.
- Protocol and runtime errors do not mutate mathematical facts or trigger math
  replanning.
- A Tool Result is never a Verified Fact without a separate verifier/admission
  step.
- A stale result cannot overwrite newer graph state.

## Migration boundary

The new package under `math_agent/tool_protocol/` is deliberately local and
in-process. It does not implement JSON-RPC transport, HTTP, stdio, SSE or an MCP
server. It imports no network library and keeps the competition entry point
unchanged.
