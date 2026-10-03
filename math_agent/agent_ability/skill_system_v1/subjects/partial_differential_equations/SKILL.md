---
name: subject-partial-differential-equations
description: Optional PDE semantics and continuous-versus-discrete process preferences.
metadata:
  subject_id: partial_differential_equations
  profile: method_allowed
  source_coverage: covered
---

# Partial Differential Equations

This optional Skill keeps PDE objects and approximation scopes separate. It does not choose a named discretization or supply a solution.

## Knowledge
- Record the domain, differential operator, coefficients, source data, boundary or initial data, solution notion, and requested output.
- Classical, weak, and numerical solutions are different objects with different regularity and verification obligations.
- A continuous PDE and its discretization can have different boundary, stability, and error behavior.

## Method
- Keep operator, domain, data, solution notion, and requested output explicit before simplifying.
- Prefer a representation that controls the whole stated domain and keeps boundary behavior visible.
- When an approximation is involved, preserve the correspondence between the continuous target and the discrete quantity; do not substitute one for the other.

## Problem Types
- Definition questions: distinguish operator type, domain, data, regularity, and solution concept.
- Exact calculation: verify that the reported quantity belongs to the continuous problem or is explicitly a discrete approximation.
- Structural reasoning: track which conclusion depends on coefficients, boundary data, or regularity.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain operator, domain, data, solution notion, reliable facts, unresolved answer dependencies, bottleneck, and stop condition.
- Treat an interior computation or mesh result as local or discrete evidence until boundaries and the requested scope are covered.
- If the dominant object is a finite-difference or conditioning question without a PDE target, reconsider numerical-analysis routing.

## Verification
- Check the equation, domain, boundary or initial data, regularity, and solution notion independently.
- Test boundary residuals as well as interior residuals for a computed candidate.
- Compare mesh or precision changes only after confirming that the same continuous target and boundary convention are being approximated.

## Safety
- Do not turn a discretized value into an exact PDE solution or a convergence claim without the relevant assumptions.
- Do not infer a global solution property from one interior sample or one mesh.
- If the domain, data, or solution notion is missing, preserve the unresolved dependency.
