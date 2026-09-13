---
name: critical-line-cover-extremal-geometry
description: Solve and verify critical line cover extremal geometry problems using formalize the structure, select the lowest-obligation method, and verify by an independent route; use when the structural cues match, not for a specific stored question.
---

# Critical Line Cover Extremal Geometry

## Scope

Use this skill for problems whose decisive structure is **critical line cover extremal geometry**. It is a knowledge-and-method skill, not an answer lookup. Ignore narrative distractors unless they change a definition, quantifier, legal move, or objective.

## Routing anchors

Positive cues: `circle`, `combinatorial`, `combinatorics`, `cover`, `covering`, `critical`, `extremal`, `geometry`, `largest`, `line`, `maximum`, `minimum`, `polygon`, `smallest`, `triangle`, `三角形`, `几何`, `最值`, `覆盖`.

Do not route from one keyword alone. Require at least one object cue and one task/method cue, or let the semantic router return this skill in a multi-candidate set.

## Method

1. Parse a `ProblemSpec`: objects, hypotheses, target, scale, and answer form.
2. Primary plan: formalize the structure, select the lowest-obligation method, and verify by an independent route.
3. Maintain claims, evidence, open obligations, and the current candidate result.
4. Keep exact arithmetic until the final line.
5. Verify by a route different from the main derivation.

## Proof obligations

- Check domains, quantifiers, boundary cases, and the requested answer form.
- Supply both a universal bound and a feasible equality construction.
- Check degeneracy, orientation, incidence, and whether the claimed point lies in the permitted locus.

## Verification

Use exact substitution, a second count/invariant, boundary enumeration, symbolic recurrence checking, or a witness validator. Numerical sampling may reject a conjecture but cannot certify a universal claim.

## Failure policy

If the statement has an undefined symbol, incompatible dimensions, a missing stochastic objective, or contradictory constraints, return `BLOCKED_BY_STATEMENT` with the minimum repair. Do not infer a numerical answer from a remembered source.

## Output contract

Return `classification`, `selected_method`, `claims`, `conditions_checked`, `verification`, `result`, `status`, `confidence`, and `unresolved`. Mark `solved` only when verification passes and `unresolved` is empty.
