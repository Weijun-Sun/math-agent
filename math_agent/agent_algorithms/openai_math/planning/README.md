# Standalone Step Planner

This package contains the independent path-planning LLM and its native-tool
adapter. The main reasoning loop exposes `plan_solution_steps` on the first
turn, receives the returned tool result, and then removes the planning tool
from the normal solving whitelist. Replanning exposes it again through the
same tool-result loop.

The planner receives the original problem, `ProblemSpec`, completed reusable
steps, and failed or blocked steps. It returns pending local objectives using a
compact line protocol instead of JSON:

```text
Step 1：...
Step 2：...
Step 3：...
```

The parser also accepts the previous marker protocol for compatibility with
older fixtures.

Example construction with the existing model wrapper:

```python
from math_agent.agent_algorithms.openai_math.bootstrap import OpenAIModelAgent
from math_agent.agent_algorithms.openai_math.planning import (
    STEP_PLANNER_SYSTEM_PROMPT,
    StepPlanningLLM,
)

model = OpenAIModelAgent(client, STEP_PLANNER_SYSTEM_PROMPT, name="step_planner")
planner = StepPlanningLLM(model, max_tokens=4096)
plan = planner(problem="...", problem_spec={"target": "..."})
```

For replanning, pass the completed steps and the failed steps with
`mode="replan"` and `replan_reason`.
