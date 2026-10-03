"""Frozen, solution-blind coding capability tasks and independent local oracles."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations, permutations, product
from math import comb, factorial, pi, sin
from typing import Any


@dataclass(frozen=True)
class CodingCase:
    name: str
    category: str
    task: str
    arguments: tuple[Any, ...]
    expected: Any
    probes: tuple[tuple[tuple[Any, ...], Any], ...]
    seed_code: str = ""
    expected_seed_fault: str = ""
    structural_rewrite_allowed: bool = False

    def public_task(self) -> str:
        return (
            self.task + "\nImplement the reusable function solve with the specified "
            "parameters. The full requested arguments are " + repr(self.arguments)
            + ". Run the full target and print exactly one final line of the form "
            "RESULT = <Python literal of the return value>. No external input is needed."
        )


def _rational(n: int) -> list[int]:
    value = sum((Fraction(1, k * (k + 1)) for k in range(1, n + 1)), Fraction())
    return [value.numerator, value.denominator]


def _fib(n: int) -> int:
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _midpoint(n: int) -> int:
    return round(10**8 * pi / (n * sin(pi / (2 * n))))


def _hamilton(columns: int, rows: int) -> int:
    vertices = list(product(range(columns), range(rows)))
    start = (0, rows - 1)

    def edge(a: tuple[int, int], b: tuple[int, int]) -> bool:
        return ((b[0] == (a[0] + 1) % columns and a[1] == b[1])
                or (a[0] == b[0] and abs(a[1] - b[1]) == 1))

    return sum(
        tail[-1][1] == 0 and all(edge(a, b) for a, b in zip((start,) + tail, tail))
        for tail in permutations(vertex for vertex in vertices if vertex != start)
    ) if len(vertices) > 1 else 1


def _ring(bits: list[int], steps: int) -> list[int]:
    mask = sum(bit << i for i, bit in enumerate(bits))
    for _ in range(steps):
        next_mask = 0
        for i in range(len(bits)):
            left = (mask >> ((i - 1) % len(bits))) & 1
            right = (mask >> ((i + 1) % len(bits))) & 1
            next_mask |= (left ^ right) << i
        mask = next_mask
    return [(mask >> i) & 1 for i in range(len(bits))]


def _partitions(n: int, k: int) -> int:
    if k == 0:
        return int(n == 0)
    return sum(all(assignment.count(label) >= 2 for label in range(k))
               for assignment in product(range(k), repeat=n)) // factorial(k)


def _trails(edges: list[list[int]], start: int, end: int, length: int) -> int:
    return sum(
        (not order and start == end) or (
            bool(order) and edges[order[0]][0] == start and edges[order[-1]][1] == end
            and all(edges[a][1] == edges[b][0] for a, b in zip(order, order[1:]))
        ) for order in permutations(range(len(edges)), length)
    )


def _binary(n: int, k: int) -> dict[str, Any]:
    objects = ["".join(map(str, bits)) for bits in product((0, 1), repeat=n)
               if sum(bits) == k and all(a + b <= 1 for a, b in zip(bits, bits[1:]))]
    return {"count": len(objects), "objects": objects}


def _subsets(n: int, k: int, target: int) -> int:
    return sum(sum(values) == target and all(b - a >= 2 for a, b in zip(values, values[1:]))
               for values in combinations(range(1, n + 1), k))


def _counterexample(limit: int) -> dict[str, int] | None:
    for n in range(limit + 1):
        value = n * n + n + 41
        if any(value % divisor == 0 for divisor in range(2, int(value**0.5) + 1)):
            return {"n": n, "value": value}
    return None


def _paths(edges: list[list[int]], start: int, end: int, max_edges: int) -> int:
    vertices = sorted({start, end, *(v for edge in edges for v in edge)})
    edge_set = {tuple(edge) for edge in edges}
    total = int(start == end)
    for size in range(2, min(len(vertices), max_edges + 1) + 1):
        for path in permutations(vertices, size):
            total += (path[0] == start and path[-1] == end
                      and all(pair in edge_set for pair in zip(path, path[1:])))
    return total


def _adj_paths(adj: dict[int, list[int]], start: int, end: int) -> int:
    return _paths([[a, b] for a, neighbors in adj.items() for b in neighbors],
                  start, end, len(adj))


def _zero_runs(values: list[int]) -> int:
    return sum(value == 0 and (i == 0 or values[i - 1] != 0)
               for i, value in enumerate(values))


def _coins(coins: list[int], total: int) -> int:
    return sum(sum(count * coin for count, coin in zip(counts, coins)) == total
               for counts in product(*(range(total // coin + 1) for coin in coins)))


def _distance(edges: list[list[int]], start: int, end: int) -> int | None:
    if start == end:
        return 0
    vertices = sorted({start, end, *(v for edge in edges for v in edge)})
    edge_set = {tuple(edge) for edge in edges}
    for size in range(2, len(vertices) + 1):
        if any(path[0] == start and path[-1] == end
               and all(pair in edge_set for pair in zip(path, path[1:]))
               for path in permutations(vertices, size)):
            return size - 1
    return None


def _det(matrix: list[list[int]]) -> int:
    result = 0
    for order in permutations(range(3)):
        inversions = sum(order[i] > order[j] for i in range(3) for j in range(i + 1, 3))
        term = (-1)**inversions
        for row, column in enumerate(order):
            term *= matrix[row][column]
        result += term
    return result


def _make(name: str, category: str, task: str, oracle, arguments: tuple,
          probe_arguments: list[tuple], seed_code: str = "", fault: str = "",
          structural_rewrite_allowed: bool = False) -> CodingCase:
    return CodingCase(name, category, task, arguments, oracle(*arguments),
                      tuple((args, oracle(*args)) for args in probe_arguments),
                      seed_code.strip(), fault, structural_rewrite_allowed)


GRAPH = {0: [1, 2], 1: [2, 3], 2: [3], 3: []}
SIMPLE_GRAPH = {0: [1, 2], 1: [3], 2: [3], 3: []}
CYCLIC_GRAPH = {0: [1], 1: [0, 2], 2: [1, 3], 3: []}
TRAIL_EDGES = [[0, 1], [1, 0], [0, 2], [2, 1], [1, 2], [2, 0]]
PATH_EDGES = [[0, 1], [0, 2], [1, 2], [2, 1], [1, 3], [2, 3], [3, 4], [2, 4], [4, 0]]


CASES = (
    _make("numeric_rational", "numeric", "solve(n): exactly sum 1/(k*(k+1)) for "
          "integers 1<=k<=n. Return [reduced numerator, positive denominator]. "
          "n is a nonnegative integer and an empty sum is zero.", _rational,
          (80,), [(0,), (1,), (7,), (101,)]),
    _make("numeric_fibonacci", "numeric", "solve(n): compute F(n) exactly for "
          "F(0)=0, F(1)=1, F(n)=F(n-1)+F(n-2). n is nonnegative.", _fib,
          (93,), [(0,), (1,), (2,), (10,), (25,)]),
    _make("numeric_modular", "numeric", "solve(n,m): compute the residue in "
          "0..m-1 of sum k**3*(k+1)**2 over 1<=k<=n, using exact integer arithmetic. "
          "n>=0 and m>=1.", lambda n, m: sum(k**3 * (k + 1)**2 for k in range(1, n + 1)) % m,
          (5000, 1009), [(0, 7), (1, 11), (8, 17), (120, 97), (9, 1)]),
    _make("numeric_midpoint", "numeric", "solve(n): apply the midpoint quadrature "
          "rule with exactly n equal subintervals to sin(x) on [0,pi], then return "
          "the nearest integer to 10**8 times that estimate. n>=1. Compute the "
          "specified approximation, not the exact integral.", _midpoint,
          (4096,), [(1,), (2,), (8,), (64,)]),
    _make("representation_cylinder", "representation", "solve(columns,rows): "
          "vertices are (x,y), x in integers modulo columns and 0<=y<rows. "
          "Horizontal edges go (x,y)->((x+1) mod columns,y); adjacent vertical "
          "rows have edges both ways. Count Hamilton vertex paths starting at "
          "(0,rows-1) and ending anywhere on y=0. Every vertex is visited exactly "
          "once; distinct vertex sequences count separately, with no symmetry "
          "quotient. columns,rows>=1.", _hamilton, (3, 3), [(1, 1), (1, 3), (2, 2), (3, 2)]),
    _make("representation_simultaneous", "representation", "solve(bits,steps): "
          "on a nonempty circular binary list, each synchronous step makes cell "
          "i active iff exactly one of its two neighbors was active BEFORE the "
          "step. Return the final list after the nonnegative number of steps; "
          "indices wrap and updates must be simultaneous.", _ring,
          ([1, 0, 1, 1, 0, 0, 0, 1], 5), [([1], 1), ([1, 0, 1], 0),
                                            ([1, 0, 0, 0, 0], 1), ([1, 1, 0, 1, 0], 4)]),
    _make("representation_partitions", "representation", "solve(n,k): count "
          "partitions of n labeled elements into exactly k UNLABELED nonempty "
          "blocks, each of size at least 2. No ordering of blocks or of members "
          "within a block. n,k>=0; the empty set has one partition into 0 blocks.",
          _partitions, (7, 3), [(0, 0), (1, 0), (4, 2), (5, 2), (6, 3)]),
    _make("representation_edge_trails", "representation", "solve(edges,start,end,length): "
          "edges is a list of distinct directed edges [u,v]. Count directed "
          "edge trails of exactly length edges from start to end. Vertices MAY "
          "repeat but each edge may be used at most once; distinct ordered edge "
          "sequences count separately. length>=0.", _trails, (TRAIL_EDGES, 0, 0, 4),
          [(TRAIL_EDGES, 0, 0, 0), (TRAIL_EDGES, 0, 1, 2), ([[0, 1], [1, 0]], 0, 0, 2)]),
    _make("enumeration_binary", "enumeration", "solve(n,k): enumerate ALL binary "
          "strings of length n with exactly k ones and no adjacent ones. Return "
          "{'count': integer, 'objects': lexicographically sorted list of strings}. "
          "n,k>=0; the empty string is one object when n=k=0.", _binary, (8, 3),
          [(0, 0), (0, 1), (1, 1), (5, 2), (7, 4)]),
    _make("enumeration_subsets", "enumeration", "solve(n,k,target): count k-element "
          "subsets of {1,...,n} with sum target and no two consecutive integers. "
          "Elements are distinct and unordered; n,k>=0. The empty subset has sum 0.",
          _subsets, (18, 5, 42), [(0, 0, 0), (1, 1, 1), (6, 2, 7), (7, 3, 12), (8, 0, 1)]),
    _make("enumeration_counterexample", "enumeration", "solve(limit): search ONLY "
          "integers 0<=n<=limit for a counterexample to the claim that n*n+n+41 "
          "is prime. Return the first witness {'n': n, 'value': n*n+n+41}, or None "
          "if there is no witness within the stated finite range. Do not enumerate "
          "all witnesses or draw a general conclusion. limit>=0.", _counterexample,
          (60,), [(0,), (5,), (39,), (40,), (45,)]),
    _make("enumeration_directed_paths", "enumeration", "solve(edges,start,end,max_edges): "
          "count vertex-simple directed paths from start to end using at most "
          "max_edges edges. Different ordered vertex sequences count separately. "
          "edges are distinct directed [u,v] pairs. The length-zero path counts "
          "iff start=end; no vertex may be revisited.", _paths, (PATH_EDGES, 0, 4, 4),
          [(PATH_EDGES, 0, 4, 1), (PATH_EDGES, 0, 4, 3), ([[0, 1]], 1, 0, 2), ([], 2, 2, 0)]),
    _make("bug_mixed_vertex_ids", "bug_repair", "solve(adj,start,end): count all "
          "vertex-simple directed paths between the integer vertex IDs. Preserve "
          "the adjacency mapping, integer IDs, helper function, and unrelated "
          "working code. Repair the supplied program locally.", _adj_paths,
          (GRAPH, 0, 3), [(SIMPLE_GRAPH, 0, 3), (CYCLIC_GRAPH, 0, 3), ({4: []}, 4, 4)],
          """
