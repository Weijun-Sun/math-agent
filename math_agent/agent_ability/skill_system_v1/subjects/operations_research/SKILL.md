---
name: subject-operations-research
description: Optional operations-research definitions and optimization-model checks.
metadata:
  subject_id: operations_research
  profile: knowledge_only
  source_coverage: covered
---

# Operations Research

This knowledge-first Skill keeps an optimization model's semantics visible. It is optional and must not invent a constraint, sign convention, or optimality claim.

## Knowledge
- Separate decision variables, feasible constraints, objective, optimization direction, and integrality or sign restrictions.
- Feasibility is not optimality. A bound, a relaxation, and an attained optimum are different claims.
- A linear-programming dual depends on the primal objective direction, inequality directions, and variable signs.

## Method
- No separate method route is injected for this knowledge-first profile. Use model and convention checks before selecting a statement.

## Problem Types
- Objective questions: identify variables, feasible set, objective direction, and transformed-model convention.
- Exact calculation: distinguish a feasible value, a bound, and an optimal value.
- Model translation: preserve every sign, inequality, coefficient, and domain restriction.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain model, variables, constraints, objective, reliable evidence, unresolved answer dependencies, and stopping condition.
- For a short question, audit the convention that controls the requested result and stop once the target is determined.
- If a candidate solution violates a constraint, mark it infeasible rather than repairing it silently.

## Verification
- Substitute a candidate into every constraint and check the objective direction and domain restrictions.
- For a dual or transformed model, compare each variable, constraint, sign, and objective term with the stated source model.
- Distinguish a certificate or bound from an attained optimum and verify the conditions needed for equality.

## Safety
- Do not infer optimality from feasibility or from a local improvement.
- Do not apply a memorized dual template without fixing primal conventions.
- If a sign, inequality, or objective direction is missing, keep the answer dependency explicit.
