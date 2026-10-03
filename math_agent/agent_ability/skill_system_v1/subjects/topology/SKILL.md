---
name: subject-topology
description: Optional topology definitions and underlying-space discipline.
metadata:
  subject_id: topology
  profile: method_allowed
  source_coverage: covered
---

# Topology

This optional Skill keeps topological definitions tied to the underlying space. It does not replace the problem's topology with the usual Euclidean one.

## Knowledge
- Compactness is defined by open covers; open, closed, compact, connected, and continuous are distinct properties.
- The underlying space and topology determine which neighborhoods, closures, convergence statements, and equivalences are valid.
- Closed-and-bounded characterizations are specific to suitable Euclidean settings, not arbitrary topological spaces.

## Method
- Keep the underlying space, topology, map, and requested invariant explicit before transferring a familiar equivalence.
- Prefer a representation that exposes the open sets or neighborhoods relevant to the target rather than importing metric intuition.
- Track whether a claim is local, subspace-relative, or global and whether the map is between the stated spaces.

## Problem Types
- Objective questions: compare each option with the definition and the stated underlying space.
- Structural reasoning: track which topological property is required and which stronger property is irrelevant.
- Exact calculation: preserve subspace, quotient, product, or induced-topology conventions.

## Process
- Keep target, representation or model, reliable facts, unresolved answer dependencies, bottleneck, and stop condition explicit; for a short item this may be a one-line audit.
- Maintain underlying space, topology, objects, maps, reliable facts, unresolved answer dependencies, and stop condition.
- Mark a Euclidean example as evidence about that space only; do not silently generalize it.
- If the wording does not identify a topology or space and the answer depends on it, keep routing or interpretation unresolved.

## Verification
- Check open-cover, neighborhood, subspace, and continuity definitions against the actual space and topology.
- Test a closed-and-bounded or sequence-based claim outside the Euclidean setting when that distinction matters.
- Verify that a map's domain, codomain, and topology are the ones used in the conclusion.

## Safety
- Do not transfer Euclidean equivalences to a general topological space without their hypotheses.
- Do not conflate open, closed, compact, connected, and bounded properties.
- If the underlying space or topology is unspecified, do not silently choose the standard one.
