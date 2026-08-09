# Local Math Agent Runtime

This project uses LangGraph `StateGraph` for the in-process topology and a
small local runtime for the semantics that must work in the offline contest
runner. The injected Intern-compatible client receives only provider-supported
request fields; state, checkpoints, memory, recovery, and context selection
remain local Python concerns.

## Canonical State

`OpenAIMathGraphState.solve_state` is the compatibility envelope for the one
canonical `SolveState`. Existing flat fields remain available to legacy nodes,
but reducer boundaries regenerate three projections:

- `math_state`: problem specification, obligations, plan, steps, artifacts,
  facts, failed methods, solution graph, and best candidates.
- `runtime_state`: node/request counters, errors, budgets, timeouts, and
  execution status.
- `context_state`: loaded skills/tools, context version and context policy.

`problem_id`, `run_id`, and `original_problem` are identity fields. The local
`graph_version` is the checkpoint/state-commit version. The mathematical
Solve Graph version stays in `solution_graph.version` and must not overwrite
the runtime version.

## Node and Commit Model

The compiled graph remains the workflow topology. Every logged node follows:

```text
committed state -> node callback -> normalized StateUpdate
                 -> channel reducer -> versioned commit -> pending checkpoint
```

`LocalWorkflowRuntime.commit_node_result()` is the local commit boundary. It
accepts legacy full-state node results while applying append-only and mapping
channel semantics through `reduce_solve_state()`. It increments
`graph_version` exactly once and emits a `state_committed` event. Nodes do not
choose the next node; conditional edges and their deterministic policies do.

## Reducers

Identity fields are immutable. Event/history and failed-method channels are
append-deduplicated. Ledgers and transaction maps are merged. Scalar execution
fields are replaced. Runtime errors are recorded in runtime channels and are
not permitted to mutate mathematical channels. Mathematical artifacts and
facts are retained with lifecycle status instead of being physically deleted.

## Checkpoints and Recovery

`LocalCheckpointStore` writes JSON-compatible `SolveStateSnapshot` records in
memory or JSONL. A snapshot contains run/problem identity, node position,
current step, graph version, math/runtime hashes, parent metadata and pending
writes. The wrapper stores a node-boundary snapshot before execution and a
replayable pending write after the reducer has prepared the commit.

On failure, the latest checkpoint is restored. If it contains no pending write,
the recorded failing node is retried once. If it contains a pending write, the
write is reduced first and the deterministic outgoing edge is selected, so the
completed node is not executed again. A successful tool result is therefore
not executed again merely because materialization or a later node failed.
Results carrying an older `base_graph_version` are rejected as stale.

## Context and Memory

`ContextBuilder` creates role-specific bounded views. Planner, solver,
controller, verifier and finalizer receive different payloads; the full
SolveState and runtime trace are not sent by default. Active verified/working
facts and usable artifacts are selected by step dependency, while rejected,
contradicted, superseded and archived evidence is excluded.

The local memory layers are:

1. immutable problem/constraints and root obligations;
2. active step, dependencies, facts and candidate evidence;
3. structured plan/fact/artifact history;
4. archived raw outputs and runtime diagnostics;
5. locally loaded Skills and reference metadata.

The older `progress_context` functions remain a compatibility adapter for
existing prompts. They are not a second state store; the runtime ContextBuilder
is the canonical typed view and is covered by isolation tests.

## Provider Boundary

`OpenAIModelAgent` is the model adapter. It normalizes responses and filters
request parameters against the injected client signature. At the provider
boundary the request is restricted to `model`, `messages`, `n`, `temperature`,
`top_p`, `stream`, `max_tokens`, and `tools`; legacy `thinking_mode` and
diagnostic labels are not serialized. Local `run_id`, checkpoint, memory,
runtime context and state are never sent to Intern.

## Intentionally Not Imported From LangGraph

The project does not depend on remote LangSmith tracing, remote Store,
embedding services, human interrupts, fan-out parallelism, or distributed
checkpoint backends. A single active mathematical frontier and local JSON
snapshots are more appropriate for the offline single-problem contest runner.
