from __future__ import annotations

from math_agent.math_tools.discrete_mathematics.discrete_tools import (
    cayley_tree_count,
    combination_count,
    euler_planar_edge_bound,
    fibonacci_number,
    function_properties,
    graph_adjacency,
    inclusion_exclusion_counts,
    is_connected,
    multiset_combination_count,
    permutation_count,
    recurrence_linear_first_order,
    relation_properties,
    set_difference,
    set_intersection,
    set_union,
    shortest_path_unweighted,
    truth_table,
)
from math_agent.math_tools.tool_manifests import load_tool_manifests
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher


def test_discrete_contracts_are_specific_and_complete() -> None:
    contracts = {
        name: contract
        for name, contract in load_tool_manifests().items()
        if contract.subject == "discrete_mathematics"
    }
    assert len(contracts) == 20
    assert {"discover_exact_sequence", "verify_discovery_formula"} <= set(contracts)
    forbidden = {
        "All supplied arguments",
        "computed fields described above",
        "Required arguments:",
        "lower summation index",
        "pass symbolic expressions",
    }
    for name, contract in contracts.items():
        function = contract.native_tool["function"]
        combined = " ".join(
            [
                function["description"],
                *(item["description"] for item in function["parameters"]["properties"].values()),
            ]
        )
        assert function["description"].isascii(), name
        assert "Returns:" in function["description"], name
        assert "Conditions:" in function["description"], name
        assert not any(phrase in combined for phrase in forbidden), name
        assert contract.conditions, name
        assert contract.return_description, name


def test_set_relation_mapping_and_logic_tools() -> None:
    assert set_union([[1, 2], [2, 3]]) == {1, 2, 3}
    assert set_intersection([[1, 2, 3], [2, 3, 4]]) == {2, 3}
    assert set_difference([1, 2, 3], [2, 4]) == {1, 3}
    assert relation_properties(
        [1, 2],
        [[1, 1], [2, 2], [1, 2], [2, 1]],
    ) == {
        "reflexive": True,
        "symmetric": True,
        "transitive": True,
        "equivalence": True,
    }
    assert function_properties([1, 2], ["a", "b"], ["1", "2"], ["a", "b"]) == {
        "well_defined": True,
        "injective": True,
        "surjective": True,
        "bijective": True,
    }
    assert truth_table("p & q", ["p", "q"]) == [
        {"p": False, "q": False, "value": False},
        {"p": False, "q": True, "value": False},
        {"p": True, "q": False, "value": False},
        {"p": True, "q": True, "value": True},
    ]


def test_counting_graph_and_recurrence_tools() -> None:
    assert combination_count(5, 2) == 10
    assert permutation_count(5, 2) == 20
    assert multiset_combination_count(3, 2) == 6
    assert inclusion_exclusion_counts([20, 7, 1]) == 14
    assert cayley_tree_count(4) == 16
    assert fibonacci_number(10) == 55
    assert euler_planar_edge_bound(5) == 9
    assert recurrence_linear_first_order(2, 3, 1) == "a_n = 2^n * 1 + 3 * (2^n - 1) / (2 - 1)"

    edges = [["a", "b"], ["b", "c"]]
    assert graph_adjacency(edges) == {"a": {"b"}, "b": {"a", "c"}, "c": {"b"}}
    assert is_connected(edges, ["a", "b", "c"]) is True
    assert is_connected(edges, ["a", "b", "c", "d"]) is False
    assert shortest_path_unweighted(edges, "a", "c") == ["a", "b", "c"]


def test_relation_json_pairs_execute_through_dispatcher() -> None:
    dispatcher = MathToolDispatcher(timeout=20)
    execution = dispatcher.execute(
        {
            "request_id": "relation_json_pairs",
            "tool_name": "relation_properties",
            "arguments": {
                "elements": [1, 2],
                "relation": [[1, 1], [2, 2]],
            },
        },
        active_tools=["relation_properties"],
    )
    assert execution.status == "success"
    assert execution.result == {
        "reflexive": True,
        "symmetric": True,
        "transitive": True,
        "equivalence": True,
    }
