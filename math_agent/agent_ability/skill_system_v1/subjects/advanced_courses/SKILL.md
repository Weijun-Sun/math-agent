---
name: subject-advanced-courses
description: Conservative fallback profile for advanced or mixed-course questions.
metadata:
  subject_id: advanced_courses
  profile: method_allowed
  source_coverage: coverage_gap
---

# Advanced and Non-basic Courses

This is an optional broad routing label, not a mathematical domain. It is coverage-gated and must not be injected merely because a problem is difficult or broad.

## Knowledge
- A concrete subject must be identified before a domain-specific prior is useful.
- The word broad, advanced, or difficult describes scope, not a theorem, method, or object.
- Routing uncertainty is itself state: preserve candidate domains and the evidence that would distinguish them.

## Method
- First identify the concrete subject, target object, and answer type; do not use this broad profile as a substitute for routing.
- Prefer the smallest representation that preserves the problem's actual conditions while the domain remains uncertain.
- Switch to a subject-specific Skill only when new wording or metadata provides positive evidence.

## Problem Types
- Mixed questions: separate each subproblem by concrete subject before applying any preference.
- Objective questions: use definitions and conditions from the identified domain, not the difficulty label.
- Complex calculation: call compute_agent only after the mathematical target and executable scope are explicit.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain routing candidates, evidence, target, reliable facts, unresolved dependencies, bottleneck, and stop condition.
- Keep a NONE decision available; a vague broad label should not force injection.
- Once the subject is identified, retire this fallback and load only the relevant subject bundle.

## Verification
- Verify that the selected subject explains the defining objects and requested output, not just generic words such as equation or function.
- Check close alternatives before committing to a domain-specific Skill.
- If no candidate has positive, discriminating evidence, return NONE and continue with the Intern alone.

## Safety
- This profile is coverage-gated and is not a universal advanced-mathematics method.
- Do not invent a subject, theorem, formula, or proposed result to make routing appear complete.
- Do not let difficulty or answer format override explicit domain evidence.
