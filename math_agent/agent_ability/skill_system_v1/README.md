# Optional Skill System v1

This directory is the optional external knowledge layer for Intern. Intern
still owns problem understanding, solving-state maintenance, action choice,
reasoning, correction, verification, and answer output. A Skill can improve
attention or supply a checked definition, but it is never a prerequisite and
never supplies a problem-specific answer.

## 18-folder structure

The top-level Skill unit is the academic subject. There are exactly 18 subject
folders under `subjects/`, and every folder contains its own `SKILL.md`:

```text
subjects/
  abstract_algebra/SKILL.md
  advanced_courses/SKILL.md
  complex_analysis/SKILL.md
  differential_geometry/SKILL.md
  discrete_mathematics/SKILL.md
  functional_analysis/SKILL.md
  higher_algebra/SKILL.md
  linear_regression/SKILL.md
  mathematical_analysis/SKILL.md
  measure_integral/SKILL.md
  numerical_analysis/SKILL.md
  operations_research/SKILL.md
  ordinary_differential_equations/SKILL.md
  partial_differential_equations/SKILL.md
  probability/SKILL.md
  random_processes/SKILL.md
  statistical_inference/SKILL.md
  topology/SKILL.md
```

`catalog.json` is the routing index. The router makes one subject-level
decision first, then optionally selects the subject's knowledge, method, and
problem-type enhancements. A source-coverage gap, weak signal, or ambiguous
subject returns `NONE`.

The public route object follows `route_contract.schema.json` (contract `2.1`).
In particular,
`subject_id` is the top-level route, while `selected_skill_ids` records only
the optional internal enhancements. The `context` is behavioral guidance and
must not contain a reference answer, a candidate answer, or a problem-specific
derivation. The route also exposes `skill_type` (`KNOWLEDGE`, `METHOD`, or
`NONE`) and `question_type_category` (`choice`, `judgement`, `fill_blank`, or
`complex_determined`) so evaluation can distinguish content routing from
problem-type routing.

## Use

```python
from math_agent.agent_ability.skill_system_v1.router import route_problem

route = route_problem(problem, metadata=platform_metadata)
if route["decision"] == "INJECT":
    skill_context = route["context"]
else:
    skill_context = ""
```

Pass `enabled=False` to run the no-Skill branch. Routing is local and
deterministic: it reads the problem and allowlisted academic metadata only. It
does not read an answer, item index, or prior model output. The selected
context is passed into the same Intern reasoning conversation.

## Routing evaluation

The reviewed source manifest is
`evaluation/subject_coverage.json`. It intentionally distinguishes covered
representative rows from the five source-coverage gaps; a gap is not silently
treated as a labeled training example.

Run the offline router benchmark from the repository root:

```powershell
python -m math_agent.agent_ability.skill_system_v1.evaluation.route_benchmark `
  --problems E:\挑战杯实验\problems_new.jsonl
```

The benchmark checks:

- all 18 catalog subjects have exactly one matching Skill folder;
- subject-level routing accuracy and subject Recall@3;
- optional enhancement routing accuracy and Recall@3;
- `NONE` abstention on coverage gaps;
- route contract validity.

These are routing checks only. A Skill gain is valid only after paired real
Intern runs with the same model, budget, question order, and independent
baseline/routed branches. Evaluate those records with
`evaluation/skill_run_evaluator.py`; never assign a Skill directly in the
benchmark.

## Strict release gate

The 112-question development reference is described in
`evaluation/skill_eval_manifest.json`. Its `source_path_expected` is the exact
source contract requested for release. The fallback path is development-only;
it cannot satisfy the gate.

Run the router gate, including separate hidden problem families:

```powershell
python -m math_agent.agent_ability.skill_system_v1.evaluation.skill_route_gate
```

Run the end-to-end gate only with complete paired JSONL records:

```powershell
python -m math_agent.agent_ability.skill_system_v1.evaluation.skill_run_evaluator `
  --manifest math_agent/agent_ability/skill_system_v1/evaluation/skill_eval_manifest.json `
  --baseline <baseline.jsonl> `
  --routed <routed.jsonl> `
  --answers <answers.jsonl> `
  --problems <problems.jsonl> `
  --pair-manifest <pair_manifest.json>
```

The strict gate requires subject routing, Top-3 recall, Knowledge/Method type
routing, NONE accuracy, harmful-misrouting limits, positive Knowledge and
Method gains, positive Hidden gain, a bounded Dev-Hidden gap, complete process
observability, answer evidence, and the exact expected source and answer paths.
Missing evidence fails closed.
