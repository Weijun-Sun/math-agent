"""Independent structural checks for deterministic discrete-math tool results."""

from __future__ import annotations

from collections import Counter
from math import comb, gcd, perm
from typing import Any, Mapping, Sequence


DISCRETE_TOOL_NAMES = frozenset(
    {
        "set_union",
        "combinatorics_counting",
        "number_theory_arithmetic",
        "set_intersection",
        "set_difference",
        "relation_properties",
        "relation_closures",
        "equivalence_classes",
        "function_properties",
        "truth_table",
        "logic_normal_forms",
        "combination_count",
        "permutation_count",
        "multiset_combination_count",
        "inclusion_exclusion_counts",
        "fibonacci_number",
        "recurrence_linear_first_order",
        "linear_recurrence_term",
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
        "gcd_lcm",
        "prime_factorization",
        "modular_inverse",
        "solve_linear_congruence",
        "modular_power",
        "euler_totient",
        "chinese_remainder",
        "solve_linear_diophantine",
        "check_operation_table",
        "dfa_accepts",
        "dfa_reachable_states",
        "minimize_dfa",
        "probability_fraction",
        "exact_discrete_expectation",
    }
)


def _report(valid: bool, *checks: str, reason: str = "") -> dict[str, Any]:
    return {
        "applicable": True,
        "valid": bool(valid),
        "checks": list(checks),
        "reason": reason,
    }


def _undirected_edges(edges: Sequence[Sequence[Any]]) -> Counter[frozenset[Any]]:
    return Counter(frozenset((edge[0], edge[1])) for edge in edges)


