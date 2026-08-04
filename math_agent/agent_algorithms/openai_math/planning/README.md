# Standalone Step Planner

This package contains the independent path-planning LLM and its single text
protocol. The planning node calls `openai_planner_llm` before staged solving
and parses the returned path. Replanning calls the same planner with the
verified fact ledger and failed-step ledger; it produces a new complete path,
while verified facts remain available to that path.

The planner receives the original problem, `ProblemSpec`, completed reusable
steps, and failed or blocked steps. It returns pending local objectives using a
compact line protocol instead of JSON:

```text
Step 1：...
Step 2：...
Step 3：...
```

Example construction with the existing model wrapper:

```python
from math_agent.agent_algorithms.openai_math.bootstrap import OpenAIModelAgent
from math_agent.agent_algorithms.openai_math.planning import (
    STEP_PLANNER_SYSTEM_PROMPT,
    build_step_planner_prompt,
    parse_step_plan,
)

model = OpenAIModelAgent(client, STEP_PLANNER_SYSTEM_PROMPT, name="step_planner")
response = model(
    build_step_planner_prompt(problem="...", problem_spec={"target": "..."}),
    temperature=0.0,
    max_tokens=4096,
    thinking_mode=False,
)
plan = parse_step_plan(response.content)
```

For replanning, pass the completed steps and the failed steps with
`mode="replan"` and `replan_reason`.
