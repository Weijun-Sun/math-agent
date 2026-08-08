from __future__ import annotations

from math_agent.skills import discover_skills, load_skill, resolve_skill


def test_skill_library_has_one_entry_per_math_category() -> None:
    descriptors = discover_skills()
    assert len(descriptors) == 18
    assert all(descriptor.description for descriptor in descriptors)


def test_resolver_loads_the_selected_skill_lazily() -> None:
    node = resolve_skill(category="离散数学", subject="discrete_math")
    loaded = load_skill(node["skill"])
    assert loaded["name"] == "discrete-mathematics"
    assert loaded["body"]


def test_skill_library_has_no_legacy_dependency() -> None:
    assert all("knowledge/skills" not in descriptor.path.read_text(encoding="utf-8") for descriptor in discover_skills())
