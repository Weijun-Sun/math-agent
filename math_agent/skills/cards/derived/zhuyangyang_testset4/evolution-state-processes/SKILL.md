---
name: evolution-state-processes
description: Guide recurrence, Markov, stochastic, ODE, PDE, conservation-law, and time-stepping problems where data evolve through transitions. Use when initial or boundary data and a state trajectory, hitting event, stability regime, or propagation property are central.
---

# Evolution State Processes

## Problem Pattern

Define the state, transition or differential law, initial data, boundary data, stopping convention, and invariant before solving.

## Recognition And Objects

- Signals: recurrence, initial or boundary value, absorbing state, hitting time, Markov chain, martingale, SDE, characteristics, finite propagation, semigroup, or time stepping.
- Objects: discrete states, transition kernels, trajectories, fields, generators, and conserved quantities.

## Method Selection

Use finite-state DP or transition matrices for exact discrete processes. Use first-step equations for hitting probabilities and expected times. Use characteristics only while the characteristic map is invertible. Use Fourier or eigenfunction expansion when the boundary geometry diagonalizes the operator. Use martingale or change-of-measure arguments only after checking filtration and integrability conditions. Use energy identities for propagation and stability.

## Code And Verification

Use exact matrix powers, state-space BFS/DP, symbolic recurrence generation, residual checks, and boundary checks. Simulation is a diagnostic only; report its uncertainty and never use it as a proof.

## Failure Patterns

Guard against wrong time direction, missing absorbing or terminal states, treating an unconstrained total as the target, continuing characteristics after shock formation, optional stopping without hypotheses, and confusing numerical trajectories with a theorem.
