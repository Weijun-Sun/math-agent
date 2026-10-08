---
name: subject-linear-regression
description: Optional linear-regression definitions and model-assumption checks.
metadata:
  subject_id: linear_regression
  profile: knowledge_only
  source_coverage: covered
---

# Linear Regression

This knowledge-first Skill keeps model, estimation, and inference claims separate. It is optional and must not infer a causal model or a selection rule from incomplete wording.

## Knowledge
- Separate the conditional-mean model, design matrix, error assumptions, coefficient target, estimator, and inference procedure.
- Ordinary least squares minimizes residual sum of squares under its stated setup; this does not by itself establish causality or unbiasedness.
- Exogeneity, homoskedasticity, independence, and normality support different conclusions.
- Variable-selection rules depend on the specified criterion; one coefficient test is not a universal deletion rule.

## Method
- No separate method route is injected for this knowledge-first profile. Use the model and assumption distinctions as a short audit.

## Problem Types
- Objective questions: identify model form, estimator, error assumption, and inferential claim before selecting a statement.
- Exact calculation: preserve design, response, coefficient convention, and reported precision.
- Model comparison: distinguish predictive, descriptive, and causal targets before comparing models.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain target model, data, estimator, assumptions, evidence, unresolved answer dependencies, and stopping condition.
- For a short item, use the minimum assumption check needed to reject an incompatible statement.
- If the requested conclusion depends on an unprovided criterion or error structure, leave that dependency explicit.

## Verification
- Check whether the claim concerns coefficient bias, variance, prediction, fit, significance, or causality.
- Check exogeneity, variance structure, sample design, and the stated selection criterion before applying a standard fact.
- Verify that the final response names the requested object and does not substitute a residual, coefficient, or p-value for it.

## Safety
- Do not infer causality from regression language alone.
- Do not claim coefficient bias solely from heteroskedasticity or use a single non-significant test as a universal rule.
- Do not silently change the model, estimator, or uncertainty convention when the question is underspecified.
