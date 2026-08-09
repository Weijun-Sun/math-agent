# LangGraph Runtime Migration Report

## Before

- The graph topology was explicit, but state persistence was not connected to
  a recoverable run identity.
- Several nodes returned full mutable dictionaries and the practical reducer
  contract was implicit.
- `graph_version` could be overwritten by the mathematical Solve Graph
  version.
- Context construction was split between the runtime compatibility layer and
  legacy reasoning prompt builders.
- A workflow exception fell directly to `UNKNOWN` without first recording a
  runtime-only failure against the last valid state.

## After

- Every workflow node is wrapped by a local commit boundary.
- State updates are reduced by channel semantics, then checkpointed as a
  replayable pending write.
- Runtime graph version and mathematical graph version are separate.
- Stale node results cannot overwrite a newer committed version.
- Context views filter inactive evidence and remain bounded and role-specific.
- Workflow failures are recorded as runtime errors after restoring the latest
  checkpoint; mathematical facts and artifacts are retained.
- The official `solve(problem, metadata) -> dict` entry contract is unchanged.

## Migration Status

### Migrated

- Canonical state projections and identity normalization
- Reducer boundary and monotonic commit version
- Local JSON/JSONL checkpoint and pending-write replay
- Runtime context object and role-specific ContextBuilder
- General, proof and extraction graph node wrappers
- Runtime error isolation and stale-result rejection

### Compatibility Layer Still Present

- Legacy node functions still construct full `solve_state` dictionaries.
- `progress_context` still formats older prompt payloads for existing model
  prompts.
- The mathematical Solve Graph remains the domain ledger; it is not replaced
  by generic LangGraph messages.

### Deliberately Not Added

- Remote persistence, LangSmith, embeddings, human-in-the-loop interrupts,
  parallel graph fan-out, and external vector stores.

## Remaining Risks

The legacy prompt builders should be migrated incrementally to consume the
typed runtime views directly. That migration should happen after each role's
golden-path and protocol tests are in place; deleting them now would increase
the risk of changing mathematical prompting and answer coverage at the same
time as state infrastructure.
