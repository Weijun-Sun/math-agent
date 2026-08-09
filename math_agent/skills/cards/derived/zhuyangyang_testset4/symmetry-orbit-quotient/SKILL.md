---
name: symmetry-orbit-quotient
description: Guide problems where rotations, reflections, relabelings, conjugation, or covering equivalence identify objects. Use when the answer is a number of orbits, a quotient classification, a stabilizer distribution, or an equivalence class under an explicit group action.
---

# Symmetry Orbit Quotient

## Problem Pattern

Make the acting group and its action explicit, then count or classify orbits without silently adding an action on labels or values.

## Recognition And Objects

- Signals: up to rotation/reflection, equivalent colorings, conjugacy, stabilizers, covering isomorphism, deck groups, or fixed configurations.
- Objects: finite configurations, permutations, group representations, fibers, and quotient classes.

## Method Selection

Use Burnside when fixed-point counts by group element are manageable. Use cycle indices or Pólya when colorings or labels factor by cycles. Use orbit-stabilizer for class sizes. Use canonical representatives when enumeration is small. For covering problems, distinguish based from unbased equivalence and use the induced permutation action.

## Code And Verification

Enumerate group elements or generators, compute fixed sets, canonicalize each object, and partition orbits. Verify the group order, action preservation, orbit-size sum, stabilizer-size relation, and all distinct conjugacy or reflection types. Do not quotient colors or labels unless the statement says so.

## Failure Patterns

Common errors are quotienting an unpermitted symmetry, merging different reflection types, missing nonidentity fixed points, confusing orbit and stabilizer sizes, confusing based and unbased objects, and treating a redundant relation as deletion of its associated cell.
