from math_agent.skills import (
    discover_skill_layers,
    discover_skills,
    load_skill_context,
    resolve_skill_layers,
)


def test_parent_discovery_stays_metadata_only() -> None:
    parents = discover_skills()
    assert len(parents) == 18
    assert all(item.layer == "category" for item in parents)
    assert all(item.user_invocable is False for item in parents)


def test_nested_layers_are_discovered_without_loading_bodies() -> None:
    layers = discover_skill_layers("discrete-mathematics")
    assert {item.layer for item in layers} == {"competition-skills", "error-cases"}
    assert all(item.user_invocable is False for item in layers)


def test_layer_selection_is_task_and_failure_sensitive() -> None:
    assert resolve_skill_layers("discrete-mathematics", task_type="prove") == [
        "discrete-mathematics:competition-skills"
    ]
    assert resolve_skill_layers(
        "discrete-mathematics", task_type="prove", has_failures=True
    ) == [
        "discrete-mathematics:competition-skills",
        "discrete-mathematics:error-cases",
    ]


def test_context_loads_only_selected_layers_with_budget() -> None:
    context = load_skill_context(
        "discrete-mathematics",
        layers=["discrete-mathematics:competition-skills"],
        layer_max_chars=120,
    )
    assert [item["layer"] for item in context["layers"]] == ["competition-skills"]
    assert len(context["layers"][0]["body"]) <= 120
