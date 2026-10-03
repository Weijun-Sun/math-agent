---
name: subject-functional-analysis
description: Subject profile for functional-analysis spaces and operators; conservative until source coverage is established.
metadata:
  subject_id: functional_analysis
  profile: method_allowed
  source_coverage: coverage_gap
---

# Functional Analysis

This optional domain profile is coverage-gated and is not automatically injected until a source-supported bundle exists. It records what must be kept distinct in an operator problem.

## Knowledge
- Keep the space, norm or topology, operator domain and codomain, linearity, boundedness, and convergence mode explicit.
- Strong, weak, pointwise, norm, and uniform convergence are different claims.
- Boundedness, continuity, compactness, completeness, duality, and an adjoint relation depend on the specified spaces and topology.

## Method
- Check whether a claim concerns boundedness, continuity, compactness, weak convergence, or a dual relationship before applying an equivalence.
- Prefer a representation that preserves the operator domain, topology, and quantifier scope.
- Treat finite-dimensional intuition as a candidate analogy until the infinite-dimensional hypotheses are checked.

## Problem Types
- Definition questions: identify space, norm, topology, operator, and convergence mode.
- Structural reasoning: track which property is preserved by the stated map or limit operation.
- Computation: distinguish a finite representation from the operator statement it is meant to approximate.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain spaces, operator, topology, hypotheses, reliable facts, unresolved answer dependencies, and stop condition.
- Label finite-dimensional examples as evidence about an example, not as a universal operator fact.
- If the problem names only generic matrices or numerical conditioning, recheck higher algebra or numerical analysis routing.

## Verification
- Check domains and codomains, norm or topology, quantifier scope, and convergence mode before accepting a conclusion.
- Test an infinite-dimensional edge case when a finite-dimensional transfer is being proposed.
- Verify that a limit operation is justified in the stated topology and that the operator is defined on the relevant set.

## Safety
- This profile is coverage-gated; do not inject it from generic words such as space, operator, or convergence alone.
- Do not transfer finite-dimensional equivalences without their hypotheses.
- If the topology, norm, or domain is missing, preserve the unresolved dependency.
