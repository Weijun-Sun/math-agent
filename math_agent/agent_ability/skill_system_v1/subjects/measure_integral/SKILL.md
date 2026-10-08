---
name: subject-measure-integral
description: Optional measure-and-integration definitions and hypothesis checks.
metadata:
  subject_id: measure_integral
  profile: knowledge_only
  source_coverage: covered
---

# Measure and Integration

This is a compact knowledge aid for definition and condition checks. It is optional; the Intern must still identify the integration notion and use the hypotheses in the problem.

## Knowledge
- Lebesgue integrability requires measurability and finite integral of the absolute value.
- Riemann integrability and Lebesgue integrability are different notions with different hypotheses; boundedness and the domain matter for the usual Riemann criterion.
- Almost everywhere equality is weaker than pointwise equality and preserves an integral only under the relevant integrability conditions.
- Statements about measure zero, measurable functions, convergence, and integrability must retain the underlying measure space.

## Method
- No separate method route is injected for this knowledge-first profile. Use the definitions as a short checklist, not as a substitute for interpreting the statement.

## Problem Types
- Objective questions: identify the integration notion, domain, measure, quantifiers, and required conclusion before selecting an option.
- Exact calculation: distinguish an integral value from an integrability claim and verify that the function and domain match.
- Condition questions: separate sufficient, necessary, and equivalent conditions.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Track object, measure space, integration notion, hypotheses, target claim, evidence, and any unresolved condition.
- Resolve whether a phrase means pointwise, almost everywhere, in measure, or in an integral sense before applying a standard fact.
- For a short knowledge item, stop after the definition and condition check; do not manufacture a long derivation.

## Verification
- Check measurability, domain, finiteness, and the quantifier used by the conclusion.
- When replacing a function by an almost-everywhere equal version, verify that the requested quantity is invariant under that replacement.
- Test a claimed equivalence against a function or domain at the boundary of its hypotheses when a condition is uncertain.

## Safety
- Do not transfer a sufficient condition between Riemann and Lebesgue integration without checking hypotheses.
- Do not treat almost everywhere equality as pointwise equality or infer integrability from a finite sample of values.
- If the measure space or integration convention is unspecified and changes the answer, state the dependency rather than guessing.