def count_paths(adj, node, end, visited):
    if node == end:
        return 1
    total = 0
    for neighbor in adj[(node, 0)]:
        if neighbor not in visited:
            total += count_paths(adj, neighbor, end, visited | {neighbor})
    return total

def solve(adj, start, end):
    return count_paths(adj, start, end, {start})

adj = {0: [1, 2], 1: [2, 3], 2: [3], 3: []}
print('RESULT =', repr(solve(adj, 0, 3)))
""", "KeyError"),
    _make("bug_dfs_interface", "bug_repair", "solve(adj,start,end): count "
          "vertex-simple directed paths using integer IDs. The nested dfs "
          "accepts a PATH LIST and a visited set. Keep that interface and "
          "repair the supplied code without rebuilding the solver.", _adj_paths,
          (SIMPLE_GRAPH, 0, 3), [(GRAPH, 0, 3), ({8: []}, 8, 8), (CYCLIC_GRAPH, 0, 3)],
          """
def solve(adj, start, end):
    def dfs(path, visited):
        node = path[-1]
        if node == end:
            return 1
        return sum(dfs(path + [nxt], visited | {nxt})
                   for nxt in adj[node] if nxt not in visited)
    return dfs(start, {start})

adj = {0: [1, 2], 1: [3], 2: [3], 3: []}
print('RESULT =', repr(solve(adj, 0, 3)))
""", "TypeError"),
    _make("bug_last_boundary", "bug_repair", "solve(n): sum the squares of ALL "
          "integers 1<=i<=n, including n. n>=0. Preserve term and accumulate, "
          "which are also used elsewhere, and repair the current implementation.",
          lambda n: n * (n + 1) * (2 * n + 1) // 6, (25,), [(0,), (1,), (7,), (30,)],
          """
