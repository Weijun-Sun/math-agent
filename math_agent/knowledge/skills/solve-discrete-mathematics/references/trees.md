# Trees

## 1. Recognition Signals

- tree, forest, leaf, rooted tree, spanning tree
- binary tree, Prüfer sequence, MST

## 2. Core Objects

- acyclic connected graphs
- rooted and ordered tree structures

## 3. Subtypes

- tree characterization
- spanning tree and minimum spanning tree
- rooted tree counting
- Prüfer encoding/decoding

## 4. Method Selection

- Use equivalent tree properties when helpful: connected + acyclic, or `n-1` edges.
- Use induction on vertex count for structural claims.
- Use Kruskal or Prim for minimum spanning tree tasks.
- Use Prüfer codes for labeled tree counting.

## 5. Standard Flow

1. Confirm the object is a tree or needs to be built as one.
2. Check the basic invariants: vertices, edges, acyclicity.
3. Apply the specific tree method.
4. Verify the result by edge count and connectivity.

## 6. Common Errors

- calling any connected graph a tree
- forgetting the `n-1` edge condition
- mixing rooted-tree order with undirected tree structure

## 7. Tool Mapping

- tree edge count checks
- MST algorithm simulation on small inputs

## 8. Verification

- confirm connectivity and acyclicity
- check that deleting any edge breaks connectivity

