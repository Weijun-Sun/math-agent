# Reliable Math Coding

This skill is injected only into the code-generation stage of ComputeAgent.

## Core Rules

- Implement the latest valid `<modeling_result>` in the current ComputeAgent conversation.
- The latest modeling result is the mathematical contract for CODING and REPAIR_CODE.
- After REVISE_MODEL, use the new modeling result and do not silently mix it with the old model.
- Never print a guessed final answer. Every printed result must be computed.
- For a determined task, print exactly one final line `answer = <value>`;
  the value may be the requested integer, fraction, or witness. Do not print
  alternative interpretations or labels such as `answer_plus`.
- Treat concrete literals in the current program (such as a mapping, path,
  list, or parameter value) as supplied task input. Do not call a task
  underdetermined merely because those values are not repeated in prose or
  loaded from an external source.
- Prefer exact integer arithmetic. Use `fractions.Fraction` for rational values.
- Keep the program deterministic, finite, and reproducible.
- Use only allowed Python standard-library modules accepted by `CodeSandbox`.
- Do not import `sys`, `os`, `pathlib`, or `subprocess` for a computation task;
  the Sandbox executes the submitted module directly, so no entry-point wrapper
  or process-control code is needed.
- Do not use files, network, environment variables, subprocesses, random numbers, or interactive input.
- Do not use `eval`, `exec`, `input`, `open`, `__import__`, reflection, or dynamic imports.
- For ordinary numerical functions such as `sin`, `cos`, `exp`, `log`, `sqrt`,
  `atan`, and `pi`, prefer the trusted allowed `math` module. Do not hand-write
  Taylor series or arbitrary-precision transcendental functions unless the
  task explicitly requires it and the truncation error is controlled and
  independently checked. A longer numeric implementation is not automatically
  more accurate.
- Preserve the numerical method named by the task. A midpoint-rule request asks
  for the finite sum at the specified midpoints, not the exact integral and not
  a different closed-form quantity. If a closed form is used as a cross-check,
  first establish that it is exactly the same finite sum and keep the requested
  method represented. For a twice differentiable concave-down function,
  midpoint rectangles overestimate the integral on each interval; do not
  reverse this error-direction sanity check.

## Modeling Fidelity

- Preserve ordered vs unordered semantics exactly.
- Preserve directed vs undirected transition semantics exactly.
- Preserve whether repeated vertices, edges, digits, roots, factors, or choices are allowed.
- Preserve inclusive and exclusive bounds exactly.
- Preserve signed coefficients exactly as written: `(+1)` is positive one and
  `(-1)` is negative one, not an ambiguity to branch over.
- Preserve modular arithmetic and indexing conventions exactly.
- If the spec describes terminal states, only count outputs that satisfy those terminal states.

## Validation Inside Code

- Prefer exactly one high-value smoke check when the full target is clear, and
  at most two when a second independent boundary is necessary. Do not create a
  long checklist of manually guessed constants. Before emitting code, trace each assertion's inputs,
  expected value, helper signature, and active parameters; remove any check that
  is not independently justified.
- Never copy a nontrivial smoke constant from the modeling text. For a
  nontrivial expected value, compute it independently from the same tiny input
  with a separate reference and compare the two computations; structural
  identities such as `distance(x, x) == 0` remain valid direct assertions.
- A smoke check must exercise a supported input of the exact helper being
  tested. Do not call a fixed-k helper with another k, compare a tiny case to a
  recurrence that closes over full-target globals, or reuse full-instance
  state in a reduced case. Parameterize the helper or build a separate tiny
  reference with the tiny instance's own bounds.
- For nontrivial smoke expectations, compute the expected value with a simple
  independent reference in the same program instead of hand-writing a count.
  Keep the reference small and bounded; it must not duplicate the primary
  algorithm's transition logic.
- If a smoke check has uncertain semantics, use an exact boundary or invariant
  instead of a guessed numeric assertion. Do not add tests merely to appear
  thorough.
- When possible, implement a small independent check.
- For dynamic programming, test at least one tiny instance by brute force.
- For a step-by-step simulation, use the literal update rule and counting
  convention first; cross-check a tiny case with a second literal simulation,
  not a guessed closed-form constant.