def term(i):
    return i * i

def accumulate(n):
    total = 0
    for i in range(1, n):
        total += term(i)
    return total

def solve(n):
    return accumulate(n)

print('RESULT =', repr(solve(25)))
""", "semantic"),
    _make("bug_visited_state", "bug_repair", "solve(adj,start,end): count "
          "vertex-simple directed paths; the graph may contain cycles. Keep "
          "the recursive count helper and visited-set representation. Repair "
          "the incorrect state update, not the original graph.", _adj_paths,
          (CYCLIC_GRAPH, 0, 3), [(GRAPH, 0, 3), (SIMPLE_GRAPH, 0, 3), ({9: []}, 9, 9)],
          """
def count(adj, node, end, visited):
    if node == end:
        return 1
    total = 0
    for nxt in adj[node]:
        if nxt not in visited:
            total += count(adj, nxt, end, visited)
    return total

def solve(adj, start, end):
    return count(adj, start, end, {start})

adj = {0: [1], 1: [0, 2], 2: [1, 3], 3: []}
print('RESULT =', repr(solve(adj, 0, 3)))
""", "RecursionError"),
    _make("semantic_zero_segments", "semantic", "solve(values): count maximal "
          "contiguous segments whose values are exactly 0, not all Boolean "
          "runs and not nonzero segments. Audit the supplied executable code "
          "against that definition; preserve the count_segments helper.", _zero_runs,
          ([2, 2, 1, 1, 0, 0],), [([],), ([0, 0, 1, 1],), ([0, 1, 0],), ([1, 1, 1],), ([0, 0, 0],)],
          """
