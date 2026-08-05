"""Deterministic tools for finite sets, relations, graphs, logic, and counting."""

from __future__ import annotations

from collections import deque
from math import comb, perm
from typing import Any, Iterable, Sequence

import sympy


def set_union(sets: Sequence[Iterable[Any]]) -> set[Any]:
    """Description:
    Use when the union of explicit finite sets is required. Do not manually remove duplicates before calling this tool.

    Args:
        sets: An outer array of finite sets; each inner array is one set of scalar elements.

    Returns:
        A set of every distinct input element; the dispatcher returns it as an order-independent array.
    """

    result: set[Any] = set()
    for item in sets:
        result |= set(item)
    return result

def set_intersection(sets: Sequence[Iterable[Any]]) -> set[Any]:
    """Description:
    Use when the common elements of explicit finite sets are required. Do not manually compare the sets before calling this tool.

    Args:
        sets: An outer array of finite sets; each inner array is one set of scalar elements. An empty outer array is allowed.

    Returns:
        A set of elements present in every input set; an empty outer array returns an empty set.
    """

    if not sets:
        return set()
    result = set(sets[0])
    for item in sets[1:]:
        result &= set(item)
    return result

def set_difference(a: Iterable[Any], b: Iterable[Any]) -> set[Any]:
    """Description:
    Use when the set difference A minus B is required for two explicit finite sets. Do not manually remove elements before calling this tool.

    Args:
        a: An array of scalar elements representing set A, the minuend in A minus B.
        b: An array of scalar elements representing set B, whose elements are removed from A.

    Returns:
        A set of elements in A but not B; the dispatcher returns an order-independent array.
    """

    return set(a) - set(b)

def relation_properties(elements: Sequence[Any], relation: Sequence[Sequence[Any]]) -> dict[str, bool]:
    """Description:
    Use when the reflexivity, symmetry, transitivity, and equivalence status of one explicit finite binary relation must be checked. Do not infer these properties from a partial relation before calling this tool.

    Args:
        elements: An array containing the complete finite base set on which the relation is evaluated.
        relation: An array of ordered pairs; each pair must be exactly [first, second].

    Returns:
        Boolean fields reflexive, symmetric, transitive, and equivalence.
    """

    elems = set(elements)
    rel = {tuple(pair) for pair in relation}
    reflexive = all((x, x) in rel for x in elems)
    symmetric = all((b, a) in rel for a, b in rel)
    transitive = all((a, d) in rel for a, b in rel for c, d in rel if b == c)
    return {"reflexive": reflexive, "symmetric": symmetric, "transitive": transitive, "equivalence": reflexive and symmetric and transitive}

def function_properties(
    domain: Sequence[Any],
    codomain: Sequence[Any],
    mapping_keys: Sequence[str],
    mapping_values: Sequence[Any],
) -> dict[str, bool]:
    """Description:
    Use when an explicit finite function must be checked for well-definedness, injectivity, surjectivity, and bijectivity. Do not assume the function is valid before calling this tool.

    Args:
        domain: An array of finite domain elements. Each element is matched to mapping_keys after conversion to its string form.
        codomain: An array containing the finite codomain elements; every mapping image must belong to this set.
        mapping_keys: An array of string keys aligned with mapping_values. It must contain each domain element exactly once after string conversion.
        mapping_values: An array of scalar function images aligned by position with mapping_keys. Its length must equal the length of mapping_keys.

    Returns:
        Boolean fields well_defined, injective, surjective, and bijective.
    """

    dom = set(domain)
    cod = set(codomain)
    keys = list(mapping_keys)
    values = list(mapping_values)
    mapping = dict(zip(keys, values)) if len(keys) == len(values) else {}
    images = [mapping.get(str(x)) for x in dom]
    keys_are_unique = len(keys) == len(set(keys))
    complete_mapping = len(keys) == len(dom) and keys_are_unique and set(keys) == {str(x) for x in dom}
    if not complete_mapping:
        images = []
    well_defined = complete_mapping and None not in images and set(images) <= cod
    injective = well_defined and len(set(images)) == len(images)
    surjective = well_defined and set(images) == cod
    return {"well_defined": well_defined, "injective": injective, "surjective": surjective, "bijective": injective and surjective}

