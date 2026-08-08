---
name: ordinary-differential-equations-error-cases
description: Error cases and corrected approaches collected from system tests for ordinary_differential_equations. Load when diagnosing a failure or planning a safer retry in this category.
when_to_use: Load after a failed attempt or when diagnosing a category-specific error.
user-invocable: false
---

# ordinary_differential_equations Error Cases

This folder stores failed solving traces together with the first error location and the
corrected mathematical idea. It is a diagnostic memory, not a source of verified facts.

## Required case record

For every case, record:

- case_id and source trace or problem index
- problem signature and subtopic
- first_error_stage and target step
- observed incorrect claim or behavior
- error type and concrete evidence
- preserved correct facts
- corrected approach
- prevention rule for Planner, Solver, Tool, or Finalizer

## Use

- Search this folder before retrying a failed method.
- Reuse only the corrected idea and its conditions, never the failed conclusion.
- Do not promote an error-case note directly into the Fact Ledger.
- Keep one case per file or one JSON object per line when the collection grows.
