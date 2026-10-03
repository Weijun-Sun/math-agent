---
name: subject-differential-geometry
description: Subject profile for differential-geometric objects; conservative until source coverage is established.
metadata:
  subject_id: differential_geometry
  profile: method_allowed
  source_coverage: coverage_gap
---

# Differential Geometry

This folder records a domain profile, but it is not automatically injected while source coverage is a gap. If enabled later, it remains an optional attention aid rather than a solution script.

## Knowledge
- Keep the manifold, local coordinates, tangent object, metric or connection, and transformation law explicit.
- A coordinate expression describes a geometric object only together with its coordinate domain and transformation behavior.
- Curvature, geodesics, differential forms, and tangent bundles are distinct objects; similar notation does not make their claims interchangeable.

## Method
- Compare coordinate-free and coordinate representations only after checking what information each preserves.
- Prefer a representation that exposes the requested invariant while retaining regularity, dimension, and chart assumptions.
- Treat a local calculation as local evidence until compatibility or the requested global property has been checked.

## Problem Types
- Definition questions: identify the geometric object, ambient manifold, and regularity assumptions.
- Computation: keep chart, parameterization, orientation, and convention fixed through the calculation.
- Structural reasoning: distinguish an invariant from a coordinate artifact.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain object, manifold, chart or representation, hypotheses, reliable facts, unresolved answer dependencies, and stop condition.
- Record whether each conclusion is local, coordinate-dependent, or global before using it in later reasoning.
- If the source question does not identify a concrete geometric target, return to routing rather than injecting a broad geometry prior.

## Verification
- Check transformation behavior under a second admissible coordinate description when the claim depends on coordinates.
- Check boundary, singular, and regularity assumptions before extending a local statement globally.
- Verify that the requested invariant is unchanged by the representation used to compute it.

## Safety
- This profile is coverage-gated and must not be used to fill a missing domain identification.
- Do not turn a coordinate calculation into a coordinate-free theorem without the required hypotheses.
- When conventions or regularity are missing, preserve the uncertainty and do not invent a geometric object.
