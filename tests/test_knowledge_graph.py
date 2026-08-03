from math_agent.knowledge_graph import build_project_graph


def test_project_knowledge_graph_contains_six_node_types() -> None:
    graph = build_project_graph()

    assert {node["type"] for node in graph.nodes.values()} == {
        "subject",
        "subfield",
        "goal_type",
        "skill",
        "rule",
        "tool",
    }
    assert graph.edges


def test_graph_returns_local_tool_candidates() -> None:
    graph = build_project_graph()
    result = graph.dynamic_whitelist(
        subjects=["discrete_mathematics"],
        subfields=["combinatorial_counting"],
        goal_types=["compute_number"],
        keywords=["counting", "combination"],
        limit=5,
    )

    assert result["tools"]
    assert len(result["tools"]) <= 5
    assert all(f"tool:{name}" in graph.nodes for name in result["tools"])


def test_tool_statistics_change_without_network_or_database() -> None:
    graph = build_project_graph()
    tool_name = next(node["label"] for node in graph.nodes.values() if node["type"] == "tool")

    graph.record_tool_result(tool_name, success=True)
    node = graph.nodes[f"tool:{tool_name}"]

    assert node["call_count"] == 1
    assert node["success_count"] == 1
    assert node["success_rate"] == 1.0
