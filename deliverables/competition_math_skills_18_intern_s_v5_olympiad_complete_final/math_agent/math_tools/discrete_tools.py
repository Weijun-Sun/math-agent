"""Deterministic tools for undergraduate discrete mathematics."""

from __future__ import annotations

from collections import deque
from fractions import Fraction
from math import comb, gcd, lcm, perm
from typing import Any, Iterable, Mapping, Sequence

import sympy

from .common.sympy_backend import combinatorics_counting, number_theory_arithmetic


def set_union(*sets: Iterable[Any]) -> set[Any]:
    result: set[Any] = set()
    for item in sets:
        result |= set(item)
    return result


def set_intersection(*sets: Iterable[Any]) -> set[Any]:
    if not sets:
        return set()
    result = set(sets[0])
    for item in sets[1:]:
        result &= set(item)
    return result


def set_difference(a: Iterable[Any], b: Iterable[Any]) -> set[Any]:
    return set(a) - set(b)


def relation_properties(
    elements: Iterable[Any], relation: Iterable[tuple[Any, Any]]
) -> dict[str, bool]:
    elems = set(elements)
    rel = {tuple(pair) for pair in relation}
    reflexive = all((x, x) in rel for x in elems)
    symmetric = all((b, a) in rel for a, b in rel)
    antisymmetric = all(a == b or (b, a) not in rel for a, b in rel)
    transitive = all((a, d) in rel for a, b in rel for c, d in rel if b == c)
    return {
        "reflexive": reflexive,
        "irreflexive": all((x, x) not in rel for x in elems),
        "symmetric": symmetric,
        "antisymmetric": antisymmetric,
        "transitive": transitive,
        "equivalence": reflexive and symmetric and transitive,
        "partial_order": reflexive and antisymmetric and transitive,
    }


def function_properties(
    domain: Iterable[Any], codomain: Iterable[Any], mapping: Mapping[Any, Any]
) -> dict[str, bool]:
    dom = set(domain)
    cod = set(codomain)
    well_defined = all(x in mapping and mapping[x] in cod for x in dom)
    images = [mapping[x] for x in dom] if well_defined else []
    injective = well_defined and len(set(images)) == len(images)
    surjective = well_defined and set(images) == cod
    return {
        "well_defined": well_defined,
        "injective": injective,
        "surjective": surjective,
        "bijective": injective and surjective,
    }


def _logic_tokens(expression: str) -> list[str]:
    text = (
        str(expression)
        .replace("↔", "<->")
        .replace("→", "->")
        .replace("⇒", "->")
        .replace("∧", "&")
        .replace("∨", "|")
        .replace("¬", "~")
    )
    import re

    return re.findall(r"<->|->|[()~!&|]|[A-Za-z_]\w*|[01]", text)


def _parse_logic(expression: Any, variables: Sequence[str]) -> Any:
    if not isinstance(expression, str):
        return expression
    tokens = _logic_tokens(expression)
    position = 0
    symbols = {name: sympy.Symbol(name, boolean=True) for name in variables}

    def peek() -> str:
        return tokens[position] if position < len(tokens) else ""

    def take(expected: str | None = None) -> str:
        nonlocal position
        token = peek()
        if not token or (expected is not None and token != expected):
            raise ValueError("invalid logical expression")
        position += 1
        return token

    def atom() -> Any:
        token = peek()
        if token in {"~", "!"}:
            take()
            return sympy.Not(atom())
        if token == "(":
            take("(")
            value = equivalence()
            take(")")
            return value
        token = take()
        if token in {"1", "True", "true"}:
            return sympy.true
        if token in {"0", "False", "false"}:
            return sympy.false
        return symbols.setdefault(token, sympy.Symbol(token, boolean=True))

    def conjunction() -> Any:
        value = atom()
        while peek() == "&":
            take("&")
            value = sympy.And(value, atom())
        return value

    def disjunction() -> Any:
        value = conjunction()
        while peek() == "|":
            take("|")
            value = sympy.Or(value, conjunction())
        return value

    def implication() -> Any:
        value = disjunction()
        if peek() == "->":
            take("->")
            value = sympy.Implies(value, implication())
        return value

    def equivalence() -> Any:
        value = implication()
        while peek() == "<->":
            take("<->")
            value = sympy.Equivalent(value, implication())
        return value

    parsed = equivalence()
    if position != len(tokens):
        raise ValueError("unparsed logical tokens")
    return parsed