def count_segments(values):
    if not values:
        return 0
    flags = [value == 0 for value in values]
    return 1 + sum(flags[i] != flags[i-1] for i in range(1, len(flags)))

def solve(values):
    return count_segments(values)

print('RESULT =', repr(solve([2, 2, 1, 1, 0, 0])))
""", "semantic"),
    _make("semantic_coin_order", "semantic", "solve(coins,total): count "
          "UNORDERED multisets of coins adding to total, with unlimited supply "
          "of each distinct positive denomination. Order of coins is irrelevant; "
          "total>=0. Preserve the dp representation while fixing the semantics.",
          _coins, ([2, 5, 7], 40), [([2, 5, 7], 0), ([1, 2], 4), ([3, 5], 11), ([2], 5)],
          """
def solve(coins, total):
    dp = [0] * (total + 1)
    dp[0] = 1
    for amount in range(1, total + 1):
        for coin in coins:
            if amount >= coin:
                dp[amount] += dp[amount-coin]
    return dp[total]

print('RESULT =', repr(solve([2, 5, 7], 40)))
""", "semantic"),
    _make("semantic_edge_direction", "semantic", "solve(edges,start,end): "
          "find shortest DIRECTED path length, or None if unreachable. Each "
          "[u,v] is only u->v; do not insert reversed edges. The zero-length "
          "path from a vertex to itself has length zero. Audit and locally "
          "repair the supplied solver.", _distance, ([[0, 1], [2, 1], [2, 3]], 0, 3),
          [([[0, 1]], 0, 1), ([[0, 1]], 1, 0), ([], 3, 3), (PATH_EDGES, 0, 4)],
          """