def verify_discrete_tool_result(
    tool_name: str,
    arguments: Mapping[str, Any],
    result: Any,
) -> dict[str, Any]:
    """Check a tool result with invariants independent of its implementation.

    A mathematically valid ``{"applicable": false, ...}`` response is accepted
    as an explicit non-result.  It must never be interpreted as a computed
    mathematical answer by the caller.
    """

    name = str(tool_name or "")
    if name not in DISCRETE_TOOL_NAMES:
        return {"applicable": False, "valid": True, "checks": [], "reason": "not a discrete tool"}
    if isinstance(result, dict) and result.get("applicable") is False:
        return _report(True, "explicit_not_applicable")
    try:
        if name == "truth_table":
            variables = list(arguments.get("variables", []))
            rows = list(result)
            assignments = {
                tuple(bool(row[var]) for var in variables)
                for row in rows
            }
            valid = len(rows) == 2 ** len(variables) and len(assignments) == len(rows)
            return _report(valid, "row_count", "unique_assignments")

        if name == "logic_normal_forms":
            required = {"applicable", "cnf", "dnf", "satisfiable", "tautology", "contradiction"}
            return _report(isinstance(result, dict) and required <= set(result), "logic_schema")

        if name == "relation_closures":
            elements = set(arguments.get("elements", []))
            original = {tuple(pair) for pair in arguments.get("relation", [])}
            reflexive = {tuple(pair) for pair in result["reflexive"]}
            symmetric = {tuple(pair) for pair in result["symmetric"]}
            transitive = {tuple(pair) for pair in result["transitive"]}
            valid = (
                original <= reflexive
                and original <= symmetric
                and original <= transitive
                and {(x, x) for x in elements} <= reflexive
                and all((b, a) in symmetric for a, b in symmetric)
                and all(
                    (a, d) in transitive
                    for a, b in transitive
                    for c, d in transitive
                    if b == c
                )
            )
            return _report(valid, "contains_original", "closure_properties")

        if name == "equivalence_classes" and result is not None:
            classes = [set(block) for block in result]
            union = set().union(*classes) if classes else set()
            disjoint = sum(len(block) for block in classes) == len(union)
            return _report(disjoint and union == set(arguments.get("elements", [])), "partition")

        if name == "combination_count":
            return _report(result == comb(int(arguments["n"]), int(arguments["k"])), "exact_combination")
        if name == "permutation_count":
            return _report(result == perm(int(arguments["n"]), int(arguments["k"])), "exact_permutation")
        if name == "multiset_combination_count":
            n, k = int(arguments["n"]), int(arguments["k"])
            return _report(result == comb(n + k - 1, k), "stars_and_bars")
        if name == "inclusion_exclusion_counts":
            expected = sum((-1) ** i * int(value) for i, value in enumerate(arguments["counts"]))
            return _report(result == expected, "alternating_sum")

        if name == "linear_recurrence_term":
            coefficients = [int(value) for value in arguments["coefficients"]]
            values = [int(value) for value in arguments["initial_values"]]
            n = int(arguments["n"])
            for _ in range(len(values), n + 1):
                values.append(sum(coefficients[i] * values[-1 - i] for i in range(len(coefficients))))
            return _report(result == values[n], "initial_values", "recurrence_replay")

        if name == "is_bipartite" and result.get("bipartite"):
            parts = [set(block) for block in result["parts"]]
            edges = [tuple(edge) for edge in arguments.get("edges", [])]
            nodes = set(arguments.get("nodes", [])) | {node for edge in edges for node in edge}
            valid = (
                len(parts) == 2
                and parts[0].isdisjoint(parts[1])
                and parts[0] | parts[1] == nodes
                and all((a in parts[0]) != (b in parts[0]) for a, b in edges)
            )
            return _report(valid, "partition", "edge_crossing")

        if name == "topological_sort" and result is not None:
            position = {node: index for index, node in enumerate(result)}
            edges = [tuple(edge) for edge in arguments.get("edges", [])]
            valid = len(position) == len(result) and all(position[a] < position[b] for a, b in edges)
            return _report(valid, "edge_order")

        if name == "euler_trail" and result is not None:
            used = _undirected_edges(list(zip(result, result[1:])))
            expected = _undirected_edges(arguments.get("edges", []))
            return _report(used == expected, "every_edge_once")

        if name == "euler_planar_edge_bound":
            vertices = int(arguments["vertices"])
            return _report(result == 3 * vertices - 6, "planar_bound_formula")

        if name == "minimum_spanning_tree":
            chosen = result["edges"]
            valid = result["weight"] == sum(edge[2] for edge in chosen)
            if result.get("connected"):
                nodes = set(arguments.get("nodes", []))
                nodes.update(node for edge in arguments.get("weighted_edges", []) for node in edge[:2])
                valid = valid and len(chosen) == max(0, len(nodes) - 1)
            return _report(valid, "weight_sum", "tree_edge_count")

        if name == "gcd_lcm":
            numbers = [int(value) for value in arguments.get("numbers", [])]
            valid = bool(numbers) and all(number % result["gcd"] == 0 for number in numbers)
            return _report(valid, "gcd_divides_inputs")

        if name == "modular_inverse" and result is not None:
            a, modulus = int(arguments["a"]), int(arguments["modulus"])
            return _report((a * int(result)) % modulus == 1, "inverse_substitution")
        if name == "solve_linear_congruence":
            a, b, modulus = (int(arguments[key]) for key in ("a", "b", "modulus"))
            valid = all((a * int(x) - b) % modulus == 0 for x in result)
            return _report(valid, "congruence_substitution")
        if name == "modular_power":
            modulus = int(arguments["modulus"])
            valid = isinstance(result, int) and 0 <= result < modulus
            return _report(valid, "canonical_residue")
        if name == "chinese_remainder" and result.get("has_solution"):
            residue = int(result["residue"])
            valid = all(
                residue % int(modulus) == int(expected) % int(modulus)
                for expected, modulus in arguments["congruences"]
            )
            return _report(valid, "all_congruences")
        if name == "solve_linear_diophantine" and result.get("has_solution"):
            a, b, c = (int(arguments[key]) for key in ("a", "b", "c"))
            x, y = map(int, result["particular"])
            return _report(a * x + b * y == c, "particular_substitution")

        if name == "dfa_accepts" and result.get("applicable"):
            symbols = arguments.get("input_symbols", [])
            return _report(len(result["trace"]) == len(symbols) + 1, "trace_length")
        if name == "dfa_reachable_states":
            return _report(arguments["start_state"] in result, "start_reachable")
        if name == "minimize_dfa" and result.get("applicable"):
            states = [state for block in result["partitions"] for state in block]
            return _report(len(states) == len(set(states)), "partition_disjoint")

        if name == "probability_fraction" and result.get("applicable"):
            num, den = int(result["numerator"]), int(result["denominator"])
            return _report(den > 0 and 0 <= num <= den and gcd(num, den) == 1, "reduced_probability")
        if name == "exact_discrete_expectation" and result.get("applicable"):
            return _report("expectation" in result and "variance" in result, "moment_schema")

        return _report(True, "type_and_execution")
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        return _report(False, reason=f"{type(exc).__name__}: {exc}")


__all__ = ["DISCRETE_TOOL_NAMES", "verify_discrete_tool_result"]
