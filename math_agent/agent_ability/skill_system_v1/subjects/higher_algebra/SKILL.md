---
name: subject-higher-algebra
description: Optional higher-algebra definitions for matrix and linear-structure questions.
metadata:
  subject_id: higher_algebra
  profile: knowledge_only
  source_coverage: covered
---

# Higher Algebra

This knowledge-first Skill supports precise reading of linear and matrix quantities. It is optional and cannot replace the stated field, basis, map, or norm convention.

## Knowledge
- Keep the vector space, field, linear map, matrix representation, basis, and chosen norm explicit.
- Rank, eigenvalues, characteristic polynomials, quadratic forms, determinant, and condition numbers are different objects.
- Algebraic properties can be basis-invariant while numerical properties such as conditioning depend on representation and norm.

## Method
- No separate method route is injected for this knowledge-first profile. Use the object and convention distinctions as a short audit.

## Problem Types
- Objective questions: match the requested matrix quantity, field, basis convention, and norm before selecting a statement.
- Exact calculation: preserve dimensions, indexing, signs, and the requested object.
- Structural reasoning: distinguish a linear-map property from a matrix-coordinate artifact.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain object, field, basis, representation, convention, reliable facts, unresolved answer dependencies, and stopping condition.
- For a short item, perform the minimum definition and convention check needed to avoid a nearby but different quantity.
- If the dominant issue is approximation error or discretization, reconsider numerical-analysis routing.

## Verification
- Check dimensions, rank bounds, eigenvalue multiplicity convention, basis dependence, and norm dependence as applicable.
- Substitute or recompute a small matrix when a formula or sign is uncertain.
- Verify that the final response names the requested object rather than a related scalar or property.

## Safety
- Do not replace an algebraic property with a numerical one because notation looks similar.
- Do not silently change basis, field, norm, or matrix convention.
- If a quantity depends on a missing convention, state the dependency instead of choosing a default without notice.
