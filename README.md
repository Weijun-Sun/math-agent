# Challenge Cup 2026 Math Reasoning Agent

This repository contains the continuous mathematical reasoning workflow used by
the platform entrypoint in `user_agent.py`.

## Core Flow

### Four independent lanes and selective review

The default `AgentConfig.ensemble_enabled=True` runs four independent instances of the
same workflow for each problem. Each lane keeps its full conversation and
tool trace in `ensemble.lanes`; runtime events carry `lane_id`. The official
`ReasoningAgent(client=...)` entry supports a platform-provided chat client.
Set `ensemble_enabled=False` explicitly to run a single lane.

In the four-lane scheme, Reasoner uses temperature 0.7 and a 4096-token output
limit for every turn, including its first turn and forced tool-call turns.
These are controlled by `ensemble_reasoner_temperature` and
`ensemble_reasoner_max_tokens`. Review retains temperature 0.2 and its
5000-token limit; computation and other auxiliary module limits are unchanged.

Final submission objects are grouped conservatively by exact mathematical
equivalence, including rational numbers, radicals, sets, multiple options
and Boolean answers. Approximate decimals are not merged with exact fractions.
Unsupported expressions only merge when their normalized text is identical.
A strict majority of valid submissions is accepted immediately; a sole valid
submission is also accepted. Ties and distributions without a strict majority
trigger one Intern-S2 review in fast mode (`Thinking=False`) and temperature 0.2.
If no lane submits a valid answer, the review receives unfinished drafts.

The reviewer receives the original problem, answer groups and votes, with at
most two solutions per group and at most 6000 characters per solution. It
checks equivalence, interpretation, derivation and calculation, may derive a
new answer, and must end with `<answer>...</answer>`. Review failure is recorded
explicitly; the fallback must not be interpreted as a successful arbitration.

For the 1200-second problem deadline, lane solving and formatting share 900
seconds. Selective review may use another 240 seconds, leaving a final safety
margin. All lanes and the review share one per-problem request budget.
Provider concurrency is controlled separately from simultaneous problems.

Run the answer-blind six-question paired evaluation in one process:

```powershell
.\.venv\Scripts\python.exe -X utf8 experiment/competition_ablation.py `
  --input data/AIME2025_6题测试集.jsonl `
  --output-root optimization_runs/20261013_aime6/voting `
  --arms direct_reasoning ensemble_four --concurrency 2 --provider-concurrency 8
```

`experiment/aime_process_report.py` scores only after solving, and also
reports fixed-lane, vote-only and selective-review ablations on the same four
sampled traces. Reference answers never enter the solver or review prompt.

The mathematical evidence remains in the native conversation. A compact macro
controller stores only decision-level memory: the current representation,
scoped locked facts, open claims, the active bottleneck, abandoned routes,
candidate route values, the chosen next step, and answer sufficiency. It is a
navigation aid rather than an authoritative proof or a second solution draft.

```text
problem
  -> reason
       -> length: clean the unsafe tail -> macro_control -> continue
       -> stop: coverage check
            -> insufficient: macro_control -> continue
            -> sufficient: format answer
       -> compute_agent tool call: assistant(tool_calls) -> tool -> assistant
  -> deadline: format answer immediately
  -> finalize
