# LangGraph to Local Math Runtime Mapping

The project uses LangGraph `StateGraph` for the current in-process topology,
but the competition runtime does not need a LangGraph persistence service. The
following local contracts adopt the semantics that matter.

| LangGraph concept | Local Math Runtime | Boundary |
| --- | --- | --- |
| State / State Schema | Canonical `SolveState` envelope | One source of truth for identity, math state, runtime state and context metadata. |
| Node | `WorkflowNode` / existing named node adapter | Input is a snapshot; output is a `StateUpdate`, not an arbitrary global mutation. |
| Edge | `Transition` | Harness-owned next-node decision. |
| Conditional edge | `TransitionPolicy` | Reads committed state and returns one registered destination. |
| Reducer | `StateReducer` | Applies channel-specific update semantics and increments graph version. |
| Checkpoint | `SolveCheckpoint` | A committed node-boundary snapshot, not every Python assignment. |
| StateSnapshot | `SolveStateSnapshot` | State plus run identity, current/next node, hashes, version and metadata. |
| `thread_id` | `run_id` plus `problem_id` | Explicit local identity, never sent to Intern. |
| Runtime context | `RuntimeContext` | Per-run dependencies, budgets, cancellation and clock; not persisted as math state. |
| Store | `MemoryStore` / `ArchiveStore` | Cross-run knowledge or archived skills; not a replacement for checkpoints. |
| MessagesState | `ContextView` | A generated, bounded view of SolveState; never the full state dump. |
| Command | `TransitionDecision` | A structured Harness proposal for the next node/state update. |
| Pending writes | `PendingNodeWrite` | Prepared node update stored before commit; replayable without rerunning a successful tool. |
| Interrupt | `BLOCKED` / `WAITING_RECOVERY` / `RETRYABLE` | Competition has no human resume channel, so only deterministic runtime states are retained. |

## LangGraph concepts adopted

1. State is explicit and schema-oriented.
2. Nodes are single-responsibility functions.
3. State changes occur through reducers at node boundaries.
4. Conditional routing is deterministic and centralized in the Harness.
5. Checkpoints are created after committed super-steps/node boundaries.
6. A run is resumable by explicit identity and checkpoint version.
7. Short-term thread state is separate from cross-run Store memory.
8. Context/messages are reconstructed from state views and bounded by policy.

## Concepts intentionally adapted

- The official model endpoint only receives provider-supported fields:
  `messages`, `tools`, `temperature`, `top_p`, `max_tokens`, `n`, `stream` and
  the project-supported thinking switch. Local runtime objects never cross
  that boundary.
- Human interrupts become typed non-human recovery statuses because the contest
  runner cannot wait for interactive input.
- Existing Solve Graph, Tool Transaction, Artifact and Fact objects remain the
  mathematical domain model. They are placed under reducer/checkpoint control,
  not replaced by generic message history.

## Checkpoint boundary

The local runtime checkpoints after a committed business node/super-step:

```text
State Vn -> Node -> PendingNodeWrite -> validate -> Reducer -> State Vn+1 -> Checkpoint
```

If a node fails before commit, Vn remains the restore point. If a tool has
already succeeded, its Tool Transaction and Artifact are reused from the
checkpoint/pending-write record and the tool is not executed a second time.
