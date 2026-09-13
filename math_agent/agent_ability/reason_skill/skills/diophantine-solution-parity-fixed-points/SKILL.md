---
name: diophantine-solution-parity-fixed-points
description: Solve and verify diophantine solution parity fixed points problems using use gcd and congruence restrictions before parameterization; prove necessity and sufficiency; use when the structural cues match, not for a specific stored question.
---

# Diophantine Solution Parity Fixed Points

## Scope

Use this skill for problems whose decisive structure is **diophantine solution parity fixed points**. It is a knowledge-and-method skill, not an answer lookup. Ignore narrative distractors unless they change a definition, quantifier, legal move, or objective.

## Routing anchors

Positive cues: `diophantine`, `equation`, `even`, `fixed`, `integer pairs`, `number`, `odd`, `parity`, `points`, `positive integers`, `solution`, `theory`, `奇偶`, `整数解`.

Do not route from one keyword alone. Require at least one object cue and one task/method cue, or let the semantic router return this skill in a multi-candidate set.

## Method

1. Parse a `ProblemSpec`: objects, hypotheses, target, scale, and answer form.
2. Primary plan: use gcd and congruence restrictions before parameterization; prove necessity and sufficiency.
3. Maintain claims, evidence, open obligations, and the current candidate result.
4. Keep exact arithmetic until the final line.
5. Verify by a route different from the main derivation.

## Proof obligations

- Check domains, quantifiers, boundary cases, and the requested answer form.
- Check residue completeness, leading-zero conventions, and all exceptional small values.

## Verification

Use exact substitution, a second count/invariant, boundary enumeration, symbolic recurrence checking, or a witness validator. Numerical sampling may reject a conjecture but cannot certify a universal claim.

## Failure policy

If the statement has an undefined symbol, incompatible dimensions, a missing stochastic objective, or contradictory constraints, return `BLOCKED_BY_STATEMENT` with the minimum repair. Do not infer a numerical answer from a remembered source.

## Output contract

Return `classification`, `selected_method`, `claims`, `conditions_checked`, `verification`, `result`, `status`, `confidence`, and `unresolved`. Mark `solved` only when verification passes and `unresolved` is empty.