```

The first Reasoner request receives the original problem and uses a standalone
prompt with no references to computational tools. It clarifies the problem's
conditions, scope, target and answer form, with a
5000-token output budget (`reasoner_first_round_max_tokens`). Simple problems
may still be answered immediately. Its response stays in the same conversation;
there is no separate problem-understanding agent or modeling extract. The first
request has no tool definitions. From the second round, Reasoner switches to
the normal solving prompt and output budget (`reasoner_max_tokens`) and may call
`compute_agent` for finite enumeration,
counting, dynamic programming, search, recurrence evaluation, exact modular
calculation, or other concrete executable computations.

## Conversation Contract

The core `reasoning_messages` list has this shape:

```text
system
user                 # exactly once, at the beginning
assistant             # every ordinary Reasoner result
assistant(tool_calls) # when ComputeAgent is requested
tool                 # the corresponding computation result
assistant             # the Reasoner continues from the tool result
```

Only native protocol fields are retained. Tool messages retain
`tool_call_id`, and assistant tool messages retain `tool_calls`, because the
provider requires them for the next request. No later synthetic user message
is inserted.

When a response ends with `length`, the generation guard removes an unsafe
incomplete or repeated tail. The cleaned assistant prefix is appended directly
to the conversation, the macro controller updates its bounded working memory,
and the next request continues from it. Stopped results are checked against the
full conversation, including answers produced in the first round.
Coverage and macro records remain control state and never create another user
message. The active system prompt exposes the latest control state as
correctable navigation context.

The configured reasoning deadline is authoritative. Once it is reached, the
workflow starts answer formatting immediately and does not start another
ordinary reasoning or compute action.

## Important Files

| File | Responsibility |
| --- | --- |
| `user_agent.py` | Official platform entrypoint and result wrapper. |
| `math_agent/agent_algorithms/state.py` | Runtime graph state, trace utilities, and deadline helpers. |
| `math_agent/agent_algorithms/workflow.py` | LangGraph routing for reasoning, coverage, formatting, and finalization. |
| `math_agent/agent_algorithms/agents/thinking/initial_reasoning_agent.py` | Shared Reasoner prompt and original-problem message construction. |
| `math_agent/agent_algorithms/agents/thinking/reason_agent.py` | Continuous message handling and ComputeAgent tool protocol. |
| `math_agent/agent_algorithms/agents/thinking/context_assembler.py` | Initial conversation and assistant feedback appending. |
| `math_agent/agent_algorithms/agents/thinking/thinking_workflow.py` | Per-round routing, length cleanup, coverage, and deadline behavior. |
| `math_agent/agent_algorithms/agents/thinking/coverage_check.py` | Coverage check of the problem and continuous reasoning conversation. |
| `math_agent/agent_algorithms/agents/thinking/macro_control.py` | Bounded representation, bottleneck, fact-lock, route-value, and stopping memory. |
| `math_agent/agent_algorithms/agents/thinking/compute_agent/` | Finite mathematical computation workflow and sandbox. |
| `math_agent/agent_algorithms/agents/thinking/finalizer_agent.py` | Final `<answer>...</answer>` extraction and submission. |
| `main.py` | Local JSON/JSONL batch runner and event-log writer. |
| `llm_client.py` | Local model client used by development runs. |

The historical `solving_state_maintainer/` modules are not imported by the
active workflow and are not part of the runtime protocol.

Problem-understanding ablations are historical experiments. Their results and
frozen source snapshots retain the old workflow; do not resume them using the
current direct-solving source. New competition ablations use explicit
`direct_reasoning` arm names and validate configuration overrides.

## Local Run

Create an isolated Python 3.10 environment on Windows and install local
development dependencies (including tests and offline answer grading):

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Activate it for the current PowerShell session:

```powershell
.\.venv\Scripts\Activate.ps1
```

The commands below invoke the environment's interpreter directly, so activation
is optional. CodeAgent uses the host process's Python interpreter by default and
therefore uses the same `.venv` and computational packages. Deployment only
needs `requirements.txt`. To reproduce the configured local environment on
Windows with Python 3.10, install `requirements-lock.txt` instead.

Run a local batch test serially:

```powershell
.\.venv\Scripts\python.exe -X utf8 main.py --input-file "data\problems.jsonl" --output-dir "output\smoke" --max-concurrency 1
```

Code computation is enabled by default. Use `--no-code-tool` for reasoning-only
runs; `--code-tool` explicitly selects the Reasoner + CodeAgent flow.
The same switch is available as `AgentConfig.enable_compute_tool` for API callers.

Run the test suite:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pytest -q
```