def truth_table(expression: Any, variables: Sequence[str]) -> list[dict[str, Any]] | None:
    try:
        expr = _parse_logic(expression, variables)
        symbols = [sympy.Symbol(var, boolean=True) for var in variables]
        rows: list[dict[str, Any]] = []
        for values in sympy.utilities.iterables.product([False, True], repeat=len(symbols)):
            assignment = dict(zip(symbols, values))
            row = {str(symbol): value for symbol, value in assignment.items()}
            row["value"] = bool(expr.subs(assignment))
            rows.append(row)
        return rows
    except Exception:
        return None


def logic_normal_forms(expression: Any, variables: Sequence[str]) -> dict[str, Any]:
    try:
        expr = _parse_logic(expression, variables)
        rows = truth_table(expr, variables)
        if rows is None:
            raise ValueError("truth table failed")
        values = [bool(row["value"]) for row in rows]
        return {
            "applicable": True,
            "cnf": str(sympy.logic.boolalg.to_cnf(expr, simplify=True)),
            "dnf": str(sympy.logic.boolalg.to_dnf(expr, simplify=True)),
            "satisfiable": any(values),
            "tautology": all(values),
            "contradiction": not any(values),
        }
    except Exception as exc:
        return {"applicable": False, "reason": f"{type(exc).__name__}: {exc}"}


def relation_closures(
    elements: Iterable[Any], relation: Iterable[tuple[Any, Any]]
) -> dict[str, list[tuple[Any, Any]]]:
    elems = list(dict.fromkeys(elements))
    original = {tuple(pair) for pair in relation}
    reflexive = original | {(x, x) for x in elems}
    symmetric = original | {(b, a) for a, b in original}
    transitive = set(original)
    changed = True
    while changed:
        additions = {
            (a, d)
            for a, b in transitive
            for c, d in transitive
            if b == c and (a, d) not in transitive
        }
        changed = bool(additions)
        transitive |= additions
    key = lambda pair: (repr(pair[0]), repr(pair[1]))
    return {
        "reflexive": sorted(reflexive, key=key),
        "symmetric": sorted(symmetric, key=key),
        "transitive": sorted(transitive, key=key),
    }


def equivalence_classes(
    elements: Iterable[Any], relation: Iterable[tuple[Any, Any]]
) -> list[list[Any]] | None:
    elems = list(dict.fromkeys(elements))
    rel = {tuple(pair) for pair in relation}
    if not relation_properties(elems, rel)["equivalence"]:
        return None
    remaining = set(elems)
    classes: list[list[Any]] = []
    while remaining:
        pivot = min(remaining, key=repr)
        block = {item for item in elems if (pivot, item) in rel}
        classes.append(sorted(block, key=repr))
        remaining -= block
    return classes


def combination_count(n: int, k: int) -> int:
    return comb(int(n), int(k))


def permutation_count(n: int, k: int) -> int:
    return perm(int(n), int(k))


def multiset_combination_count(n: int, k: int) -> int:
    n, k = int(n), int(k)
    if n <= 0 or k < 0:
        raise ValueError("require n>0 and k>=0")
    return comb(n + k - 1, k)


def inclusion_exclusion_counts(counts: Sequence[int]) -> int:
    return sum(((-1) ** index) * int(value) for index, value in enumerate(counts))


def gcd_lcm(*numbers: int) -> dict[str, int]:
    values = tuple(int(value) for value in numbers)
    if not values:
        raise ValueError("at least one integer is required")
    current_gcd = abs(values[0])
    current_lcm = abs(values[0])
    for value in values[1:]:
        current_gcd = gcd(current_gcd, value)
        current_lcm = lcm(current_lcm, value)
    return {"gcd": current_gcd, "lcm": current_lcm}


def prime_factorization(number: int) -> dict[int, int]:
    return {int(key): int(value) for key, value in sympy.factorint(int(number)).items()}


def modular_inverse(a: int, modulus: int) -> int | None:
    try:
        return int(sympy.mod_inverse(int(a), int(modulus)))
    except Exception:
        return None


