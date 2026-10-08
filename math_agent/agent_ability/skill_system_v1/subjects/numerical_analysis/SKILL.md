---
name: subject-numerical-analysis
description: Optional numerical-analysis knowledge and approximation discipline.
metadata:
  subject_id: numerical_analysis
  profile: method_allowed
  source_coverage: covered
---

# Numerical Analysis

This optional Skill clarifies what a numerical result means. It does not replace the requested continuous problem, choose a method for the Intern, or turn an approximation into an exact answer.

## Knowledge
- Keep the mathematical target, discrete approximation, error notion, stability claim, and reported precision separate.
- A centered difference, iterative value, or discretized solution is an approximation whose validity depends on the stated smoothness, step size, norm, and stopping conditions.
- A condition number is tied to a chosen norm and conditioning question; it is not interchangeable with an error, residual, or convergence rate.

## Method
- Identify the continuous quantity and the numerical quantity before calculating either one.
- Preserve scale, units, precision, and local versus global scope through every transformation.
- Prefer a representation that exposes error propagation and conditioning; if more computation only prints digits, check whether those digits are justified.

## Problem Types
- Exact calculation: distinguish an exact symbolic value from a rounded or approximate output.
- Approximation: state the target, discretization, error measure, and precision requested.
- Stability or convergence: separate consistency, stability, convergence, and the norm or regime in which each is asserted.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain target, approximation, assumptions, error budget, evidence, unresolved answer dependencies, and stopping condition.
- After each computed value, ask what it establishes and what it does not establish about the target.
- If a result changes materially under precision, step size, scale, or a boundary choice, treat that dependency as unresolved rather than averaging it away.

## Verification
- Recompute with a smaller step or higher precision when affordable and compare against an independent residual, bound, or substitution check.
- Check boundary points and the requested norm; an interior calculation does not validate a boundary condition.
- Confirm that the final rounding is supported by the error estimate, not only by the display format.

## Safety
- Never present an approximation as an exact identity or infer a global error from a local statement without the required assumptions.
- Do not silently change the norm, mesh, step size, convergence criterion, or precision convention.
- If the requested error meaning or numerical convention is missing, state the ambiguity and avoid unsupported digits.
