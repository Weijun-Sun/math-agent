"""Discrete Mathematics tools (????)."""

from __future__ import annotations

from collections import deque
from math import comb, perm
from typing import Any, Iterable, Sequence

import sympy


def set_union(sets: Sequence[Iterable[Any]]) -> set[Any]:
    """Description:
    Return the union of a JSON array of finite sets.

    Args:
        sets: A JSON array of finite sets, where each set is represented by a JSON array of elements.

    Returns:
        A JSON array containing the distinct computed elements described above.
    """

    result: set[Any] = set()
    for item in sets:
        result |= set(item)
    return result

def set_intersection(sets: Sequence[Iterable[Any]]) -> set[Any]:
    """Description:
    Return the intersection of a JSON array of finite sets.

    Args:
        sets: A JSON array of finite sets, where each set is represented by a JSON array of elements.

    Returns:
        A JSON array containing the distinct computed elements described above.
    """

    if not sets:
        return set()
    result = set(sets[0])
    for item in sets[1:]:
        result &= set(item)
    return result

def set_difference(a: Iterable[Any], b: Iterable[Any]) -> set[Any]:
    """Description:
    Return all elements in the first finite set that are absent from the second.

    Args:
        a: A JSON array representing the set from which elements are removed.
        b: A JSON array representing the set of elements to remove from a.

    Returns:
        A JSON array containing the distinct computed elements described above.
    """

    return set(a) - set(b)

def relation_properties(elements: Iterable[Any], relation: Iterable[tuple[Any, Any]]) -> dict[str, bool]:
    """Description:
    Determine whether a finite binary relation is reflexive, symmetric, transitive, and an equivalence relation.

    Args:
        elements: A JSON array containing the elements of the finite underlying set.
        relation: A JSON array of ordered pairs; each pair is a two-element array [first, second].

    Returns:
        A JSON object containing the computed fields described above.
    """

    elems = set(elements)
    rel = set(relation)
    reflexive = all((x, x) in rel for x in elems)
    symmetric = all((b, a) in rel for a, b in rel)
    transitive = all((a, d) in rel for a, b in rel for c, d in rel if b == c)
    return {"reflexive": reflexive, "symmetric": symmetric, "transitive": transitive, "equivalence": reflexive and symmetric and transitive}

def function_properties(domain: Iterable[Any], codomain: Iterable[Any], mapping: dict[Any, Any]) -> dict[str, bool]:
    """Description:
    Determine whether a finite mapping is well-defined, injective, surjective, and bijective.

    Args:
        domain: A JSON array containing the finite domain elements of the mapping.
        codomain: A JSON array containing the finite codomain elements of the mapping.
        mapping: A JSON object mapping each domain element, represented as a string key, to its image.

    Returns:
        A JSON object containing the computed fields described above.
    """

    dom = set(domain)
    cod = set(codomain)
    images = [mapping.get(x) for x in dom]
    well_defined = None not in images and set(images) <= cod
    injective = well_defined and len(set(images)) == len(images)
    surjective = well_defined and set(images) == cod
    return {"well_defined": well_defined, "injective": injective, "surjective": surjective, "bijective": injective and surjective}

def truth_table(expression: Any, variables: Sequence[str]) -> list[dict[str, Any]] | None:
    """Description:
    Generate every Boolean assignment and truth value for a propositional expression.

    Args:
        expression: A mathematical expression in SymPy-compatible text syntax, using explicit operators such as ** for powers.
        variables: A JSON array of variable names in the exact order expected by the operation.

    Returns:
        A JSON object containing the computed fields described above, or None when the input cannot be parsed or the operation is not applicable.
    """

    try:
        symbols = [sympy.Symbol(var) for var in variables]
        expr = sympy.sympify(expression)
        rows = []
        for values in sympy.utilities.iterables.product([False, True], repeat=len(symbols)):
            assignment = dict(zip(symbols, values))
            row = {str(symbol): value for symbol, value in assignment.items()}
            row["value"] = bool(expr.subs(assignment))
            rows.append(row)
        return rows
    except Exception:
        return None

def combination_count(n: int, k: int) -> int:
    """Description:
    Compute C(n,k).

    Args:
        n: The non-negative total number n of distinct objects.
        k: The number k of selected objects, with 0 <= k <= n.

    Returns:
        The computed integer result.
    """

    return comb(n, k)

def permutation_count(n: int, k: int) -> int:
    """Description:
    Compute P(n,k).

    Args:
        n: The non-negative total number n of distinct objects.
        k: The number k of ordered selections, with 0 <= k <= n.

    Returns:
        The computed integer result.
    """

    return perm(n, k)

def multiset_combination_count(n: int, k: int) -> int:
    """Description:
    Count multiset combination outcomes.

    Args:
        n: The positive number n of available object types.
        k: The non-negative number k of objects selected with repetition.

    Returns:
        The computed integer result.
    """

    return comb(n + k - 1, k)

