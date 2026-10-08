---
name: subject-abstract-algebra
description: Optional abstract-algebra definitions and structure-preserving reasoning preferences.
metadata:
  subject_id: abstract_algebra
  profile: method_allowed
  source_coverage: covered
---

# Abstract Algebra

This optional Skill provides definition boundaries and structure checks. It does not choose a proof route or supply a conclusion for the stated algebraic object.

## Knowledge
- Distinguish element order, group order, subgroup, normal subgroup, center, derived subgroup, quotient, and field extension.
- A subgroup of a nonabelian group need not be abelian; closure and normality are separate properties.
- Splitting-field degree and Galois claims depend on the base field, irreducibility, separability, and the convention being used.
- Notation such as a dihedral-group subscript can be convention-sensitive; fix it before using a size fact.

## Method
- Fix the structure, operation, field, and morphism before comparing claims.
- Prefer invariants or structure-preserving representations that eliminate families of possibilities, while checking their hypotheses explicitly.
- When a claim moves from an element or subgroup to the whole structure, identify the missing closure, normality, or generation step.

## Problem Types
- Objective questions: compare each statement with the exact definition and quantifier.
- Structural reasoning: track which properties survive the stated homomorphism, quotient, basis change, or extension.
- Exact calculation: keep convention, presentation, and base field fixed.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain algebraic object, operation, conventions, reliable facts, unresolved answer dependencies, bottleneck, and stop condition.
- Mark a familiar theorem-shaped sentence as a hypothesis to check, not as a fact imported from memory.
- If notation admits multiple conventions, branch only long enough to see whether the requested answer changes; otherwise state the convention.

## Verification
- Check closure, identity, inverse, normality, and the relevant quantifier for subgroup claims.
- Check a result against a small noncommutative or boundary example when the claim is universal.
- Verify that an isomorphism, homomorphism, quotient, or field change preserves the property used in the conclusion.

## Safety
- Do not conflate similarly named invariants or import a theorem without its algebraic hypotheses.
- Do not promote a property of one element, coset, or subgroup to the whole structure without a valid dependency.
- If a convention changes the answer, keep both interpretations visible until the statement resolves it.
