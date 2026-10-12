---
name: subject-discrete-mathematics
description: Optional discrete-mathematics knowledge and structural attention preferences.
metadata:
  subject_id: discrete_mathematics
  profile: method_allowed
  source_coverage: covered
---

# Discrete Mathematics

This is an optional external aid. It supplies distinctions and attention priorities; the problem statement, reliable evidence, and Intern's own reasoning remain authoritative.

## Knowledge
- Keep labels, order, orientation, repetition, and boundary conventions explicit when objects are counted.
- A finite computation can settle only the finite target it actually covers. A pattern from small cases is evidence, not a general fact.
- A local transition rule does not by itself determine a global path, cycle, coloring, tiling, or game outcome.
- Translate every signed difference or index relation in both directions before naming an edge orientation; check an ordinary boundary and any wraparound boundary separately.

## Method
- Before expanding cases, identify which distinctions can change the requested answer.
- Prefer a representation that makes many configurations obey one rule and keeps the target quantity visible.
- When a search branches, record whether the unresolved answer dependency became smaller; stop expanding if only bookkeeping grows.
- For coordinate-defined graphs or paths, write the actual successor relation and test it at a representative interior point and each special boundary before using a visual intuition.

## Problem Types
- Counting: define the object, equality convention, ordering, labels, and multiplicities before counting.
- Structural reasoning: track the state space, invariants or constraints, and the exact family still unresolved.
- Finite computation: state the full domain, boundary, direction, and stopping condition before using compute_agent; a small probe may audit the model but cannot replace the full target.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain six live fields: target, representation, reliable facts, unresolved answer dependencies, bottleneck, and stop condition.
- Mark conjectures and finite observations as tentative until the stated target is covered or a valid derivation supports them.
- If cases grow for two rounds without shrinking the dependency, reconsider the representation before adding more cases.

## Verification
- Check a small instance with changed parameters, boundary cases, and the interpretation of equality or orientation.
- For graph, cycle, permutation, or tiling claims, test a reversal, wraparound, or alternative arrangement when the statement permits one.
- A checker must encode the problem's definition, not an unproved pattern inferred from the first examples.

## Safety
- Do not inject a named algorithm, theorem, proposed result, or problem-specific route from this profile.
- Do not promote enumeration output to a universal conclusion; report the covered range and remaining dependency.
- If a corrected direction, endpoint, or wraparound rule changes an earlier representation, invalidate dependent claims before continuing.
- If the object identity, counting convention, or boundary is ambiguous, pause or return the ambiguity instead of silently choosing one.