def inclusion_exclusion_counts(counts: Sequence[int]) -> int:
    """Description:
    Compute a finite union size from inclusion-exclusion totals ordered by intersection degree.

    Args:
        counts: A JSON array of inclusion-exclusion totals ordered by intersection degree: singles, pairs, triples, and so on.

    Returns:
        The computed integer result.
    """

    return sum(((-1) ** idx) * value for idx, value in enumerate(counts))

def graph_adjacency(edges: Iterable[tuple[Any, Any]], directed: bool = False) -> dict[Any, set[Any]]:
    """Description:
    Build an adjacency mapping from a finite edge list for a directed or undirected graph.

    Args:
        edges: A JSON array of graph edges; each edge is a two-element array [source, target].
        directed: Whether each edge is directed. Use false for an undirected graph.

    Returns:
        A JSON object containing the computed fields described above.
    """

    graph: dict[Any, set[Any]] = {}
    for a, b in edges:
        graph.setdefault(a, set()).add(b)
        graph.setdefault(b, set())
        if not directed:
            graph[b].add(a)
    return graph

def is_connected(edges: Iterable[tuple[Any, Any]], nodes: Iterable[Any] | None = None) -> bool:
    """Description:
    Check whether every supplied node belongs to one connected component of an undirected graph.

    Args:
        edges: A JSON array of graph edges; each edge is a two-element array [source, target].
        nodes: An optional JSON array containing every graph node, including isolated nodes.

    Returns:
        A Boolean result indicating whether the stated condition holds.
    """

    graph = graph_adjacency(edges)
    node_set = set(nodes) if nodes is not None else set(graph)
    if not node_set:
        return True
    start = next(iter(node_set))
    seen = {start}
    queue = deque([start])
    while queue:
        current = queue.popleft()
        for nxt in graph.get(current, set()):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return node_set <= seen

def shortest_path_unweighted(edges: Iterable[tuple[Any, Any]], start: Any, target: Any) -> list[Any] | None:
    """Description:
    Return a shortest node path between two vertices in an unweighted graph.

    Args:
        edges: A JSON array of graph edges; each edge is a two-element array [source, target].
        start: The lower summation index or starting value, written as a number or a SymPy-compatible expression.
        target: The destination node whose shortest path from start is requested.

    Returns:
        A JSON array containing the computed values described above, or None when the input cannot be parsed or the operation is not applicable.
    """

    graph = graph_adjacency(edges)
    queue = deque([(start, [start])])
    seen = {start}
    while queue:
        current, path = queue.popleft()
        if current == target:
            return path
        for nxt in graph.get(current, set()):
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, path + [nxt]))
    return None

def euler_planar_edge_bound(vertices: int) -> int | None:
    """Description:
    Return the edge upper bound 3*v - 6 for a simple connected planar graph with v >= 3.

    Args:
        vertices: The number of vertices in the simple connected planar graph.

    Returns:
        The computed integer result, or None when the input cannot be parsed or the operation is not applicable.
    """

    if vertices < 3:
        return None
    return 3 * vertices - 6

def cayley_tree_count(n: int) -> int:
    """Description:
    Count cayley tree outcomes.

    Args:
        n: The positive number n of labeled vertices.

    Returns:
        The computed integer result.
    """

    if n < 1:
        raise ValueError("n must be positive")
    return 1 if n <= 2 else n ** (n - 2)

def fibonacci_number(n: int) -> int:
    """Description:
    Return F_n for the Fibonacci sequence with F_0 = 0 and F_1 = 1.

    Args:
        n: The non-negative Fibonacci index n, with F_0 = 0 and F_1 = 1.

    Returns:
        The computed integer result.
    """

    if n < 0:
        raise ValueError("n must be non-negative")
    previous, current = 0, 1
    for _ in range(n):
        previous, current = current, previous + current
    return previous

def recurrence_linear_first_order(c: int, d: int, a0: int = 0) -> str:
    """Description:
    Return a closed form for the recurrence a_n = c*a_(n-1) + d with initial value a_0.

    Args:
        c: The multiplier c in a_n = c*a_(n-1) + d.
        d: The additive constant d in a_n = c*a_(n-1) + d.
        a0: The initial recurrence value a_0.

    Returns:
        The computed mathematical result as a normalized symbolic string.
    """

    if c == 1:
        return f"a_n = {a0} + {d}n"
    return f"a_n = {c}^n * {a0} + {d} * ({c}^n - 1) / ({c} - 1)"


__all__ = [
    "set_union",
    "set_intersection",
    "set_difference",
    "relation_properties",
    "function_properties",
    "truth_table",
    "combination_count",
    "permutation_count",
    "multiset_combination_count",
    "inclusion_exclusion_counts",
    "graph_adjacency",
    "is_connected",
    "shortest_path_unweighted",
    "euler_planar_edge_bound",
    "cayley_tree_count",
    "fibonacci_number",
    "recurrence_linear_first_order",
]
