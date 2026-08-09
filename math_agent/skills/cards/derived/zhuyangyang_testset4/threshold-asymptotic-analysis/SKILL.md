---
name: threshold-asymptotic-analysis
description: Guide parameter classifications, endpoint and singularity tests, convergence rates, local error orders, boundary layers, and sharp asymptotic limits. Use when equality cases and a controlled remainder determine the answer.
---

# Threshold Asymptotic Analysis

## Problem Pattern

Separate regular, singular, endpoint, and tail regions; derive necessary and sufficient thresholds and then control the first nonzero correction.

## Recognition And Objects

- Signals: classify all parameter ranges, critical exponent, absolute versus conditional convergence, integrability, uniform integrability, blow-up, local error order, boundary layer, o-term, and sharp rate.
- Objects: sequences, series, improper integrals, parameter families, iterative errors, and singular kernels.

## Method Selection

Use scaling and dominant balance first. Use endpoint comparison for integrability. Use Taylor expansion only with a uniform or summable remainder. Use Dirichlet or Abel tests for oscillation. Use matched asymptotics for separated scales. Use telescoping correction sequences when a constant term must be shown to converge.

## Code And Verification

Use symbolic series expansion, high-precision residuals, log-log experiments only for conjectures, and sampling on both sides of critical parameters. Verify every equality case, majorant, tail estimate, and sign of the first correction.

## Failure Patterns

Do not take pointwise limits through a scaled expression, extend a local remainder globally, confuse boundedness with convergence, declare every oscillatory integral convergent, reverse the first correction sign, or prove only sufficiency while omitting critical necessity.