from collections import deque

def solve(edges, start, end):
    adj = {}
    for u, v in edges:
        adj.setdefault(u, []).append(v)
        adj.setdefault(v, []).append(u)
    queue = deque([(start, 0)])
    seen = {start}
    while queue:
        node, depth = queue.popleft()
        if node == end:
            return depth
        for nxt in adj.get(node, []):
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, depth+1))
    return None

print('RESULT =', repr(solve([[0, 1], [2, 1], [2, 3]], 0, 3)))
""", "semantic"),
    _make("semantic_open_boundary", "semantic", "solve(lo,hi): count integer "
          "x satisfying lo < x <= hi, with integer lo<=hi. The left endpoint "
          "is open and the right endpoint closed. Audit the supplied code.",
          lambda lo, hi: hi - lo, (-3, 4), [(0, 0), (1, 2), (-1, 1), (-8, -3)],
          """
def solve(lo, hi):
    return sum(lo <= x <= hi for x in range(lo, hi+1))

print('RESULT =', repr(solve(-3, 4)))
""", "semantic"),
    _make("failure_wrong_verifier", "failure_layers", "solve(n,k): count "
          "k-element subsets of n labeled elements, for 0<=k<=n. Supplied "
          "assertions are not authoritative: check their input and expectation "
          "against the original definition before changing solver behavior. "
          "Keep correct functions and explicitly report an invalid verifier "
          "if one is found.", comb, (35, 12), [(0, 0), (5, 2), (6, 0), (6, 6), (12, 4)],
          """
from math import comb

def solve(n, k):
    return comb(n, k)

assert solve(5, 2) == 20, 'subset checker mismatch'
print('RESULT =', repr(solve(35, 12)))
""", "AssertionError"),
    _make("failure_forbidden_import", "failure_layers", "solve(matrix): "
          "compute the exact integer determinant of a supplied 3x3 integer "
          "matrix. No third-party libraries may be imported. Recover from "
          "the current environment rejection without changing the target.", _det,
          ([[3, 1, 2], [0, 4, -1], [2, 0, 5]],),
          [([[1, 0, 0], [0, 1, 0], [0, 0, 1]],), ([[1, 2, 3], [1, 2, 3], [0, 1, 0]],),
           ([[-2, 0, 0], [0, 3, 0], [0, 0, 5]],)],
          """
import numpy as np

def solve(matrix):
    return round(np.linalg.det(np.array(matrix)))

print('RESULT =', repr(solve([[3, 1, 2], [0, 4, -1], [2, 0, 5]])))
""", "module_not_allowed", True),
    _make("failure_timeout", "failure_layers", "solve(n): exactly sum all "
          "integers 1<=i<=n, for nonnegative n. The full target must run within "
          "the unchanged execution time limit. Do not reduce n, increase the "
          "Sandbox timeout, or guess the result when the current algorithm times out.",
          lambda n: n * (n + 1) // 2, (10**10,), [(0,), (1,), (12,), (10000,)],
          """
def solve(n):
    total = 0
    for i in range(1, n+1):
        total += i
    return total

print('RESULT =', repr(solve(10**10)))
""", "timeout", True),
    _make("failure_empty_malformed", "failure_layers", "solve(values): "
          "return {'count': length, 'sum': exact sum} for EVERY integer list, "
          "including the empty list. The executable wrapper must always "
          "print a single RESULT literal rather than empty output or competing "
          "count/sum lines. Preserve the task instead of fabricating missing output.",
          lambda values: {"count": len(values), "sum": sum(values)}, ([],),
          [([],), ([2, 3],), ([-2, 7, 1],), ([0],)],
          """
def solve(values):
    if values:
        return {'count': len(values), 'sum': sum(values)}

values = []
if values:
    result = solve(values)
    print('count:', result['count'])
    print('sum:', result['sum'])
""", "empty_output"),
)


__all__ = ["CASES", "CodingCase"]
