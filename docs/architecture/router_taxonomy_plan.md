# Router Taxonomy Plan

## Current Goal

Router should classify incoming math problems into roughly 18 subfields, then attach:

- candidate solving methods
- deterministic tool hints
- fallback strategies
- rule-solver priority

The source of truth is `agent_core/router_taxonomy.py`. Avoid adding new subject keywords directly in `user_agent.py`.

## Core Competition Routes

High-priority routes for toolization:

| Subject | Tool-first patterns |
| --- | --- |
| calculus | derivative, integral, inverse function, limit, series |
| linear_algebra | matrix, determinant, eigenvalue, rank, trace |
| complex_analysis | residue, pole, Laurent expansion |
| number_theory | gcd, congruence, CRT, Euler phi, divisibility |
| combinatorics | permutation, combination, inclusion-exclusion, recurrence |
| abstract_algebra | finite field, subfield, extension degree, generator, group order |
| probability_statistics | expectation, variance, conditional probability |

## Extended 18-Route Taxonomy

Current taxonomy covers:

1. `partial_differential_equations`
2. `complex_analysis`
3. `topology`
4. `operations_research`
5. `probability_statistics`
6. `calculus`
7. `real_analysis`
8. `linear_algebra`
9. `functional_analysis`
10. `number_theory`
11. `abstract_algebra`
12. `combinatorics`
13. `geometry`
14. `differential_geometry`
15. `ordinary_differential_equations`
16. `optimization`
17. `discrete_math`
18. `numerical_analysis`
19. `inequality`

`inequality` is kept as a separate practical route because olympiad-style datasets often contain enough inequality problems to justify independent handling.

## How To Expand

For a new route or stronger route:

1. Edit `agent_core/router_taxonomy.py`.
2. Add or tune one `SubjectSpec`.
3. Include Chinese and English keywords in `patterns`.
4. Add `methods`, `tools`, `fallback`, and `rule_priority`.
5. Run router coverage:

```bash
.venv310/bin/python tools/evaluation/benchmark_router.py --input_file data/dev_extra.jsonl
```

For the committee 112-problem dataset, run:

```bash
.venv310/bin/python tools/evaluation/benchmark_router.py --input_file path/to/112_problems.jsonl --json
```

Then inspect:

- predicted subject distribution
- `unknown` or `general` count
- mismatch pairs like `gold->predicted`

## Development Loop

1. Run `tools/evaluation/benchmark_router.py`.
2. Fix high-frequency routing mismatches in `agent_core/router_taxonomy.py`.
3. Run `main.py` to produce outputs.
4. Run `tools/evaluation/eval_sample.py` and `tools/evaluation/build_ledger.py`.
5. For each high-frequency `failure_type`, add a deterministic solver in `agent_core/rule_solvers.py`.

Do not push every topic into LLM guessing. Promote stable repeated patterns into tools.
