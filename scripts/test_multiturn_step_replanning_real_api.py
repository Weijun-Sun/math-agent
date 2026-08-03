"""Small offline helpers shared by the multi-turn planning diagnostics."""

from __future__ import annotations

import itertools
import re
from typing import Any


def brute_force_reference() -> dict[str, Any]:
    """Return the reference counts for the 12-gon coloring diagnostic."""

    valid: list[tuple[int, ...]] = []
    for coloring in itertools.product(range(3), repeat=12):
        if any(coloring.count(color) != 4 for color in range(3)):
            continue
        if any(coloring[index] == coloring[(index + 1) % 12] for index in range(12)):
            continue
        valid.append(coloring)

    def orbit_key(coloring: tuple[int, ...]) -> tuple[tuple[int, ...], ...]:
        rotations = [coloring[index:] + coloring[:index] for index in range(12)]
        reversed_coloring = tuple(reversed(coloring))
        rotations.extend(
            reversed_coloring[index:] + reversed_coloring[:index]
            for index in range(12)
        )
        return min(rotations)

    orbit_sizes: dict[tuple[int, ...], int] = {}
    for coloring in valid:
        key = orbit_key(coloring)
        orbit_sizes[key] = orbit_sizes.get(key, 0) + 1
    distribution: dict[int, int] = {}
    for size in orbit_sizes.values():
        distribution[size] = distribution.get(size, 0) + 1
    return {
        "labeled_valid_colorings": len(valid),
        "dihedral_orbits": len(orbit_sizes),
        "orbit_size_distribution": distribution,
    }


def namespace_path(steps: list[dict[str, Any]], path_number: int) -> list[dict[str, Any]]:
    return [
        {**step, "step_id": f"path_{path_number}.{step.get('step_id', '')}"}
        for step in steps
    ]


def compact_solve_steps(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            key: step.get(key, "")
            for key in ("step_id", "goal", "input", "result")
        }
        for step in steps
        if isinstance(step, dict)
    ]


def build_step_anchor(
    *,
    problem: str,
    path_id: str,
    current_step: dict[str, Any],
    solve_steps: list[dict[str, Any]],
) -> str:
    return (
        f"Original problem:\n{problem}\n"
        f"Current path: {path_id}\n"
        f"Current step:\n{current_step}\n"
        f"Completed reusable steps:\n{compact_solve_steps(solve_steps)}"
    )


def answer_contains_reference(text: str, reference: int) -> bool:
    return bool(re.search(rf"(?<!\d){int(reference)}(?!\d)", str(text or "")))


def compact_text_observation(text: str, limit: int = 1200) -> str:
    value = str(text or "")
    if len(value) <= limit:
        return value
    return "[earlier reasoning omitted]\n" + value[-limit:]

