---
name: subject-random-processes
description: Optional random-process state, transition, and stopping-time discipline.
metadata:
  subject_id: random_processes
  profile: method_allowed
  source_coverage: covered
---

# Random Processes

This optional Skill keeps path-level semantics visible. It does not add a transition rule, distribution, or long-run conclusion.

## Knowledge
- Keep the state space, time origin, initial distribution, transition rule, and stopping rule separate.
- First hitting, first return, visiting a set, and visiting every state are different targets.
- A finite-time observation and a long-run property have different evidence scopes; absorbing and boundary behavior can change both.

## Method
- Track the path-level event rather than inferring it from one transition or one typical trajectory.
- Prefer a state representation that preserves the information needed for future transitions and the stopping rule.
- Check whether the process is finite-time, stopped, absorbing, recurrent, or stationary before simplifying a claim.

## Problem Types
- Exact calculation: define the stopping quantity and time origin before computing.
- Transition questions: distinguish one-step, multi-step, conditional, and path events.
- Structural reasoning: track reachable states and the dependency that determines the requested quantity.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain state space, initial condition, transition law, event or stopping rule, reliable evidence, unresolved answer dependencies, and stop condition.
- Record whether a calculation covers all paths, a bounded time horizon, or only sampled paths.
- If a route repeats the same states without changing the stopping dependency, reconsider the state representation or boundary treatment.

## Verification
- Check initial and absorbing states, transition normalization, time indexing, and boundary behavior.
- Compare a short-horizon result with a direct enumeration or conservation check when feasible.
- Distinguish a first visit from a visit by time t and from eventual visitation before reporting the result.

## Safety
- Do not infer recurrence, stationarity, independence, or a long-run claim from a finite trace.
- Do not replace a path event with a state event merely because the state marginal looks similar.
- If the initial law, transition convention, or stopping meaning is missing, keep the answer dependency unresolved.
