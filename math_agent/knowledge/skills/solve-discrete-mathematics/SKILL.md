---
name: solve-discrete-mathematics
description: Solve discrete mathematics problems by classifying the topic, selecting the right proof or computation strategy, and loading only the relevant reference files. Use when working on logic, sets/relations/functions, number theory, combinatorics, recurrences, graph theory, trees, matchings/flows, coloring/planarity, algebraic structures, Boolean lattices, discrete probability, proofs, counterexamples, constructions, or algorithmic questions in discrete math.
---

# Solve Discrete Mathematics

## Overview

Use this skill as a single entry point for discrete mathematics. First classify the problem, then load one main reference and at most one secondary reference, then solve with a task-specific method. In this project, `math_agent/knowledge/skills/discrete_math.py` performs deterministic routing and the OpenAI-Math context node loads selected references with a character budget.

## Routing

1. Identify `primary_domain`.
2. Identify `subtype` and `task_type`.
3. Identify zero to two `secondary_domains` only if they materially affect the solution.
4. If the classifier reports low confidence or ambiguity, inspect the wording and theorem hypotheses before solving.
5. Load the smallest relevant reference set.
6. Solve, then verify independently.

## Classification Output

Produce a compact internal classification like:

```json
{
  "primary_domain": "graph_theory",
  "secondary_domains": ["combinatorics"],
  "subtype": "bipartite_matching",
  "task_type": "prove",
  "target": "existence of a perfect matching",
  "candidate_methods": ["Hall theorem", "double counting"],
  "selected_method": "Hall theorem",
  "verification_profile": "check_hall_conditions",
  "reference_files": ["proof-methods.md", "matching-flow.md"],
  "confidence": 0.94,
  "ambiguous": false
}
```

Use these `task_type` values:

- `compute`
- `prove`
- `disprove`
- `construct`
- `count`
- `optimize`
- `decide`
- `design_algorithm`

When integrating with the project route, store `task_type`, `skill_name`, `reference_files`, `verifier_profile`, and `skill_confidence` in the route payload. Keep full reference text out of the route and load it only during the context phase.

## Problem-Solving Loop

1. Restate the problem in normalized mathematical form.
2. Classify the domain, subtype, task, target, and relevant secondary domains.
3. Check the statement conditions before choosing a theorem.
4. Select one primary method and one fallback method.
5. Use deterministic project tools for exact finite calculations when they are active; do not treat a tool result as a proof.
6. Solve with explicit claims and justifications.
7. Verify the result with a second pass, small cases, or a direct check.

## Domain Selection

- `logic.md`: propositions, predicates, quantifiers, satisfiability, normal forms.
- `sets-relations-functions.md`: sets, relations, equivalence, partial orders, functions.
- `number-theory.md`: divisibility, gcd, congruences, modular equations.
- `combinatorics.md`: counting, pigeonhole, inclusion-exclusion, Burnside, generating arguments.
- `recurrence-generating-functions.md`: recurrences, generating functions, asymptotics.
- `graph-basic.md`: general graph properties, paths, cycles, connectivity, shortest paths.
- `trees.md`: trees, rooted trees, spanning trees, Prüfer sequences.
- `matching-flow.md`: bipartite matching, Hall, flows, cuts, disjoint paths.
- `coloring-planarity.md`: coloring, cliques, planar graphs, Euler formula, Kuratowski-style checks.
- `algebraic-structures.md`: groups, rings, fields, homomorphisms, quotient structures.
- `boolean-lattice.md`: Boolean algebra, lattices, posets, Hasse diagrams.
- `discrete-probability.md`: finite probability, expectation, indicator variables, random processes.

## Method Selection

Prefer the most direct valid method.

- Use direct verification for small finite structures.
- Use contradiction or contraposition when a universal statement is awkward.
- Use construction when the task asks for existence plus an explicit object.
- Use counting identities only after the combinatorial model is fixed.
- Use a theorem only after checking all hypotheses.
- Use brute-force or search scripts only for small finite validation, not as the main proof.

## Verification

Always do at least one independent check:

- Recompute a small example.
- Check edge cases and boundary values.
- Confirm every hypothesis of the chosen theorem.
- Search for a counterexample if the statement is false or uncertain.
- For algorithmic answers, state correctness and complexity separately.

## Output Shape

Return solutions in this order:

1. Classification
2. Plan
3. Solution
4. Verification

Keep the answer concise, but do not omit the reasoning needed to justify the result.

## References

Load only what you need:

- `references/proof-methods.md` for proof, disproof, or construction tasks.
- One main domain reference from the list above.
- At most one supporting reference; prefer `verification.md` for algorithmic or construction checks.
