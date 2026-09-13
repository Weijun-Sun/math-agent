---
name: neighborhood-growth-adversarial-decrement
description: Solve and verify neighborhood growth adversarial decrement problems using track every legal move with a conserved or monotone quantity, then prove reachability separately; use when the structural cues match, not for a specific stored question.
---

# Neighborhood Growth Adversarial Decrement

## Scope

Use this skill for problems whose decisive structure is **neighborhood growth adversarial decrement**. It is a knowledge-and-method skill, not an answer lookup. Ignore narrative distractors unless they change a definition, quantifier, legal move, or objective.

## Routing anchors

Positive cues: `adversarial`, `combinatorics`, `decrement`, `growth`, `neighborhood`, `operations`.

Do not route from one keyword alone. Require at least one object cue and one task/method cue, or let the semantic router return this skill in a multi-candidate set.

## Method

1. Parse a `ProblemSpec`: objects, hypotheses, target, scale, and answer form.
2. Primary plan: track every legal move with a conserved or monotone quantity, then prove reachability separately.
3. Maintain claims, evidence, open obligations, and the current candidate result.
4. Keep exact arithmetic until the final line.
5. Verify by a route different from the main derivation.

## Proof obligations

- Check domains, quantifiers, boundary cases, and the requested answer form.
- Supply strategies for both players; a one-sided strategy proves only one inequality.

## Verification

Use exact substitution, a second count/invariant, boundary enumeration, symbolic recurrence checking, or a witness validator. Numerical sampling may reject a conjecture but cannot certify a universal claim.

## Failure policy

If the statement has an undefined symbol, incompatible dimensions, a missing stochastic objective, or contradictory constraints, return `BLOCKED_BY_STATEMENT` with the minimum repair. Do not infer a numerical answer from a remembered source.

## Output contract

Return `classification`, `selected_method`, `claims`, `conditions_checked`, `verification`, `result`, `status`, `confidence`, and `unresolved`. Mark `solved` only when verification passes and `unresolved` is empty.
