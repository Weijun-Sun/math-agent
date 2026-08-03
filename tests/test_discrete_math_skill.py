from __future__ import annotations

from math_agent.knowledge.skills.discrete_math import classify, load_references
from math_agent.knowledge.taxonomy import subjects


def test_discrete_skill_classifies_core_domains_and_tasks() -> None:
    cases = [
        (
            "Prove every k-regular bipartite graph has a perfect matching",
            "matching_flow",
            "prove",
        ),
        ("Count subsets with no two adjacent elements", "combinatorial_counting", "count"),
        (
            "Prove R is an equivalence relation and find equivalence classes",
            "discrete_sets_relations",
            "prove",
        ),
        ("Solve the recurrence a_n=3a_{n-1}-2a_{n-2}", "recurrence_generating_functions", "compute"),
        (
            "Determine whether a propositional formula is a tautology",
            "discrete_logic",
            "decide",
        ),
        ("Solve 3x congruent to 5 modulo 7", "discrete_number_theory", "compute"),
    ]

    for problem, subtype, task_type in cases:
        result = classify(problem)
        assert result.subtype == subtype
        assert result.task_type == task_type
        assert result.reference_files


def test_project_taxonomy_uses_discrete_skill_subfields() -> None:
    problem = "Find the shortest path in a connected graph"
    subject = subjects.classify_subject(problem)
    assert subject == "discrete_math"
    assert subjects.classify_subfield(problem, subject) == "graph_basic"
    assert "bfs_dfs" in subjects.methods_for_subfield("graph_basic")


def test_skill_references_load_with_a_bounded_payload() -> None:
    content = load_references(("proof-methods.md", "matching-flow.md"), max_chars=500)
    assert "Reference: proof-methods.md" in content
    assert len(content) <= 600


def test_specific_subtypes_win_against_broad_keywords() -> None:
    matching = classify("Graph theory: prove every k-regular bipartite graph has a perfect matching")
    assert matching.subtype == "matching_flow"
    assert matching.secondary_domains

    lattice = classify("Draw the Hasse diagram and decide whether this poset is a distributive lattice")
    assert lattice.subtype == "boolean_lattice"

    tree = classify("Compute the number of spanning trees of a complete graph using Cayley")
    assert tree.subtype == "trees"


def test_mixed_language_task_priority_and_bounded_references() -> None:
    result = classify("Use inclusion-exclusion to count how many subsets avoid adjacent elements")
    assert result.subtype == "combinatorial_counting"
    assert result.task_type == "count"
    assert len(result.reference_files) <= 2

    algorithm = classify("Design an algorithm to find shortest path in an unweighted graph and give complexity")
    assert algorithm.subtype == "graph_basic"
    assert algorithm.task_type == "design_algorithm"
    assert algorithm.reference_files[-1] == "verification.md"


def test_low_signal_input_is_explicitly_general() -> None:
    result = classify("Please solve this problem")
    assert result.subtype == "general"
    assert result.confidence == 0.0
    assert result.ambiguous is False
