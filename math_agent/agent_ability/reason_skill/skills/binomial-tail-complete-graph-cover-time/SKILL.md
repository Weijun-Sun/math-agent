---
name: binomial-tail-complete-graph-cover-time
description: Solve and verify binomial tail complete graph cover time problems using formalize the structure, select the lowest-obligation method, and verify by an independent route; use when the structural cues match, not for a specific stored question.
---

# Binomial Tail Complete Graph Cover Time

## Scope

Use this skill for problems whose decisive structure is **binomial tail complete graph cover time**. It is a knowledge-and-method skill, not an answer lookup. Ignore narrative distractors unless they change a definition, quantifier, legal move, or objective.

## Routing anchors

Positive cues: `applied`, `binomial`, `complete`, `cover`, `covering`, `edges`, `foundations`, `graph`, `matching`, `mathematics`, `tail`, `time`, `time series`, `vertices`, `时间序列`, `覆盖`, `顶点`.

Do not route from one keyword alone. Require at least one object cue and one task/method cue, or let the semantic router return this skill in a multi-candidate set.

## Method

1. Parse a `ProblemSpec`: objects, hypotheses, target, scale, and answer form.
2. Primary plan: formalize the structure, select the lowest-obligation method, and verify by an independent route.
3. Maintain claims, evidence, open obligations, and the current candidate result.
4. Keep exact arithmetic until the final line.
5. Verify by a route different from the main derivation.

## Proof obligations

- Check domains, quantifiers, boundary cases, and the requested answer form.

## Verification

Use exact substitution, a second count/invariant, boundary enumeration, symbolic recurrence checking, or a witness validator. Numerical sampling may reject a conjecture but cannot certify a universal claim.

## Failure policy

If the statement has an undefined symbol, incompatible dimensions, a missing stochastic objective, or contradictory constraints, return `BLOCKED_BY_STATEMENT` with the minimum repair. Do not infer a numerical answer from a remembered source.

## Output contract

Return `classification`, `selected_method`, `claims`, `conditions_checked`, `verification`, `result`, `status`, `confidence`, and `unresolved`. Mark `solved` only when verification passes and `unresolved` is empty.
