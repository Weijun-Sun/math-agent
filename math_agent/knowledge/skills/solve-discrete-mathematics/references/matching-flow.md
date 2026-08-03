# Matching and Flow

## 1. Recognition Signals

- bipartite graph, matching, perfect matching
- Hall condition, neighborhood `N(S)`
- augmenting path, max flow, min cut
- edge-disjoint or vertex-disjoint paths

## 2. Core Objects

- bipartite partitions, matchings, capacities, cuts

## 3. Subtypes

- perfect matching existence
- maximum matching
- Hall condition proof
- flow reduction
- disjoint path formulation

## 4. Method Selection

- Use Hall's theorem for bipartite perfect matching.
- Use augmenting paths for constructive matching arguments.
- Use max-flow/min-cut for capacity or assignment style problems.
- Use counting across a cut when the graph is regular or symmetric.

## 5. Standard Flow

1. Check whether the graph is bipartite and how it is partitioned.
2. Identify whether the target is existence, size, or construction.
3. Test Hall conditions or build a flow network.
4. Extract the matching or prove impossibility.
5. Verify the cardinality or coverage condition.

## 6. Common Errors

- applying Hall to a non-bipartite graph
- using the wrong side for `S`
- proving a matching exists without covering all vertices

## 7. Tool Mapping

- small graph brute force
- Hall subset checks
- flow simulation on finite instances

## 8. Verification

- confirm every matched edge respects the bipartition
- check the matching size against the target

