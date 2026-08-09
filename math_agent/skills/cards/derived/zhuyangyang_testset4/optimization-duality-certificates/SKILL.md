---
name: optimization-duality-certificates
description: Guide minima, maxima, sharp constants, best approximation, robust optimization, regression risk, policies, and certified bounds. Use when a feasible candidate is not enough and optimality must be established.
---

# Optimization Duality Certificates

## Problem Pattern

Write the feasible set and objective, identify a candidate, and produce a lower or upper certificate that closes the optimality gap.

## Recognition And Objects

- Signals: minimize, maximize, sharp, best approximation, dual, KKT, robust uncertainty, estimator risk, optimal policy, relaxation, and integrality gap.
- Objects: vectors, functions, policies, linear programs, convex programs, estimators, and variational quotients.

## Method Selection

Use primal-dual equality and complementary slackness for linear or convex programs. Use active-set or extreme-point analysis for small finite models. Use a variational formulation for functional objectives. Use dynamic programming optimality equations for finite-horizon decisions. Derive robust constraints through the support function of the uncertainty set. Compare competing bounds under the actual parameter regime.

## Code And Verification

Use exact active-set enumeration, symbolic KKT systems, rational dual certificates, small-instance enumeration, and solver experiments for conjectures. Verify primal feasibility, dual feasibility, objective equality or a valid gap, complementary slackness, and degenerate or boundary regimes.

## Failure Patterns

Do not give a feasible construction without a matching bound, invoke KKT without qualifications, call a relaxation exact without an integrality argument, miss a boundary active set, confuse bias, variance, and risk, or report a numerical optimum without a certificate.