def solve_linear_congruence(a: int, b: int, modulus: int) -> list[int]:
    a, b, modulus = int(a), int(b), int(modulus)
    if modulus <= 0:
        raise ValueError("modulus must be positive")
    divisor = gcd(a, modulus)
    if b % divisor:
        return []
    reduced_modulus = modulus // divisor
    inverse = modular_inverse((a // divisor) % reduced_modulus, reduced_modulus)
    if inverse is None:
        return []
    first = (inverse * (b // divisor)) % reduced_modulus
    return sorted((first + index * reduced_modulus) % modulus for index in range(divisor))


def modular_power(base: int, exponent: int, modulus: int) -> int:
    if int(exponent) < 0 or int(modulus) <= 0:
        raise ValueError("require exponent>=0 and modulus>0")
    return pow(int(base), int(exponent), int(modulus))


def euler_totient(number: int) -> int:
    if int(number) <= 0:
        raise ValueError("number must be positive")
    return int(sympy.totient(int(number)))


def chinese_remainder(congruences: Sequence[Sequence[int]]) -> dict[str, Any]:
    pairs = [(int(remainder), int(modulus)) for remainder, modulus in congruences]
    if not pairs or any(modulus <= 0 for _, modulus in pairs):
        return {"applicable": False, "has_solution": False, "reason": "positive moduli required"}
    solved = sympy.ntheory.modular.solve_congruence(*pairs)
    if solved is None:
        return {"applicable": True, "has_solution": False}
    residue, modulus = solved
    return {
        "applicable": True,
        "has_solution": True,
        "residue": int(residue),
        "modulus": int(modulus),
    }


def _extended_gcd(a: int, b: int) -> tuple[int, int, int]:
    if b == 0:
        return abs(a), 1 if a >= 0 else -1, 0
    divisor, x1, y1 = _extended_gcd(b, a % b)
    return divisor, y1, x1 - (a // b) * y1


def solve_linear_diophantine(a: int, b: int, c: int) -> dict[str, Any]:
    a, b, c = int(a), int(b), int(c)
    if a == 0 and b == 0:
        return {
            "applicable": True,
            "has_solution": c == 0,
            "particular": [0, 0] if c == 0 else None,
            "parameter": None,
        }
    divisor, xg, yg = _extended_gcd(a, b)
    if c % divisor:
        return {"applicable": True, "has_solution": False}
    scale = c // divisor
    return {
        "applicable": True,
        "has_solution": True,
        "particular": [xg * scale, yg * scale],
        "parameter": [b // divisor, -a // divisor],
    }


def graph_adjacency(
    edges: Iterable[tuple[Any, Any]], directed: bool = False
) -> dict[Any, set[Any]]:
    graph: dict[Any, set[Any]] = {}
    for a, b in edges:
        graph.setdefault(a, set()).add(b)
        graph.setdefault(b, set())
        if not directed:
            graph[b].add(a)
    return graph


def _graph_with_nodes(
    edges: Iterable[tuple[Any, Any]], nodes: Iterable[Any] | None = None, *, directed: bool = False
) -> tuple[list[tuple[Any, Any]], dict[Any, set[Any]]]:
    edge_list = [tuple(edge) for edge in edges]
    graph = graph_adjacency(edge_list, directed=directed)
    for node in nodes or []:
        graph.setdefault(node, set())
    return edge_list, graph


def is_connected(edges: Iterable[tuple[Any, Any]], nodes: Iterable[Any] | None = None) -> bool:
    _, graph = _graph_with_nodes(edges, nodes)
    if not graph:
        return True
    start = next(iter(graph))
    seen = {start}
    queue = deque([start])
    while queue:
        current = queue.popleft()
        for neighbour in graph[current]:
            if neighbour not in seen:
                seen.add(neighbour)
                queue.append(neighbour)
    return len(seen) == len(graph)


def shortest_path_unweighted(
    edges: Iterable[tuple[Any, Any]], start: Any, target: Any
) -> list[Any] | None:
    _, graph = _graph_with_nodes(edges, [start, target])
    queue = deque([(start, [start])])
    seen = {start}
    while queue:
        current, path = queue.popleft()
        if current == target:
            return path
        for neighbour in graph[current]:
            if neighbour not in seen:
                seen.add(neighbour)
                queue.append((neighbour, [*path, neighbour]))
    return None


def is_bipartite(
    edges: Iterable[tuple[Any, Any]], nodes: Iterable[Any] | None = None
) -> dict[str, Any]:
    _, graph = _graph_with_nodes(edges, nodes)
    colours: dict[Any, int] = {}
    for start in graph:
        if start in colours:
            continue
        colours[start] = 0
        queue = deque([start])
        while queue:
            current = queue.popleft()
            for neighbour in graph[current]:
                if neighbour == current:
                    return {"bipartite": False, "odd_cycle_witness": [current, current]}
                if neighbour not in colours:
                    colours[neighbour] = 1 - colours[current]
                    queue.append(neighbour)
                elif colours[neighbour] == colours[current]:
                    return {"bipartite": False, "conflict_edge": [current, neighbour]}
    parts = [
        sorted((node for node, colour in colours.items() if colour == side), key=repr)
        for side in (0, 1)
    ]
    return {"bipartite": True, "parts": parts}


def topological_sort(
    edges: Iterable[tuple[Any, Any]], nodes: Iterable[Any] | None = None
) -> list[Any] | None:
    edge_list, graph = _graph_with_nodes(edges, nodes, directed=True)
    indegree = {node: 0 for node in graph}
    for _, target in edge_list:
        indegree[target] += 1
    queue = deque(sorted((node for node, degree in indegree.items() if degree == 0), key=repr))
    order: list[Any] = []
    while queue:
        current = queue.popleft()
        order.append(current)
        for neighbour in sorted(graph[current], key=repr):
            indegree[neighbour] -= 1
            if indegree[neighbour] == 0:
                queue.append(neighbour)
    return order if len(order) == len(graph) else None


def euler_trail(
    edges: Iterable[tuple[Any, Any]], nodes: Iterable[Any] | None = None
) -> list[Any] | None:
    edge_list = [tuple(edge) for edge in edges]
    if not edge_list:
        node_list = list(nodes or [])
        return [node_list[0]] if node_list else []
    incidence: dict[Any, list[tuple[int, Any]]] = {}
    for index, (a, b) in enumerate(edge_list):
        incidence.setdefault(a, []).append((index, b))
        incidence.setdefault(b, []).append((index, a))
    for node in nodes or []:
        incidence.setdefault(node, [])
    active = [node for node, links in incidence.items() if links]
    if active and not is_connected(edge_list, active):
        return None
    odd = [node for node in active if len(incidence[node]) % 2]
    if len(odd) not in {0, 2}:
        return None
    start = odd[0] if odd else active[0]
    used: set[int] = set()
    stack = [start]
    trail: list[Any] = []
    while stack:
        current = stack[-1]
        while incidence[current] and incidence[current][-1][0] in used:
            incidence[current].pop()
        if not incidence[current]:
            trail.append(stack.pop())
            continue
        edge_id, neighbour = incidence[current].pop()
        used.add(edge_id)
        stack.append(neighbour)
    trail.reverse()
    return trail if len(used) == len(edge_list) else None


def chromatic_number_small(
    edges: Iterable[tuple[Any, Any]], nodes: Iterable[Any] | None = None, max_nodes: int = 12
) -> int | None:
    edge_list, graph = _graph_with_nodes(edges, nodes)
    if any(a == b for a, b in edge_list):
        return None
    if len(graph) > int(max_nodes):
        return None
    order = sorted(graph, key=lambda node: (-len(graph[node]), repr(node)))

    def can_colour(limit: int) -> bool:
        colours: dict[Any, int] = {}

        def assign(index: int) -> bool:
            if index == len(order):
                return True
            node = order[index]
            forbidden = {colours[neighbour] for neighbour in graph[node] if neighbour in colours}
            for colour in range(limit):
                if colour in forbidden:
                    continue
                colours[node] = colour
                if assign(index + 1):
                    return True
                del colours[node]
            return False

        return assign(0)

    for limit in range(1, max(1, len(graph)) + 1):
        if can_colour(limit):
            return limit
    return 0 if not graph else None


def euler_planar_edge_bound(vertices: int) -> int | None:
    return None if int(vertices) < 3 else 3 * int(vertices) - 6


def cayley_tree_count(n: int) -> int:
    n = int(n)
    if n < 1:
        raise ValueError("n must be positive")
    return 1 if n <= 2 else n ** (n - 2)


def minimum_spanning_tree(
    weighted_edges: Iterable[Sequence[Any]], nodes: Iterable[Any] | None = None
) -> dict[str, Any]:
    edges = [(edge[0], edge[1], edge[2]) for edge in weighted_edges]
    all_nodes = set(nodes or []) | {node for edge in edges for node in edge[:2]}
    parent = {node: node for node in all_nodes}
    rank = {node: 0 for node in all_nodes}

    def find(node: Any) -> Any:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(a: Any, b: Any) -> bool:
        root_a, root_b = find(a), find(b)
        if root_a == root_b:
            return False
        if rank[root_a] < rank[root_b]:
            root_a, root_b = root_b, root_a
        parent[root_b] = root_a
        if rank[root_a] == rank[root_b]:
            rank[root_a] += 1
        return True

    selected: list[list[Any]] = []
    weight: Any = 0
    for a, b, edge_weight in sorted(edges, key=lambda edge: (edge[2], repr(edge[:2]))):
        if union(a, b):
            selected.append([a, b, edge_weight])
            weight += edge_weight
    connected = len(all_nodes) <= 1 or len(selected) == len(all_nodes) - 1
    return {"edges": selected, "weight": weight, "connected": connected}


def fibonacci_number(n: int) -> int:
    n = int(n)
    if n < 0:
        raise ValueError("n must be non-negative")
    previous, current = 0, 1
    for _ in range(n):
        previous, current = current, previous + current
    return previous


def recurrence_linear_first_order(c: int, d: int, a0: int = 0) -> str:
    if int(c) == 1:
        return f"a_n = {int(a0)} + {int(d)}n"
    return f"a_n = {int(c)}^n * {int(a0)} + {int(d)} * ({int(c)}^n - 1) / ({int(c)} - 1)"


def linear_recurrence_term(
    coefficients: Sequence[int], initial_values: Sequence[int], n: int
) -> int:
    coefficients = [int(value) for value in coefficients]
    values = [int(value) for value in initial_values]
    n = int(n)
    if not coefficients or len(coefficients) != len(values) or n < 0:
        raise ValueError("coefficients and initial_values must have equal positive length")
    while len(values) <= n:
        values.append(sum(coefficients[index] * values[-1 - index] for index in range(len(coefficients))))
    return values[n]


def check_operation_table(table: Sequence[Sequence[int]]) -> dict[str, Any]:
    rows = [list(row) for row in table]
    size = len(rows)
    valid_entries = set(range(size))
    closure = size > 0 and all(len(row) == size and set(row) <= valid_entries for row in rows)
    if not closure:
        return {
            "applicable": False,
            "closure": False,
            "reason": "table must be square with entries 0..n-1",
        }
    associative = all(
        rows[rows[a][b]][c] == rows[a][rows[b][c]]
        for a in range(size)
        for b in range(size)
        for c in range(size)
    )
    identities = [
        e
        for e in range(size)
        if all(rows[e][a] == a and rows[a][e] == a for a in range(size))
    ]
    identity = identities[0] if identities else None
    inverses = identity is not None and all(
        any(rows[a][b] == identity and rows[b][a] == identity for b in range(size))
        for a in range(size)
    )
    commutative = all(rows[a][b] == rows[b][a] for a in range(size) for b in range(size))
    return {
        "applicable": True,
        "closure": True,
        "associative": associative,
        "identity": identity,
        "inverses": inverses,
        "commutative": commutative,
        "semigroup": associative,
        "monoid": associative and identity is not None,
        "group": associative and identity is not None and inverses,
        "abelian_group": associative and identity is not None and inverses and commutative,
    }


def dfa_accepts(
    transitions: Mapping[Any, Mapping[str, Any]],
    start_state: Any,
    accept_states: Iterable[Any],
    input_symbols: Sequence[str] | str,
) -> dict[str, Any]:
    current = start_state
    trace = [current]
    try:
        for symbol in input_symbols:
            current = transitions[current][str(symbol)]
            trace.append(current)
    except (KeyError, TypeError):
        return {"applicable": False, "accepted": False, "trace": trace, "reason": "missing transition"}
    return {
        "applicable": True,
        "accepted": current in set(accept_states),
        "final_state": current,
        "trace": trace,
    }


def dfa_reachable_states(
    transitions: Mapping[Any, Mapping[str, Any]], start_state: Any
) -> list[Any]:
    seen = {start_state}
    queue = deque([start_state])
    while queue:
        current = queue.popleft()
        for target in transitions.get(current, {}).values():
            if target not in seen:
                seen.add(target)
                queue.append(target)
    return sorted(seen, key=repr)


def minimize_dfa(
    transitions: Mapping[Any, Mapping[str, Any]],
    start_state: Any,
    accept_states: Iterable[Any],
    alphabet: Iterable[str],
) -> dict[str, Any]:
    alphabet = [str(symbol) for symbol in alphabet]
    reachable = set(dfa_reachable_states(transitions, start_state))
    if any(symbol not in transitions.get(state, {}) for state in reachable for symbol in alphabet):
        return {"applicable": False, "reason": "transition function is incomplete"}
    accepting = reachable & set(accept_states)
    nonaccepting = reachable - accepting
    partitions = [block for block in (accepting, nonaccepting) if block]
    changed = True
    while changed:
        changed = False
        block_index = {state: index for index, block in enumerate(partitions) for state in block}
        refined: list[set[Any]] = []
        for block in partitions:
            groups: dict[tuple[int, ...], set[Any]] = {}
            for state in block:
                signature = tuple(block_index[transitions[state][symbol]] for symbol in alphabet)
                groups.setdefault(signature, set()).add(state)
            refined.extend(groups.values())
            changed = changed or len(groups) > 1
        partitions = refined
    ordered = [sorted(block, key=repr) for block in partitions]
    return {
        "applicable": True,
        "reachable_states": sorted(reachable, key=repr),
        "partitions": ordered,
        "state_count": len(ordered),
    }


def probability_fraction(favorable: int, total: int) -> dict[str, Any]:
    favorable, total = int(favorable), int(total)
    if total <= 0 or favorable < 0 or favorable > total:
        return {"applicable": False, "reason": "require 0<=favorable<=total and total>0"}
    value = Fraction(favorable, total)
    return {
        "applicable": True,
        "numerator": value.numerator,
        "denominator": value.denominator,
        "fraction": str(value),
    }


def exact_discrete_expectation(
    values: Sequence[int | str], probabilities: Sequence[int | str]
) -> dict[str, Any]:
    if len(values) != len(probabilities) or not values:
        return {"applicable": False, "reason": "values and probabilities must have equal positive length"}
    xs = [Fraction(value) for value in values]
    ps = [Fraction(value) for value in probabilities]
    if any(probability < 0 for probability in ps) or sum(ps) != 1:
        return {"applicable": False, "reason": "probabilities must be nonnegative and sum to one"}
    expectation = sum((x * probability for x, probability in zip(xs, ps)), Fraction(0))
    second = sum((x * x * probability for x, probability in zip(xs, ps)), Fraction(0))
    variance = second - expectation * expectation
    return {
        "applicable": True,
        "expectation": str(expectation),
        "variance": str(variance),
    }


__all__ = [
    "combinatorics_counting",
    "number_theory_arithmetic",
    "set_union",
    "set_intersection",
    "set_difference",
    "relation_properties",
    "function_properties",
    "truth_table",
    "logic_normal_forms",
    "relation_closures",
    "equivalence_classes",
    "combination_count",
    "permutation_count",
    "multiset_combination_count",
    "inclusion_exclusion_counts",
    "gcd_lcm",
    "prime_factorization",
    "modular_inverse",
    "solve_linear_congruence",
    "modular_power",
    "euler_totient",
    "chinese_remainder",
    "solve_linear_diophantine",
    "graph_adjacency",
    "is_connected",
    "shortest_path_unweighted",
    "is_bipartite",
    "topological_sort",
    "euler_trail",
    "chromatic_number_small",
    "euler_planar_edge_bound",
    "cayley_tree_count",
    "minimum_spanning_tree",
    "fibonacci_number",
    "recurrence_linear_first_order",
    "linear_recurrence_term",
    "check_operation_table",
    "dfa_accepts",
    "dfa_reachable_states",
    "minimize_dfa",
    "probability_fraction",
    "exact_discrete_expectation",
]
