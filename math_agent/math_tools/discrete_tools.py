"""离散数学工具：组合、数论、图论、逻辑和关系函数。"""

from __future__ import annotations

from collections import deque
from math import comb, factorial, gcd, lcm, perm
from typing import Any, Iterable, Sequence

import sympy

from .common.formatter import format_answer
from .common.sympy_backend import combinatorics_counting, number_theory_arithmetic


def set_union(*sets: Iterable[Any]) -> set[Any]:
    """集合并。"""

    result: set[Any] = set()
    for item in sets:
        result |= set(item)
    return result


def set_intersection(*sets: Iterable[Any]) -> set[Any]:
    """集合交。"""

    if not sets:
        return set()
    result = set(sets[0])
    for item in sets[1:]:
        result &= set(item)
    return result


def set_difference(a: Iterable[Any], b: Iterable[Any]) -> set[Any]:
    """集合差。"""

    return set(a) - set(b)


def relation_properties(elements: Iterable[Any], relation: Iterable[tuple[Any, Any]]) -> dict[str, bool]:
    """判断关系的自反、对称、传递性质。"""

    elems = set(elements)
    rel = set(relation)
    reflexive = all((x, x) in rel for x in elems)
    symmetric = all((b, a) in rel for a, b in rel)
    transitive = all((a, d) in rel for a, b in rel for c, d in rel if b == c)
    return {"reflexive": reflexive, "symmetric": symmetric, "transitive": transitive, "equivalence": reflexive and symmetric and transitive}


def function_properties(domain: Iterable[Any], codomain: Iterable[Any], mapping: dict[Any, Any]) -> dict[str, bool]:
    """判断函数单射、满射、双射。"""

    dom = set(domain)
    cod = set(codomain)
    images = [mapping.get(x) for x in dom]
    well_defined = None not in images and set(images) <= cod
    injective = well_defined and len(set(images)) == len(images)
    surjective = well_defined and set(images) == cod
    return {"well_defined": well_defined, "injective": injective, "surjective": surjective, "bijective": injective and surjective}


def truth_table(expression: Any, variables: Sequence[str]) -> list[dict[str, Any]] | None:
    """命题逻辑真值表。"""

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
    """组合数 C(n,k)。"""

    return comb(n, k)


def permutation_count(n: int, k: int) -> int:
    """排列数 P(n,k)。"""

    return perm(n, k)


def multiset_combination_count(n: int, k: int) -> int:
    """可重复组合数。"""

    return comb(n + k - 1, k)


def inclusion_exclusion_counts(counts: Sequence[int]) -> int:
    """容斥原理求并集大小，counts 按一阶、二阶、三阶...交集总和给出。"""

    return sum(((-1) ** idx) * value for idx, value in enumerate(counts))


def gcd_lcm(*numbers: int) -> dict[str, int]:
    """最大公约数和最小公倍数。"""

    return {"gcd": gcd(*numbers), "lcm": lcm(*numbers)}


def prime_factorization(number: int) -> dict[int, int]:
    """质因数分解。"""

    return dict(sympy.factorint(number))


def modular_inverse(a: int, modulus: int) -> int | None:
    """模逆元。"""

    try:
        return int(sympy.mod_inverse(a, modulus))
    except Exception:
        return None


def solve_linear_congruence(a: int, b: int, modulus: int) -> list[int]:
    """求解 ax=b mod m。"""

    g = gcd(a, modulus)
    if b % g != 0:
        return []
    a1, b1, m1 = a // g, b // g, modulus // g
    inv = modular_inverse(a1 % m1, m1)
    if inv is None:
        return []
    x0 = (inv * b1) % m1
    return sorted((x0 + t * m1) % modulus for t in range(g))


def graph_adjacency(edges: Iterable[tuple[Any, Any]], directed: bool = False) -> dict[Any, set[Any]]:
    """边列表转邻接表。"""

    graph: dict[Any, set[Any]] = {}
    for a, b in edges:
        graph.setdefault(a, set()).add(b)
        graph.setdefault(b, set())
        if not directed:
            graph[b].add(a)
    return graph


def is_connected(edges: Iterable[tuple[Any, Any]], nodes: Iterable[Any] | None = None) -> bool:
    """无向图连通性。"""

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
    """无权图最短路。"""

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
    """简单连通平面图边数上界 3v-6。"""

    if vertices < 3:
        return None
    return 3 * vertices - 6


def cayley_tree_count(n: int) -> int:
    """返回 n 个标号顶点生成树的数量 n^(n-2)。"""

    if n < 1:
        raise ValueError("n must be positive")
    return 1 if n <= 2 else n ** (n - 2)


def fibonacci_number(n: int) -> int:
    """返回 Fibonacci 数列第 n 项，其中 F_0 = 0、F_1 = 1。"""

    if n < 0:
        raise ValueError("n must be non-negative")
    previous, current = 0, 1
    for _ in range(n):
        previous, current = current, previous + current
    return previous


def recurrence_linear_first_order(c: int, d: int, a0: int = 0) -> str:
    """求一阶递推 a_n = c*a_(n-1) + d 的闭式通项。"""

    if c == 1:
        return f"a_n = {a0} + {d}n"
    return f"a_n = {c}^n * {a0} + {d} * ({c}^n - 1) / ({c} - 1)"


__all__ = [
    "combinatorics_counting",
    "number_theory_arithmetic",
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
    "gcd_lcm",
    "prime_factorization",
    "modular_inverse",
    "solve_linear_congruence",
    "graph_adjacency",
    "is_connected",
    "shortest_path_unweighted",
    "euler_planar_edge_bound",
    "cayley_tree_count",
    "fibonacci_number",
    "recurrence_linear_first_order",
]

