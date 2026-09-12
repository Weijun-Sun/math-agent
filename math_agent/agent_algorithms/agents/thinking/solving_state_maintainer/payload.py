from __future__ import annotations

from typing import Any, Mapping

from ._shared import (
    current_strategy,
    next_action,
    select_avoid_restart,
    token_count,
)


def maintenance_payload(packet: Mapping[str, Any]) -> str:
    blocks = [
        "<PROBLEM>",
        str(packet.get("problem", "")),
        "</PROBLEM>",
    ]
    draft = str(packet.get("solution_draft") or "").strip()
    if draft and draft.upper() != "NO_CHANGE":
        blocks.extend(
            [
                "<SOLUTION_DRAFT>",
                draft,
                "</SOLUTION_DRAFT>",
            ]
        )
    blocks.extend(
        [
            "<SOLVING_STATE>",
            str(packet.get("previous_solving_state", {})),
            "</SOLVING_STATE>",
            "<LATEST_REASONING>",
            str(packet.get("latest_reasoning", "")),
            "</LATEST_REASONING>",
            "<GENERATION_REPORT>",
            str(packet.get("generation_report", {})),
            "</GENERATION_REPORT>",
            "<MATERIAL_COVERAGE>",
            str(packet.get("coverage_report", {})),
            "</MATERIAL_COVERAGE>",
        ]
    )
    return "\n".join(blocks)


def progress_payload(packet: Mapping[str, Any]) -> str:
    """Build the narrow input envelope consumed by ProgressAgent."""

    return "\n".join(
        [
            "<PROBLEM>",
            str(packet.get("problem", "")),
            "</PROBLEM>",
            "<PREVIOUS_SOLVING_STATE>",
            str(packet.get("previous_solving_state", {})),
            "</PREVIOUS_SOLVING_STATE>",
            "<LATEST_REASONING>",
            str(packet.get("latest_reasoning", "")),
            "</LATEST_REASONING>",
            "<GENERATION_REPORT>",
            str(packet.get("generation_report", {})),
            "</GENERATION_REPORT>",
        ]
    )


def solution_draft_payload(packet: Mapping[str, Any]) -> str:
    """Build the three-field input envelope consumed by SolutionDraftAgent.

    Progress extraction runs in parallel with drafting.  Its result, the
    previous progress snapshot, and the generation report are therefore not
    inputs to this request and must not be serialized here.
    """

    blocks = [
            "<solution_draft_input>",
            "<problem>",
            str(packet.get("problem", "")),
            "</problem>",
            "<previous_solution_draft>",
            str(packet.get("previous_solution_draft", "")),
            "</previous_solution_draft>",
            "<latest_reasoning>",
            str(packet.get("latest_reasoning", "")),
            "</latest_reasoning>",
        ]
    feedback = str(packet.get("verification_feedback") or "").strip()
    if feedback:
        blocks.extend(["<verification_feedback>", feedback, "</verification_feedback>"])
    blocks.append("</solution_draft_input>")
    return "\n".join(blocks)


def build_quick_review(
    *,
    solving_state: Mapping[str, Any],
    next_action_override: str = "",
) -> str:
    review = {
        "problem_modeling": str(solving_state.get("problem_modeling") or "").strip(),
        "strategy": dict(current_strategy(solving_state)),
        "verified_results": list(solving_state.get("verified_results", []) or []),
        "working_results": list(solving_state.get("working_results", []) or []),
        "strategy_history": select_avoid_restart(solving_state.get("strategy_history", [])),
        "next_action": next_action(solving_state, next_action_override),
    }
    return "<QUICK_REVIEW>\n" + _mapping_text(review) + "\n</QUICK_REVIEW>"


def _mapping_text(value: Mapping[str, Any]) -> str:
    lines: list[str] = []
    for key, item in value.items():
        if isinstance(item, Mapping):
            lines.append(f"{key}:")
            for subkey, subitem in item.items():
                if str(subitem or "").strip():
                    lines.append(f"  {subkey}: {subitem}")
        elif isinstance(item, list):
            lines.append(f"{key}:")
            if not item:
                lines.append("  NONE")
            for entry in item:
                if isinstance(entry, Mapping):
                    rendered = ", ".join(
                        f"{subkey}: {subitem}"
                        for subkey, subitem in entry.items()
                        if str(subitem or "").strip()
                    )
                    if rendered:
                        lines.append(f"  - {rendered}")
                elif str(entry or "").strip():
                    lines.append(f"  - {entry}")
        elif str(item or "").strip():
            lines.append(f"{key}: {item}")
    return "\n".join(lines).strip()


__all__ = [
    "build_quick_review",
    "maintenance_payload",
    "progress_payload",
    "solution_draft_payload",
]
