---
name: spectral-minimax-energy
description: Guide operator, matrix, discretization, and variational problems controlled by eigenvalues, singular values, resolvents, energy identities, spectral intervals, or best worst-case polynomials. Use when a sharp spectral or energy bound must be proved.
---

# Spectral Minimax Energy

## Problem Pattern

Identify the operator, admissible class, norm or energy, and spectral boundary that controls the requested estimate or extremum.

## Recognition And Objects

- Signals: spectral interval, condition number, operator norm, resolvent, singular values, Rayleigh quotient, best polynomial, stability factor, energy estimate, and variational eigenvalue.
- Objects: finite matrices, integral operators, differential operators, discretizations, and quadratic functionals.

## Method Selection

Use spectral decomposition or singular values for exact operator data. Use Chebyshev alternation only after proving the admissible minimax class. Use Rayleigh-Ritz or a min-max principle for variational eigenvalues. Use energy identities for PDEs and stability. For nonnormal operators calculate resolvent or singular values directly. Derive discrete eigenvectors from boundary conditions.

## Code And Verification

Use symbolic eigenpair substitution, high-precision residuals, sparse small-grid experiments, interval root isolation, and parameter sweeps. Verify boundary conditions, normalization, extremal endpoints, energy identities, and whether a candidate is merely feasible or genuinely optimal.

## Failure Patterns

Do not call a feasible product a minimax solution without an alternation or dual proof. Do not use normal-matrix intuition for a nonnormal resolvent, drop mesh factors, confuse A-stability with L-stability, or claim an infimum is attained without compactness or coercivity.
