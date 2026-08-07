# Solve Graph V1

## Scope

Solve Graph V1 stabilizes Harness-owned mathematical state without changing
the Planner, Controller, Solver, or Verifier roles. LLM components submit
proposals; `SolveGraphManager` owns durable graph mutations.

The execution model is:

`Root Obligations -> Active Plan -> Step -> Attempt -> Artifact -> Fact`

Only one Step may be `ACTIVE`. Historical plans, failed attempts, and rejected
Artifacts remain queryable but cannot become premises.

## Durable objects

- **Root Obligation**: a required part of the original answer.
- **Plan / Step**: an unverified route and its local task contracts.
- **Artifact**: immutable candidate evidence from one Attempt.
- **Fact**: a verifier-approved Claim with Artifact and evidence provenance.
- **Failed Method**: a rejected method fingerprint or counterexample record.

## State rules

1. New Plan Steps always start as `pending`; a same-named Step in an older Plan
   cannot transfer completion state.
2. A suffix Replan may reuse Verified Facts, never old Step state. References
   to completed old Steps are compiled into explicit Fact IDs.
3. Graph Step identities are Plan-scoped. Artifact graph identities use the
   global `artifact_uid` after Plan V1.
4. A candidate, incomplete, uncertain, rejected, superseded, archived, or
   revoked Artifact cannot enter the Fact layer.
5. Replanning supersedes only the unverified suffix. Completed Steps and
   Verified Facts remain in history and remain available through Fact IDs.
6. Final verification checks required Root Obligations and only the Active
   Plan's proof obligations. Historical Plan obligations cannot block or close
   the current root.
7. `all_steps_completed` is insufficient while a required Root Obligation is
   open. Generic answer slots close only when the final required Step commits a
   new Verified Fact matching the extracted answer type.
8. Every manager mutation increments `graph.version` and appends a graph event
   containing `graph_version_before` and `graph_version_after`.

## Main graph events

- `ROOT_OBLIGATIONS_CREATED`
- `PLAN_CREATED`
- `STEP_ACTIVATED`
- `ATTEMPT_CREATED`
- `ARTIFACT_CREATED`
- `FACT_ADDED`
- `STEP_COMPLETED`
- `STEP_BLOCKED`
- `PLAN_SUFFIX_SUPERSEDED`
- `ROOT_OBLIGATION_CLOSED`

## Compatibility boundary

`plan_state` and `fact_ledger` remain available to existing nodes. At Step
selection, legacy Plan snapshots are deterministically reconciled into the
graph and recorded as `LEGACY_PLAN_STATE_RECONCILED`. New code should mutate
the graph through `SolveGraphManager` rather than editing graph dictionaries.
