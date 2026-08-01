# Graph Basics

## 1. Recognition Signals

- vertex, edge, degree, path, cycle, connectivity
- directed graph, undirected graph, weighted graph
- adjacency matrix, isomorphism, shortest path

## 2. Core Objects

- graphs, subgraphs, walks, trails, paths, components

## 3. Subtypes

- connectivity and components
- degree arguments
- Euler and Hamilton style questions
- shortest path questions
- graph isomorphism checks

## 4. Method Selection

- Use degree counting for local constraints.
- Use BFS/DFS for connectivity and reachability.
- Use Euler criteria when all degrees matter.
- Use shortest-path algorithms for weighted paths.
- Use invariant or contradiction for impossibility proofs.

## 5. Standard Flow

1. Identify graph type and objective.
2. Check whether the graph is directed, weighted, or simple.
3. Apply the matching graph tool: degree, traversal, or path logic.
4. Prove the conclusion or build the requested object.
5. Verify on a small drawing or adjacency list.

## 6. Common Errors

- confusing walk, trail, and path
- forgetting direction or weights
- assuming connectivity from a local degree condition

## 7. Tool Mapping

- BFS/DFS
- small graph checks
- adjacency matrix inspection

## 8. Verification

- recompute degrees and connectivity on the given graph
- confirm all edges in the proposed path or cycle exist