- For graph searches, derive a smoke expectation from an edge or a tiny
  independent BFS on the exact smoke graph. Do not assert reachability or a
  distance for an unrelated pair merely because the pair is small.
- For subset, combination, and other unordered counts, compute the smoke
  expectation with a separate tiny brute-force generator over the smoke
  instance. Never hand-write a nontrivial constant unless it is an exact
  boundary invariant.
- For circle-elimination simulations where the current person counts as 1,
  after removing at index `current`, the next removal index is
  `(current + step - 1) % len(remaining)`. Assert this index rule on a tiny
  hand-checkable circle before computing the requested size; the expected
  survivor must come from that tiny literal simulation, not a guessed
  constant. Do not substitute a differently indexed Josephus recurrence.
- For labels written as `0 through n-1`, the population size is `n` and the
  final call must use `n`; do not pass the largest label as the population
  size. Write an explicit boundary assertion that the initial list is
  `list(range(n))` and includes label `n-1`.
- Make size and target parameters explicit in reusable DP helpers. A tiny-case
  check must run the recurrence with the tiny case's own bounds and target;
  do not call a helper that closes over full-target globals and mistake that
  mismatch for an algorithm failure.
- When a sentinel stands for "no previous item", handle the first transition
  separately if the ordinary transition skips the smallest legal item (for
  example, `next >= last + 2` with `last = 0` and legal values starting at 1).
- For formulas, test small values against direct enumeration.
- For a nontrivial exact finite count whose requested instance is modest,
  cross-check the full target with a structurally independent implementation
  before printing it. Examples are direct enumeration versus DP, or forward DP
  versus a memoized recurrence. The second check must not call the primary
  helper or reuse the same transition loop. If this is infeasible, keep the
  full target parameters explicit and test the exact boundary/transition
  semantics that control the count.
- Use `assert` for invariant checks and cross-checks.
- Treat every smoke assertion as a claim that must itself be valid. On an
  `AssertionError`, inspect the inputs, expected value, and representation or
  state invariant before changing the algorithm. For a nontrivial expected
  count, obtain it from an independent tiny exhaustive computation rather than
  a guessed literal. Never assert that a coarse numerical approximation is
  exactly equal to an analytic value; use a justified error tolerance or an
  exact boundary identity.
- Debug in layers: syntax/parsing, interface/representation, algorithm
  implementation, then mathematical-model or verifier-assumption. A property
  introduced by a checker but absent from the original contract is a hypothesis,
  not a constraint. If an independently found legal witness violates that
  property, stop repairing the solver to satisfy it; repair or downgrade the
  checker and report the invalid assumption.
- When shrinking a cyclic or modular problem for a smoke test, rebuild the
  smaller instance using its own modulus and transition rules. Do not take an
  induced subgraph by filtering the full-size edges, because that can silently
  remove the smaller instance's wrap-around transitions.
- Print named outputs such as `answer = ...`, `count = ...`, or `total = ...`.
- Print only compact diagnostics; avoid large lists unless a small sample helps.
- The original target is mandatory: code must execute and print the full size/range requested by
  `problem` and `compute_task`. Small cases such as `n=1..6` are checks only and must never be
  the only computed output. Make the full target parameter visible in the final computation.
- Estimate the full-target cost before coding. Do not enumerate all permutations or use `2^V`
  subset search on a large vertex set. For long, narrow graphs, prefer a correct state DP whose
  state depends on the width, not the total number of vertices.
- For bounded subset counts with a no-consecutive constraint, use a bounded DP
  or memoized state `(position, chosen, sum, previous_taken)` for the full
  target. Restrict exhaustive enumeration to a tiny smoke case.
- For the first implementation of a no-consecutive task, prefer exactly that
  direct four-dimensional state and the original problem parameters. Do not
  introduce a transformed model or a second full implementation before the
  direct version has executed and passed its cardinality smoke test.
- The requested cardinality is a hard invariant, not an output-side comment:
  every transition and terminal state must carry and check `chosen == k`. An
  independent brute-force smoke must enumerate only `k`-element combinations;
  a reference that merely rejects adjacent or repeated values is insufficient
  and can validate a solver that silently counts every cardinality.
