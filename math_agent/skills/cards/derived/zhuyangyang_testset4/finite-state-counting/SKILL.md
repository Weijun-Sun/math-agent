---
name: finite-state-counting
description: Guide exact reasoning for finite objects built by local choices, transitions, occupancy constraints, automata, games, graphs, or labeled assignments. Use when the target is an exact count, finite classification, reachability result, or winning status and a compact state can summarize the past.
---

# Finite State Counting

## Problem Pattern

Reduce a finite construction to a state graph, a constrained assignment, or a family of intersections. The Skill narrows the state representation and counting method; it does not supply a problem-specific answer.

## Recognition And Objects

- Signals: local forbidden patterns, residue/parity conditions, bounded occupancy, onto constraints, connected graphs, automata, impartial moves, or exact finite enumeration.
- Objects: states, transitions, words, assignments, graphs, partitions, matchings, and terminal positions.

## Method Selection

1. Define the smallest sufficient state, including boundary flags and every statistic required by the question.
2. Use dynamic programming or a transfer matrix when future extensions depend only on that state.
3. Use inclusion-exclusion or rook methods when forbidden events have simpler intersections than direct assignments.
4. Use generating functions when object sizes or component types combine additively.
5. Use component decomposition or deletion-contraction for graph counts.
6. Use Sprague-Grundy recursion and xor for a disjoint impartial sum.
7. Use exhaustive enumeration only after bounding the state space.

## Code And Verification

Prefer exact integer Python, memoized recursion, bitmasks, graph traversal, and partition refinement. Code output is a Candidate Artifact, not a proof.

Check small instances by brute force, sum states against an unconstrained total, verify initial and terminal conditions, test cyclic wrap-around, and compare two independent exact formulations when possible.

## Failure Patterns

Guard against dependent events treated as independent, missing labels or empty objects, forgetting cyclic boundaries, adding game values instead of using the composition rule, and using small experiments as general proofs.
