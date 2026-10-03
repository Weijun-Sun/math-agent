---
name: subject-mathematical-analysis
description: Optional real-analysis definitions and hypothesis-aware reasoning preferences.
metadata:
  subject_id: mathematical_analysis
  profile: method_allowed
  source_coverage: covered
---

# Mathematical Analysis

This optional Skill emphasizes domains and quantifiers. It does not supply a theorem application without checking the hypotheses in the problem.

## Knowledge
- Track the ambient space, metric or topology, quantifiers, and hypotheses attached to compactness, convergence, continuity, and completeness.
- In Euclidean spaces some familiar equivalences hold, but they may fail in a general metric or topological space.
- Pointwise, uniform, almost-everywhere, and norm convergence are different targets.

## Method
- Attach every standard-looking conclusion to its exact hypotheses and ambient space.
- Prefer a representation that makes the quantifier order and remaining dependency visible rather than relying on an unqualified slogan.
- When a counterexample route is cheaper, test the missing hypothesis before expanding a proof or calculation.

## Problem Types
- Objective questions: compare each statement with the definition, domain, quantifier, and hypothesis.
- Exact calculation: preserve the requested limit, derivative, integral, or norm and its mode of convergence.
- Structural reasoning: identify which property is actually needed and which stronger property is irrelevant.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain ambient space, objects, quantifiers, hypotheses, reliable facts, unresolved answer dependencies, bottleneck, and stop condition.
- Mark a finite example or familiar Euclidean pattern as tentative until its scope matches the claim.
- If the same counterexample or definition check resolves the requested answer, stop rather than proving a stronger statement.

## Verification
- Check quantifier order, domain, boundary points, completeness, compactness, and convergence mode before accepting a conclusion.
- Test a universal claim in a non-Euclidean or boundary setting when the hypothesis permits it.
- Verify that every theorem-like step uses only assumptions present in the statement or already established.

## Safety
- Do not transfer Euclidean equivalences to arbitrary spaces without their hypotheses.
- Do not promote pointwise evidence or a small sequence of examples to a uniform or universal conclusion.
- If the ambient space or quantifier scope is missing, preserve the ambiguity.