- The direct no-consecutive transition must preserve this invariant: skipping
  the current value moves to `previous_taken=False`; taking it is allowed only
  when `previous_taken=False` and moves to `previous_taken=True`. Keep both
  transitions in the state update and do not collapse them into a coin-change
  loop over denominations. Use the tiny instance's own `n`, `k`, and `target`
  in its smoke call.
- For the specific transformation `b_i = a_i - (i-1)`, preserve the
  transformed order invariant exactly: if the original `a_i` are strictly
  increasing with a gap of at least 2, then the transformed `b_i` are still
  strictly increasing. They are not merely non-decreasing, so a coin-change
  or repeated-value DP silently overcounts. Prefer the direct state DP above;
  if a transformed DP is used, encode distinctness explicitly and cross-check
  the full target against the direct state DP before printing.
- After that transformation, do not reuse a no-consecutive helper on the
  transformed parameters. The gap constraint has been removed; the transformed
  problem is an ordinary distinct-subset problem with the shifted sum and bound.
  The simplest reliable implementation is the direct original-parameter DP.
- For the transformation `b_i = a_i - (i-1)`, do not apply the original
  no-consecutive test to the transformed `b` sequence. The transformation
  removes the mandatory gaps: the transformed object is an ordinary strictly
  increasing subset, and its sum changes by `k*(k-1)//2`. A valid independent
  check is either (a) the original no-consecutive DP on the original
  parameters, or (b) an ordinary distinct-subset DP on the transformed
  parameters. Never combine transformed parameters with the original
  adjacency state, because that counts a different problem.
- For a direct DP with state `(position, chosen, sum, previous_taken)`, use
  the state dimension consistently in both transitions: skip writes
  `False`; take reads `False` and writes `True`. Do not replace a state update
  with a scalar assignment, and do not add a second full-target check whose
  semantics differ from the requested object.

## Repair Discipline

## Persistent Workspace Contract

- Treat the current program as a versioned object in one CodeAgent session.
  Every repair must preserve the locked representation, the original contract,
  and checks that already passed unless the execution evidence identifies one
  of them as the root cause.
- In an evolution round, "return the complete current code" means return the
  current program plus the requested addition, not a fresh reimplementation.
  Keep existing functions and tests textually when practical; add or edit only
  the smallest region needed for the new requirement.
- Before a repair, classify the failure and state the root cause, broken
  invariant, and smallest intended patch. Do not regenerate a whole program
  to address a local traceback.
- Keep the repair local: preserve unrelated functions, verified helpers, and
  tested boundaries. A broad rewrite is allowed only after the current model
  or representation has been explicitly invalidated.
- After a repair, rerun the previous checks before accepting a new result. A
  zero exit code is never sufficient evidence of semantic correctness.
- If the task cannot be verified from the original contract and executable
  evidence, return `answer = unresolved` or the agreed unresolved status. Never
  return a guessed value, a partial-target value, or a value justified only by
  a successful process exit.

- Treat repair feedback as evidence to diagnose, not proof that the implementation
  is wrong. Keep the current code and already passing checks across revisions;
  identify one root cause, make the smallest justified change, then run again.
- If a hand-written witness fails an assertion, verify each original constraint
  before editing the witness. Derive a legal witness from a checked search when
  possible; do not repeatedly guess new examples to satisfy the same assertion.
- Keep the same modeling result during REPAIR_CODE; only REVISE_MODEL may change it.
- Remove placeholders, stubs, `pass`, TODOs, and hard-coded constants.
- If the previous code only computed examples or a reduced parameter, implement the complete
  requested target in the repair; changing labels or printing a guessed full-size value is invalid.
- If execution timed out, replace the infeasible algorithm with a lower-complexity exact method;
  repeating the same search with cosmetic code changes is not a repair.
- If the previous code timed out, reduce complexity by memoization, DP, pruning, or a mathematically equivalent computation already justified by the spec.
- If the same assertion remains after one local repair, escalate to an audit of
  the test's mathematical meaning and the original contract. Do not repeat a
  cosmetic implementation patch against an unproven verifier.
