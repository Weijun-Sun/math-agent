# Reliable Math Coding

This skill is injected only into the code-generation stage of ComputeAgent.

## Core Rules

- Implement the latest valid `<modeling_result>` in the current ComputeAgent conversation.
- The latest modeling result is the mathematical contract for CODING and REPAIR_CODE.
- After REVISE_MODEL, use the new modeling result and do not silently mix it with the old model.
- Never print a guessed final answer. Every printed result must be computed.
- Prefer exact integer arithmetic. Use `fractions.Fraction` for rational values.
- Keep the program deterministic, finite, and reproducible.
- Use only allowed Python standard-library modules accepted by `CodeSandbox`.
- Do not use files, network, environment variables, subprocesses, random numbers, or interactive input.
- Do not use `eval`, `exec`, `input`, `open`, `__import__`, reflection, or dynamic imports.

## Modeling Fidelity

- Preserve ordered vs unordered semantics exactly.
- Preserve directed vs undirected transition semantics exactly.
- Preserve whether repeated vertices, edges, digits, roots, factors, or choices are allowed.
- Preserve inclusive and exclusive bounds exactly.
- Preserve modular arithmetic and indexing conventions exactly.
- If the spec describes terminal states, only count outputs that satisfy those terminal states.

## Validation Inside Code

- When possible, implement a small independent check.
- For dynamic programming, test at least one tiny instance by brute force.
- For formulas, test small values against direct enumeration.
- Use `assert` for invariant checks and cross-checks.
- Print named outputs such as `answer = ...`, `count = ...`, or `total = ...`.
- Print only compact diagnostics; avoid large lists unless a small sample helps.

## Repair Discipline

- Treat repair feedback as an implementation bug report.
- Keep the same modeling result during REPAIR_CODE; only REVISE_MODEL may change it.
- Remove placeholders, stubs, `pass`, TODOs, and hard-coded constants.
- If the previous code timed out, reduce complexity by memoization, DP, pruning, or a mathematically equivalent computation already justified by the spec.
