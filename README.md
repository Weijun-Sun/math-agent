# Challenge Cup 2026 Math Reasoning Agent

This repository contains the continuous mathematical reasoning workflow used by
the platform entrypoint in `user_agent.py`.

## Core Flow

The mathematical evidence remains in the native conversation. A compact macro
controller stores only decision-level memory: the current representation,
scoped locked facts, open claims, the active bottleneck, abandoned routes,
candidate route values, the chosen next step, and answer sufficiency. It is a
navigation aid rather than an authoritative proof or a second solution draft.

```text
problem
  -> initial_reason
  -> macro_control
  -> reason
       -> length: clean the unsafe tail -> macro_control -> continue
       -> stop: coverage check
            -> insufficient: macro_control -> continue
            -> sufficient: format answer
       -> compute_agent tool call: assistant(tool_calls) -> tool -> assistant
  -> deadline: format answer immediately
  -> finalize
```

The first Reasoner request receives the original problem in the only user
message and performs reading, modeling, method selection, and initial
exploration. It never receives the compute tool. Later Reasoner requests keep
the same conversation and may call `compute_agent` for finite enumeration,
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
and the next request continues from it. `stop` does not trigger coverage on the
first round; later stopped results are checked against the full conversation.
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
| `math_agent/agent_algorithms/agents/thinking/initial_reasoning_agent.py` | UTF-8 first-round and Reasoner system prompts. |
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

## Local Run

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

CodeAgent uses the same Python interpreter as the host process by default. If
deployment uses a dedicated environment, prepare that interpreter and select it
explicitly:

```powershell
$env:CODEAGENT_SANDBOX_PYTHON = "C:\path\to\venv\Scripts\python.exe"
& $env:CODEAGENT_SANDBOX_PYTHON -m pip install -r requirements.txt
```

Run a local batch test serially:

```powershell
python main.py --input-file "data\problems.jsonl" --output-dir "output\smoke" --max-concurrency 1
```

Code computation is enabled by default. Use `--no-code-tool` for reasoning-only
runs; `--code-tool` explicitly selects the Reasoner + CodeAgent flow.
The same switch is available as `AgentConfig.enable_compute_tool` for API callers.

Run the test suite:

```powershell
python -m pytest -q
```