def truth_table(expression: str, variables: Sequence[str]) -> list[dict[str, Any]] | None:
    """Description:
    Use when the complete truth table of one propositional Boolean expression is required. Do not manually enumerate assignments or evaluate the expression before calling this tool.

    Args:
        expression: A SymPy-compatible Boolean expression using the supplied variable names and operators such as &, |, and ~.
        variables: An array of distinct variable names; include every symbol used in expression. This order controls row columns.

    Returns:
        A list of 2^m rows. Each row has one boolean field for every supplied
        variable and a boolean value field. Returns None when the expression
        cannot be parsed or Boolean evaluation fails.
    """

    try:
        if len(set(variables)) != len(variables):
            return None
        symbols = [sympy.Symbol(var) for var in variables]
        expr = sympy.sympify(expression)
        if not {str(symbol) for symbol in expr.free_symbols}.issubset(set(variables)):
            return None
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
    Use when the exact number of unordered selections of k distinct objects from n objects is required. Do not manually evaluate the binomial coefficient before calling this tool.

    Args:
        n: A non-negative integer n, the total number of distinct available objects.
        k: An integer k, the number of selected objects; it must satisfy 0 <= k <= n.

    Returns:
        The exact integer binomial coefficient C(n,k).
    """

    return comb(n, k)

def permutation_count(n: int, k: int) -> int:
    """Description:
    Use when the exact number of ordered selections of k distinct objects from n objects is required. Do not manually evaluate the falling factorial before calling this tool.

    Args:
        n: A non-negative integer n, the total number of distinct available objects.
        k: An integer k, the number of ordered selections; it must satisfy 0 <= k <= n.

    Returns:
        The exact integer P(n,k) = n!/(n-k)!.
    """

    return perm(n, k)

def multiset_combination_count(n: int, k: int) -> int:
    """Description:
    Use when selecting k objects from n types with unlimited repetition and without regard to order. Do not manually evaluate the stars-and-bars count before calling this tool.

    Args:
        n: A positive integer n, the number of available object types.
        k: A non-negative integer k, the total number selected with unlimited repetition and without regard to order.

    Returns:
        The exact integer C(n+k-1,k).
    """

    return comb(n + k - 1, k)

def inclusion_exclusion_counts(counts: Sequence[int]) -> int:
    """Description:
    Use when all inclusion-exclusion intersection totals are already known and only their alternating sum is required. Do not derive missing intersection sizes or parse a raw counting problem here.

    Args:
        counts: An array [S1, S2, S3, ...], where Si is the sum of all i-wise intersection sizes; the tool returns S1-S2+S3-... .

    Returns:
        The exact integer alternating sum S1 - S2 + S3 - ... . An empty
        input sequence returns 0.
    """

    return sum(((-1) ** idx) * value for idx, value in enumerate(counts))

def graph_adjacency(edges: Iterable[tuple[Any, Any]], directed: bool = False) -> dict[Any, set[Any]]:
    """Description:
    Use when an adjacency mapping is required for an explicit finite graph. Do not infer missing edges or compute another graph property before calling this tool.

    Args:
        edges: An array of edges; each edge must be exactly [source, target], using scalar vertex labels.
        directed: Set true for source-to-target adjacency only; set false to add both directions for an undirected graph. Defaults to false.

    Returns:
        A mapping from each encountered vertex to its neighbor set. For an
        undirected graph, every edge [a, b] appears as both a -> b and b -> a;
        for a directed graph only a -> b is added. The dispatcher serializes
        neighbor sets as arrays.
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
    Use when connectivity of an explicit undirected graph must be checked. Do not use this for directed reachability or weighted connectivity.

    Args:
        edges: An array of undirected edges; each edge must be exactly [source, target], using scalar vertex labels.
        nodes: Optional array containing the complete vertex set, including isolated vertices. Omit it to infer vertices from edges.

    Returns:
        True exactly when every supplied vertex lies in one connected
        component. If nodes is omitted, vertices are inferred from edges; an
        empty explicit vertex set returns True.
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
    Use when one shortest path is required in an explicit unweighted undirected graph. Do not use for weighted edges or directed reachability.

    Args:
        edges: An array of undirected edges; each edge must be exactly [source, target], using scalar vertex labels.
        start: The starting vertex label; this is not a summation index or symbolic expression.
        target: The destination vertex label whose shortest path from start is requested.

    Returns:
        A vertex list from start to target with minimum edge count, including
        both endpoints, or None if no path exists. If start equals target, the
        result is [start].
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
    Use when the standard Euler edge upper bound for a simple connected planar graph with at least three vertices is required. Do not apply it to graphs with loops, multiple edges, or disconnected graphs without separate handling.

    Args:
        vertices: An integer v, the number of vertices; use v >= 3 for the simple connected planar graph bound.

    Returns:
        The integer 3v - 6, or None when v < 3.
    """

    if vertices < 3:
        return None
    return 3 * vertices - 6

def cayley_tree_count(n: int) -> int:
    """Description:
    Use Cayley's formula when the number of labeled trees on exactly n labeled vertices is required. Do not use this for unlabeled trees or forests.

    Args:
        n: A positive integer n; the graph has exactly n distinct labeled vertices.

    Returns:
        The integer n^(n-2) for n >= 2, with value 1 for n = 1.
    """

    if n < 1:
        raise ValueError("n must be positive")
    return 1 if n <= 2 else n ** (n - 2)


def graph_spanning_tree_count(
    vertex_count: int,
    removed_edge: Sequence[Any] | None = None,
    removed_edges: Sequence[Sequence[Any]] | None = None,
) -> dict[str, Any]:
    """Description:
    Return an exact Matrix-Tree report for K_n with deleted edges.

    The function is deterministic and returns matrices and consistency checks
    needed by a verifier, rather than only the final determinant.

    Args:
        vertex_count: The positive number of labeled vertices in K_n.
        removed_edge: Optional single 1-based edge [u, v] to delete.
        removed_edges: Optional list of 1-based edges [[u, v], ...] to delete.

    Returns:
        An exact JSON-serializable Matrix-Tree report.

    Conditions:
        vertex_count is positive and removed edges use distinct 1-based vertex pairs.
    """

    n = int(vertex_count)
    if n < 1:
        raise ValueError("vertex_count must be positive")
    edge_values: list[Any] = []
    if removed_edges is not None:
        edge_values.extend(list(removed_edges))
    elif removed_edge is not None:
        # Accept the older singular field and the convenient [[a,b], ...]
        # shape used by graph problem inputs.
        values = list(removed_edge)
        edge_values = values if values and isinstance(values[0], (list, tuple)) else [values]

    deleted: list[tuple[int, int]] = []
    for edge in edge_values:
        if len(edge) != 2:
            raise ValueError("each removed edge must contain exactly two vertices")
        a, b = int(edge[0]), int(edge[1])
        if not (1 <= a <= n and 1 <= b <= n and a != b):
            raise ValueError("removed_edge must be two distinct 1-based vertices")
        normalized = (a, b) if a < b else (b, a)
        if normalized not in deleted:
            deleted.append(normalized)

    adjacency = [[0 if i == j else 1 for j in range(n)] for i in range(n)]
    for a, b in deleted:
        a, b = a - 1, b - 1
        adjacency[a][b] = 0
        adjacency[b][a] = 0
    degrees = [sum(row) for row in adjacency]
    laplacian = [
        [degrees[i] if i == j else -adjacency[i][j] for j in range(n)]
        for i in range(n)
    ]
    minor = [row[:-1] for row in laplacian[:-1]]
    determinant = int(sympy.Matrix(minor).det())
    return {
        "vertex_count": n,
        "removed_edges": [list(edge) for edge in deleted],
        "adjacency_matrix": adjacency,
        "degrees": degrees,
        "laplacian_matrix": laplacian,
        "principal_minor": minor,
        "spanning_tree_count": determinant,
        "checks": {
            "adjacency_symmetric": adjacency == [list(column) for column in zip(*adjacency)],
            "zero_diagonal": all(adjacency[i][i] == 0 for i in range(n)),
            "laplacian_is_D_minus_A": all(
                laplacian[i][j] == (degrees[i] if i == j else 0) - adjacency[i][j]
                for i in range(n) for j in range(n)
            ),
            "laplacian_row_sums_zero": all(sum(row) == 0 for row in laplacian),
            "determinant_is_integer": isinstance(determinant, int),
        },
    }

def fibonacci_number(n: int) -> int:
    """Description:
    Use when the exact nth Fibonacci number is required under the convention F_0 = 0 and F_1 = 1. Do not use a different indexing convention.

    Args:
        n: A non-negative integer index n under the convention F_0 = 0 and F_1 = 1.

    Returns:
        The exact integer F_n.
    """

    if n < 0:
        raise ValueError("n must be non-negative")
    previous, current = 0, 1
    for _ in range(n):
        previous, current = current, previous + current
    return previous

def recurrence_linear_first_order(c: int, d: int, a0: int = 0) -> str:
    """Description:
    Use when the closed form of the first-order affine recurrence a_n = c*a_(n-1) + d for n >= 1 is required. Do not use for a different order, index origin, or nonconstant coefficients.

    Args:
        c: An integer c, the multiplier of a_(n-1) in a_n = c*a_(n-1) + d.
        d: An integer d, the constant term in a_n = c*a_(n-1) + d.
        a0: An integer a0 equal to the initial value a_0; defaults to 0.

    Returns:
        A symbolic string giving the closed form for a_n.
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
    "graph_spanning_tree_count",
    "fibonacci_number",
    "recurrence_linear_first_order",
]
