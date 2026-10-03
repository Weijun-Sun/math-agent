---
name: subject-probability
description: Optional probability modeling and assumption-checking preferences.
metadata:
  subject_id: probability
  profile: method_allowed
  source_coverage: covered
---

# Probability

This optional Skill supplies modeling checks. It does not add an independence assumption, a distribution, or a numerical answer that is absent from the problem.

## Knowledge
- State the sample space or random model, random objects, event, and requested quantity explicitly.
- Independence, identical distribution, conditioning, and exchangeability are distinct assumptions; none should be inferred from similar wording.
- Probability, expectation, variance, a conditional quantity, and a tail bound are different targets.

## Method
- Translate the statement into random objects and events before calculating.
- Preserve dependence and conditioning through simplification; choose a representation that exposes which information is shared and which is conditional.
- Use a small model or simulation to audit an interpretation, not to replace the stated probability model or establish a general claim.

## Problem Types
- Exact calculation: fix the sample model, event, multiplicity, and conditioning information before computing.
- Counting probability: define the sample space and whether outcomes are equally likely before using a ratio.
- Structural reasoning: track the random quantity whose distribution or expectation is actually requested.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain model, assumptions, event or random variable, reliable evidence, unresolved answer dependencies, bottleneck, and stop condition.
- Label finite experiments and approximations as evidence with a scope; do not promote them to a distributional fact.
- If two interpretations produce different answers, stop the calculation and surface the missing modeling assumption.

## Verification
- Check total probability, range, normalization, conditioning event, and limiting or boundary cases when applicable.
- Test whether an independence shortcut changes under a dependent construction or shared variable.
- Compare a computed expectation or probability against a simple bound or complement relation when cheap.

## Safety
- Do not silently assume independence, replacement, identical trials, or a named distribution.
- Do not infer a population conclusion from a few simulated or enumerated outcomes.
- If the sample model, event, or conditioning is incomplete, report the unresolved dependency instead of fabricating a value.
