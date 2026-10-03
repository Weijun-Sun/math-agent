---
name: subject-complex-analysis
description: Subject profile for complex-analysis objects; conservative until source coverage is established.
metadata:
  subject_id: complex_analysis
  profile: method_allowed
  source_coverage: coverage_gap
---

# Complex Analysis

This domain profile is coverage-gated and is not automatically injected until a source-supported bundle exists. When enabled, it remains an optional semantic aid.

## Knowledge
- Keep the complex domain, analyticity condition, contour orientation, singularities, branch conventions, and requested quantity explicit.
- Holomorphicity, meromorphicity, residue data, contour integrals, and local series information are related but not interchangeable.
- A local singularity statement does not settle a contour quantity without the contour, orientation, enclosed region, and regularity conditions.

## Method
- Preserve the relation between local analytic information and the requested global contour or integral quantity.
- Prefer a representation that keeps branch choices and contour geometry visible rather than hiding them in notation.
- Treat a local calculation as evidence with local scope until the global contour and all singularities have been checked.

## Problem Types
- Definition questions: identify the domain, regularity, singularity type, and quantifier.
- Contour calculation: retain orientation, parametrization, enclosed singularities, and branch choices.
- Structural reasoning: separate an invariant statement from a coordinate or branch convention.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain domain, analytic object, contour or region, conventions, reliable facts, unresolved answer dependencies, and stop condition.
- If a problem uses only generic integration language, do not infer complex analysis from the output format.
- Reconsider the route when a local fact is repeatedly being used to answer a global question without new coverage.

## Verification
- Check contour orientation, enclosed and excluded singularities, branch cuts, and the requested notion of equality.
- Test a claimed global conclusion on a changed contour or branch when the statement permits it.
- Verify that any theorem-like shortcut satisfies its domain and regularity hypotheses.

## Safety
- This profile is coverage-gated; it must not be used to fill an unidentified subject.
- Do not treat a local residue or expansion as the answer to an unspecified global contour problem.
- If orientation, branch, domain, or singularity information is missing, preserve the ambiguity.
