---
name: subject-statistical-inference
description: Optional statistical definitions and assumption checks for short knowledge questions.
metadata:
  subject_id: statistical_inference
  profile: knowledge_only
  source_coverage: covered
---

# Statistical Inference

This knowledge-first Skill supports precise reading of statistical terms. It is optional and must not invent a population model, estimator, or uncertainty claim.

## Knowledge
- Keep population, observed data, parameter, estimator, estimate, and uncertainty statement distinct.
- Variance is the square of standard deviation; both differ from range and interquartile range.
- Heteroskedasticity means nonconstant conditional error variance. It affects conventional uncertainty calculations, but does not alone imply coefficient bias under exogeneity.
- Descriptive summaries, confidence statements, and hypothesis-test conclusions answer different questions.

## Method
- No separate method route is injected for this knowledge-first profile. Use definitions and stated assumptions as a short audit.

## Problem Types
- Objective questions: identify the statistical object, target parameter, assumptions, and requested interpretation before choosing a statement.
- Exact calculation: preserve the estimator definition, denominator convention, and units.
- Inference questions: distinguish a sample result from a population claim and identify the uncertainty procedure.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain population, data, parameter, estimator, assumptions, evidence, unresolved answer dependencies, and stopping condition.
- For a short item, use the minimum definition and condition check needed to exclude incompatible options.
- If the wording does not specify the model or uncertainty convention, do not silently supply one.

## Verification
- Check whether the requested quantity is variance, standard deviation, a parameter, an estimator, or an inferential statement.
- Check denominator, independence, variance structure, and sampling assumptions when a numerical claim depends on them.
- Test universal wording against a simple counterexample or a changed assumption when appropriate.

## Safety
- Do not turn a descriptive statistic into a causal or population conclusion without a model and uncertainty statement.
- Do not treat heteroskedasticity, non-significance, or a single sample as proof of a stronger claim.
- If the target statistical object or convention is ambiguous, state it rather than selecting a familiar substitute.
