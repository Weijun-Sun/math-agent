---
name: linear-algebraic-invariants
description: Guide structural linear algebra problems determined by rank, nullity, determinant, Jordan or rational form, Smith form, invariant factors, centralizers, finite-field matrices, or module quotients. Use when a canonical invariant is the actual target.
---

# Linear Algebraic Invariants

## Problem Pattern

Translate the requested structure into basis-independent invariants before choosing coordinates. Keep ordered, labeled, or repeated objects distinct from quotient classes.

## Recognition And Objects

- Signals: ranks of powers, nilpotent blocks, minimal and characteristic polynomials, invariant factors, Smith normal form, commuting operators, centralizers, matrix equations, and finite-field exact matrices.
- Objects: vector spaces, modules, matrices, operators, chain-complex maps, and finite-field linear systems.

## Method Selection

Use rank differences to reconstruct nilpotent block counts. Use characteristic and minimal polynomials together for canonical-form constraints. Use Smith form for integer modules and abelian quotients. Use determinant lemmas for low-rank updates and Gaussian elimination for exact rank or commutation equations. Use finite-field arithmetic rather than floating point.

## Code And Verification

Use exact row reduction, symbolic determinants, Smith-form routines, nullity tables, and direct matrix multiplication. Verify dimensions, polynomial degree sums, powers of reconstructed blocks, divisibility of Smith entries, and all commutation or rank constraints.

## Failure Patterns

Watch for group-order formulas applied to ordered tuples, silently forbidding zero or repeated vectors, inferring Jordan blocks from eigenvalues alone, reversing chain-complex matrix orientation, floating-point rank at exact singularity, and quotienting labeled data by a basis change.
