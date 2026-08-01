# Coloring and Planarity

## 1. Recognition Signals

- vertex coloring, edge coloring, chromatic number
- clique, independent set, planar graph, face, Euler formula
- `K5`, `K3,3`

## 2. Core Objects

- color classes, planar embeddings, faces, subgraphs

## 3. Subtypes

- coloring upper bounds
- coloring lower bounds
- planarity tests
- nonplanarity proofs

## 4. Method Selection

- Use greedy coloring for upper bounds.
- Use clique size or degree arguments for lower bounds.
- Use Euler formula for planar edge bounds.
- Use forbidden-subgraph reasoning for nonplanarity.

## 5. Standard Flow

1. Identify whether the task is coloring or planarity.
2. Compute obvious lower or upper bounds.
3. Apply the relevant planar inequality or coloring strategy.
4. Produce the coloring or nonplanarity argument.
5. Verify against the graph size and structure.

## 6. Common Errors

- confusing chromatic number with clique number
- using Euler formula without checking planarity
- assuming a greedy coloring is optimal

## 7. Tool Mapping

- small graph coloring search
- edge bound checks for planar candidates

## 8. Verification

- verify every adjacent pair has different colors
- check Euler-based bounds with the correct counts

