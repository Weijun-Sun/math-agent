from __future__ import annotations

import json
import re

from math_agent.skills import (
    discover_derived_skills,
    discover_skills,
    load_derived_skill_context,
    load_skill,
    load_skill_context,
    resolve_skill,
)


def test_discovery_returns_only_skill_metadata() -> None:
    descriptors = discover_skills()
    assert len(descriptors) == 18
    assert {item.name for item in descriptors} >= {
        "discrete-mathematics",
        "mathematical-analysis",
        "topology",
    }
    assert all(item.description and item.path.name == "SKILL.md" for item in descriptors)


def test_category_resolves_to_one_lazy_skill() -> None:
    node = resolve_skill(category="离散数学")
    assert node["skill"] == "discrete-mathematics"
    loaded = load_skill(node["skill"])
    assert loaded["name"] == "discrete-mathematics"
    assert "Discrete Mathematics" in loaded["body"]


def test_subject_alias_and_context_budget() -> None:
    node = resolve_skill(subject="calculus")
    assert node["skill"] == "mathematical-analysis"
    context = load_skill_context(node["skill"], max_chars=300)
    assert len(context["body"]) <= 300
    assert context["references"] == {}


def test_category_wins_over_shared_subject() -> None:
    node = resolve_skill(category="统计推断", subject="probability_statistics")
    assert node["skill"] == "statistical-inference"

    node = resolve_skill(category="随机过程", subject="probability_statistics")
    assert node["skill"] == "stochastic-processes"


def test_explicit_skill_name_wins_over_other_inputs() -> None:
    node = resolve_skill(
        skill_name="topology",
        category="统计推断",
        subject="probability_statistics",
    )
    assert node["skill"] == "topology"


def test_skills_do_not_depend_on_deleted_legacy_library() -> None:
    for descriptor in discover_skills():
        body = descriptor.path.read_text(encoding="utf-8")
        assert "knowledge/skills" not in body
        assert not re.search(r"[A-Za-z]:[/\\]", body)


def test_derived_skills_are_metadata_only_until_selected() -> None:
    from math_agent.skills.loader import DERIVED_ROOT

    assert DERIVED_ROOT.parent.name == "cards"
    descriptors = discover_derived_skills()
    assert len(descriptors) >= 8
    assert all(item.layer == "derived" for item in descriptors)
    assert all(item.when_to_use and item.when_not_to_use for item in descriptors)

    loaded = load_derived_skill_context("finite-state-counting", max_chars=240)
    assert loaded["name"] == "finite-state-counting"
    assert len(loaded["body"]) <= 240
    assert loaded["metadata"]["layer"] == "derived"

    unified = load_skill("finite-state-counting", max_chars=240)
    assert unified["layer"] == "derived"
    assert len(unified["body"]) <= 240


def test_all_eighteen_categories_have_method_indexes() -> None:
    from math_agent.skills.loader import CARD_ROOT

    categories = discover_skills()
    assert len(categories) == 18
    for category in categories:
        index = (
            CARD_ROOT
            / category.category_dir
            / "competition-skills"
            / "derived-methods"
            / "index.json"
        )
        payload = json.loads(index.read_text(encoding="utf-8"))
        assert payload["parent"] == category.name
        assert payload["method_skills"]


def test_skill_tree_is_valid_and_has_all_first_level_nodes() -> None:
    from math_agent.skills.loader import TREE_PATH

    payload = json.loads(TREE_PATH.read_text(encoding="utf-8"))
    nodes = payload["nodes"]
    assert payload["root"] == "mathematics"
    assert len([node for node in nodes if node["id"] != "general"]) == 18
    assert all(node.get("parent") == "mathematics" for node in nodes)
