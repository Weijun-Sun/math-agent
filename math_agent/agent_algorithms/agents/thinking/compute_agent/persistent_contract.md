# Persistent Computational Contract

`ComputeWorkflow` dispatches every task to one persistent message sequence.
The live path is direct execution: Thinking writes code, the sandbox runs it,
and only an actual execution failure can trigger a same-context patch. The retired
staged implementation is not part of the repository or production routing.

## One Deadline

The task's total budget is the minimum of 300 seconds, its configured budget,
and the caller's remaining budget. It is never reset during requests, sandbox
runs or repairs. Each request uses at most 4096 output tokens,
Thinking mode and temperature zero. Child runtime scopes retain and restore
the parent's cancellation event and deadline.

Local client requests are cooperatively bounded, including request-slot waits
and retries. Queueing consumes the task budget, not the network-request cap.
After acquiring a request slot and finishing cooldown, the SDK timeout is the
minimum of the provider cap and the unchanged task's remaining time. The outer
wall deadline still covers both queueing and transport. Explicit nonretryable
errors stop the task. An injected client without deadline support is bounded at the
caller: a late response is ignored and no overlapping retry is made. Such a
client's network operation cannot be forcibly cancelled by this module.

## One Workspace

No independent modeling or verification request is created. The initial source,
every execution, diagnostic and patch remain in the same conversation. At the
context-size ceiling the task returns unresolved rather than discarding history
or resetting the agent.

Patches apply atomically to the current source with unique exact-text anchors.
Routine full-code rewrites are rejected; structural replacements require an
explicit explanation and are recorded separately. An execution failure gets
at most one same-context repair request. A timeout asks the agent to reduce
code complexity; another execution failure reports the specific failure and
terminates compute_agent. No third repair request is made.
For source supplied with the task, preserving a helper means preserving its interface and repairing its semantics,
not keeping a broken implementation while bypassing it. External maintenance
probes test original helpers directly. Local patches are checked against the
current function interfaces and direct helper-call graph: removing an interface
or bypassing a helper is rejected atomically. A necessary structural change uses
the explicit replacement action. This conservative AST check covers direct
named calls, not dynamic aliases or full program semantics.
Edits still require strict JSON. A complete leading code mutation can be
recovered when a provider appends a duplicate serialized tool action. The
mutation is still executed; unresolved responses retain the strict single-action
contract.
For mutation JSON, the parser may restore only missing final object/list
delimiters or extract a complete object before a provider marker; it never
invents keys, edit text, code or verification. A rejected patch returns the
unchanged current source explicitly so the next patch cannot target an edit
that was never committed.

Every request remains Thinking with the configured output ceiling in the same
conversation and consumes the same lifecycle budget. The first request receives
a short direct-coding instruction. A repair request receives only the current
source, the concrete sandbox failure, and one direct repair instruction.

## Execution Result

A successful result requires current-version sandbox execution, return code zero,
no timeout, and nonempty stdout. This is an execution gate, not a mathematical
semantic verifier. The observed stdout is returned immediately; compute_agent is
not asked for a second verification review. A failed run returns no result and
gets one same-context repair opportunity.
Failures return an empty internal result and an external COMPUTE_ERROR. Public
normalization rejects success flags conflicting with failure evidence.

## Measurement

The current focused tests exercise the production solver with scripted failures,
real sandbox execution, and the external tool adapter. Oracle probes stay outside
the agent context.

Ten tasks are a developmental gate, not evidence of universal reliability.
The existing subprocess/AST sandbox is not a production security isolation
boundary. Main Reasoner, Skill and finalizer acceptance are outside this suite.
