# Agent Workflow and State Audit

## Scope

This audit covers the current OpenAI-Math workflow, SolveState, context and
recovery implementation. It compares the code with the LangGraph concepts of
StateGraph, state channels/reducers, node boundaries, conditional edges,
checkpoints, StateSnapshot, thread-scoped persistence, stores and durable
execution. The project continues to use the injected competition Client only
for model requests.

## Current workflow

The active graph is built in `workflows/general.py` and `workflows/proof.py`.
Both are real LangGraph `StateGraph` instances with START, END, named nodes and
conditional edges. The main graph currently follows this shape:

```text
START -> route -> context -> plan -> select_step
select_step -> reason / proof_reason / verify_complete / plan
reason -> reason / execute / commit_step / recover / reroute / plan / finalize
execute -> reason
commit_step -> verify_step
verify_step -> select_step / verify_complete / plan / retry paths
verify_complete -> integrate -> format_answer? -> finalize -> END
```

The proof graph adds `proof_reason`, `proof_precheck`, `proof_recover`,
`proof_fallback` and `proof_finalize`. Routing is deterministic in the Harness
after the model proposes an action, which is correct and should remain.

## Findings

### 1. Persistence is not connected to the compiled graph

`solver.py` calls `self._workflow.invoke(graph_state, config={"recursion_limit":
...})`. It does not pass a `thread_id`, and both workflow builders call
`graph.compile()` without a checkpointer. A completed or failed process has no
standard way to load its last committed graph state. The current `session_id`
is a protocol field, not a checkpointer thread configuration.

### 2. There are two state layers, but only one is treated as canonical

LangGraph receives `OpenAIMathGraphState`, whose important fields include
`problem`, `metadata`, `event_log`, `llm_context` and `solve_state`. Most math
state is nested in the large `solve_state` dictionary. This is workable for
compatibility, but there is no explicit identity, math/runtime split or
snapshot contract. Several node families read and write the nested dictionary
directly, so the actual mutation authority is distributed.

### 3. State updates do not have channel-specific reducer semantics

`merge_solve_state()` performs a shallow copy and then assigns most update
fields. Some mapping fields are merged, and LangGraph's outer `event_log` uses
`operator.add`, but there is no registry for immutable, append-only,
deduplicating, replaceable and monotonic channels. This permits accidental
replacement of fields that should be retained, such as artifacts, facts,
runtime errors or the original problem.

### 4. Node mutation is not consistently proposal-based

Several nodes copy `solve_state`, mutate counters or ledgers in place, then
return it. Examples include reasoning round counters, recovery counters,
verification status and ledgers. This means a failure halfway through a node can
leave a partially changed Python object before the next graph commit. The
existing tool transaction layer protects tool materialization, but not every
node-level mutation.

### 5. Context is a view in principle, but construction is distributed

`progress_context.py`, `reason.py`, `proof_reason.py`, `context.py` and
conversation helpers each build parts of the model input. The project already
has useful compacting and the important rule that the full SolveState should
not be stringified into every request. However, there is no single typed
PlannerView/SolverView/ControllerView/VerifierView/FinalizerView contract.
`conversation_messages` is also sometimes reset at step boundaries, which is a
valid memory policy but currently is not represented as a checkpointed context
policy.

### 6. Recovery is a workflow fallback, not checkpoint restore

`recover.py`, `proof_recover.py` and tool transaction recovery retain useful
Artifacts and facts, but `solver.py` catches a graph exception and creates an
`UNKNOWN` response. There is no last-valid-snapshot restore, pending-write
replay or stale-result guard at the node commit boundary.

### 7. Runtime and math errors are mostly separated, but the contract is not
centralized at the state reducer

The error contract and transaction layer already mark protocol/runtime failures
as non-mathematical. The remaining risk is that direct node mutations can still
change math-facing counters or planning fields before an error is classified.
The new reducer must reject runtime-only updates that attempt to delete Facts,
Artifacts, close the Root Goal or add failed mathematical methods.

## Risk ranking

1. No persistent Checkpoint/StateSnapshot means process failure loses the run.
2. Direct mutation plus shallow merge permits partial state commits.
3. Context construction is not a single deterministic projection.
4. Tool pending results are protected by the transaction layer, but pending node
   writes are not represented independently.
5. The graph has conditional edges, but transition policy and graph topology are
   split across workflow files and node-local decision helpers.

## Migration constraints

- Do not add a runtime dependency on a remote persistence service.
- Do not send `thread_id`, `state`, `checkpoint`, `store` or `runtime` to Intern.
- Do not replace the official `solve(problem, metadata)` interface.
- Do not delete the existing Solve Graph, Fact Ledger or Tool Transaction data.
- Add a local compatibility layer first, then migrate node call sites gradually.
- Every checkpoint must be JSON serializable and scoped by `run_id` and
  `problem_id`.
