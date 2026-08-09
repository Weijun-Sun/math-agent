---
name: existence-uniqueness-obstructions
description: Guide existence, uniqueness, classification, global continuation, compatibility, nonexistence, and counterexample proofs. Use when a problem asks whether an object or solution exists, whether it is unique, or which exact conditions make it possible.
---

# Existence Uniqueness Obstructions

## Problem Pattern

State the object class and hypotheses, prove necessity and sufficiency separately, and use a concrete invariant or counterexample when existence fails.

## Recognition And Objects

- Signals: necessary and sufficient, unique solution, all solutions, global extension, obstruction, compatibility condition, well-posedness, counterexample, and simple versus multiple root.
- Objects: differential or integral solutions, holomorphic branches, measures, topological spaces, kernels, and variational minimizers.

## Method Selection

Use kernel-range orthogonality for linear equations. Use compactness, coercivity, or a fixed-point principle for attainment. Use periods, winding, monodromy, or boundary compatibility for global obstructions. Use continuation or an energy estimate for global existence. Construct a counterexample that satisfies every hypothesis but violates the proposed conclusion.

## Code And Verification

Substitute candidates into every condition, check rank and compatibility, verify boundary data, search small counterexamples, and use numerical continuation only to discover patterns. A failed numerical solve is not a nonexistence proof.

## Failure Patterns

Do not prove only that one candidate works, equate directional derivatives with differentiability, cite a theorem without its domain or compactness assumptions, ignore atoms or boundary terms, call a local solution global, or leave a counterexample's hypotheses unchecked.
