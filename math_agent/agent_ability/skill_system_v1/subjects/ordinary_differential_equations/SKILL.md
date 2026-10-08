---
name: subject-ordinary-differential-equations
description: Subject profile for ordinary differential equations; conservative until source coverage is established.
metadata:
  subject_id: ordinary_differential_equations
  profile: method_allowed
  source_coverage: coverage_gap
---

# Ordinary Differential Equations

This optional domain profile is coverage-gated and is not automatically injected until a source-supported bundle exists. It supplies semantic checks rather than a prescribed solution method.

## Knowledge
- Separate the differential equation, independent variable, initial or boundary data, solution class, interval, and requested property.
- Existence, uniqueness, continuation, stability, and an explicit formula are different claims with different hypotheses.
- A numerical trajectory and an exact solution statement have different scopes and error meanings.

## Method
- Preserve the distinction between local and global existence, initial data and boundary data, and the solution object and its approximation.
- Prefer a state description that keeps the equation, coefficients, domain, and requested property visible.
- When a route produces a formula, check that it satisfies the original equation and data before treating it as a solution.

## Problem Types
- Definition questions: identify order, domain, regularity, data, and solution notion.
- Exact calculation: distinguish a candidate expression from a verified solution.
- Structural reasoning: track which claim is controlled by the stated hypotheses.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain equation, domain, data, solution class, reliable facts, unresolved answer dependencies, and stop condition.
- Mark local computations and finite numerical experiments as limited evidence.
- If the problem is actually a partial differential equation or a numerical scheme question, return to subject routing instead of borrowing this profile.

## Verification
- Substitute a candidate into the equation and check all initial or boundary data and the claimed interval.
- Check regularity and coefficient assumptions before applying an existence or uniqueness conclusion.
- Test whether a local conclusion is being extended beyond the interval or conditions actually established.

## Safety
- This profile is coverage-gated; do not inject it merely because an equation or derivative appears.
- Do not infer existence, uniqueness, stability, or global behavior from a short numerical trace.
- If the solution class, interval, or data are incomplete, keep the dependency unresolved.
