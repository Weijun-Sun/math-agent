"""Deterministic, role-specific Context Views derived from SolveState."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import json
from typing import Any, Mapping


@dataclass(frozen=True)
class ContextView:
    view_name: str
    payload: dict[str, Any]
    messages: list[dict[str, Any]]
    omitted: dict[str, int] = field(default_factory=dict)
    context_version: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "view_name": self.view_name,
            "payload": deepcopy(self.payload),
            "messages": deepcopy(self.messages),
            "omitted": dict(self.omitted),
            "context_version": self.context_version,
        }


class ContextBuilder:
    """The only component that turns canonical state into model messages."""

    VIEWS = frozenset({"planner", "solver", "controller", "verifier", "finalizer"})

    def build(
        self,
        view_name: str,
        state: Mapping[str, Any],
        *,
        max_chars: int = 32_000,
    ) -> ContextView:
        view = str(view_name or "solver").strip().lower()
        if view not in self.VIEWS:
            raise ValueError(f"unsupported context view: {view}")
        solve_state = state.get("solve_state") if isinstance(state.get("solve_state"), Mapping) else state
        solve_state = solve_state if isinstance(solve_state, Mapping) else {}
        payload = self._payload(view, state, solve_state)
        bounded, omitted = _bounded_payload(payload, max(2_000, int(max_chars)))
        content = json.dumps(bounded, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        messages = [{"role": "user", "content": content}]
        return ContextView(
            view_name=view,
            payload=bounded,
            messages=messages,
            omitted=omitted,
            context_version=_safe_int(solve_state.get("context_version"), 0),
        )

    def _payload(
        self,
        view: str,
        state: Mapping[str, Any],
        solve_state: Mapping[str, Any],
    ) -> dict[str, Any]:
        problem = str(
            solve_state.get("original_problem")
            or state.get("problem")
            or solve_state.get("problem")
            or ""
        )
        obligations = _list_or_mapping(solve_state.get("root_obligations"))
        plan = solve_state.get("plan_state", {})
        plan = deepcopy(dict(plan)) if isinstance(plan, Mapping) else {}
        current_step_id = str(solve_state.get("current_step_id") or "")
        current_step = _current_step(plan, current_step_id)
        facts = _relevant_facts(solve_state, current_step)
        artifacts = _relevant_artifacts(solve_state, current_step_id)
        conditions = _conditions(solve_state, state)
        skills = {
            "loaded_skills": deepcopy(solve_state.get("loaded_skills", [])),
            "active_skill": str(solve_state.get("skill_name") or ""),
        }

        if view == "planner":
            return {
                "view": view,
                "original_problem": problem,
                "root_obligations": obligations,
                "problem_spec": deepcopy(solve_state.get("problem_spec", {})),
                "verified_facts": _verified_facts(solve_state),
                "plan": plan,
                "failed_methods": _failed_methods(solve_state),
            }
        if view == "solver":
            return {
                "view": view,
                "problem_spec": deepcopy(solve_state.get("problem_spec", {})),
                "conditions": conditions,
                "current_step": current_step,
                "dependencies": _dependencies(current_step, plan, facts),
                "relevant_facts": facts,
                "relevant_artifacts": artifacts,
                "skills": skills,
                "failed_relevant_methods": _failed_methods(solve_state, current_step),
            }
        if view == "controller":
            return {
                "view": view,
                "current_goal": current_step.get("goal", "") if isinstance(current_step, Mapping) else "",
                "current_step_id": current_step_id,
                "step_status": current_step.get("status", "") if isinstance(current_step, Mapping) else "",
                "current_candidate_artifacts": artifacts,
                "allowed_actions": deepcopy(solve_state.get("allowed_actions", [])),
                "active_tools": deepcopy(solve_state.get("active_tools", [])),
                "remaining_budget": deepcopy(solve_state.get("remaining_budget", {})),
            }
        if view == "verifier":
            return {
                "view": view,
                "claim": _current_claim(solve_state, current_step),
                "evidence": artifacts,
                "relevant_constraints": conditions,
                "deterministic_checks": deepcopy(solve_state.get("deterministic_checks", [])),
                "dependencies": _dependencies(current_step, plan, facts),
            }
        return {
            "view": view,
            "original_target": problem,
            "root_obligations": obligations,
            "root_goal_coverage": deepcopy(solve_state.get("root_goal_closure", {})),
            "best_available_candidate": deepcopy(
                solve_state.get("best_available_answer")
                or solve_state.get("best_available_candidates", [])
            ),
            "supported_facts": _verified_facts(solve_state),
        }


def _current_step(plan: Mapping[str, Any], step_id: str) -> dict[str, Any]:
    steps = plan.get("steps", {})
    if isinstance(steps, Mapping) and isinstance(steps.get(step_id), Mapping):
        return deepcopy(dict(steps[step_id]))
    return {}


def _relevant_facts(state: Mapping[str, Any], step: Mapping[str, Any]) -> list[dict[str, Any]]:
    values: list[Any] = []
    for key in ("fact_ledger", "working_fact_ledger"):
        ledger = state.get(key, {})
        values.extend(
            list(ledger.values()) if isinstance(ledger, Mapping)
            else ledger if isinstance(ledger, list) else []
        )
    allowed = set(str(item) for item in step.get("allowed_fact_ids", []) or [])
    selected = [
        item for item in values
        if isinstance(item, Mapping)
        and _active_fact(item)
        and (not allowed or str(item.get("fact_id")) in allowed)
    ]
    return deepcopy(selected[-16:])


def _verified_facts(state: Mapping[str, Any]) -> list[dict[str, Any]]:
    ledger = state.get("fact_ledger", {})
    values = list(ledger.values()) if isinstance(ledger, Mapping) else ledger if isinstance(ledger, list) else []
    return deepcopy([
        item for item in values
        if isinstance(item, Mapping)
        and _active_fact(item)
        and str(item.get("status", "")).lower() == "verified"
    ][-24:])


def _relevant_artifacts(state: Mapping[str, Any], step_id: str) -> list[dict[str, Any]]:
    artifacts = state.get("tool_artifacts", {})
    values = list(artifacts.values()) if isinstance(artifacts, Mapping) else artifacts if isinstance(artifacts, list) else []
    return deepcopy([
        item for item in values
        if isinstance(item, Mapping)
        and _active_artifact(item)
        and (not step_id or str(item.get("step_id")) == step_id)
    ][-12:])


def _active_fact(item: Mapping[str, Any]) -> bool:
    status = str(item.get("status") or "").strip().lower()
    return bool(item.get("active", True)) and status not in {
        "rejected", "revoked", "superseded", "archived", "contradicted",
    }


def _active_artifact(item: Mapping[str, Any]) -> bool:
    status = str(item.get("status") or "candidate").strip().lower()
    return status not in {"rejected", "revoked", "superseded", "archived", "contradicted"}


def _conditions(state: Mapping[str, Any], outer: Mapping[str, Any]) -> list[Any]:
    spec = state.get("problem_spec", {})
    values: list[Any] = []
    for source in (spec, state, outer):
        if not isinstance(source, Mapping):
            continue
        for key in ("conditions", "hard_conditions", "hard_constraints", "constraints"):
            value = source.get(key)
            if isinstance(value, list):
                values.extend(deepcopy(value))
    return _unique(values)


def _dependencies(step: Mapping[str, Any], plan: Mapping[str, Any], facts: list[dict[str, Any]]) -> list[Any]:
    if not isinstance(step, Mapping):
        return []
    ids = {str(item) for item in step.get("dependencies", []) or []}
    fact_ids = {str(item.get("fact_id")) for item in facts if isinstance(item, Mapping)}
    return [item for item in ids.union(fact_ids) if item]


def _failed_methods(state: Mapping[str, Any], step: Mapping[str, Any] | None = None) -> list[Any]:
    values = state.get("failed_strategy_ledger") or state.get("failed_strategies") or []
    if not isinstance(values, list):
        return []
    current = str(step.get("id") or step.get("step_id") or "") if isinstance(step, Mapping) else ""
    selected = [item for item in values if not current or not isinstance(item, Mapping) or str(item.get("step_id") or "") in {"", current}]
    return deepcopy(selected[-16:])


def _current_claim(state: Mapping[str, Any], step: Mapping[str, Any]) -> Any:
    return deepcopy(
        state.get("current_claim")
        or state.get("current_candidate")
        or step.get("expected_output")
        or step.get("goal", "")
    )


def _list_or_mapping(value: Any) -> list[Any]:
    if isinstance(value, Mapping):
        return deepcopy(list(value.values()))
    return deepcopy(value) if isinstance(value, list) else []


def _unique(values: list[Any]) -> list[Any]:
    result: list[Any] = []
    markers: set[str] = set()
    for value in values:
        marker = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
        if marker not in markers:
            markers.add(marker)
            result.append(value)
    return result


def _bounded_payload(payload: dict[str, Any], max_chars: int) -> tuple[dict[str, Any], dict[str, int]]:
    value = deepcopy(payload)
    omitted: dict[str, int] = {}
    while len(json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)) > max_chars:
        candidates = [
            key for key, item in value.items()
            if isinstance(item, list) and len(item) > 1
        ]
        if not candidates:
            break
        key = max(candidates, key=lambda item: len(value[item]))
        original = len(value[key])
        value[key] = value[key][max(1, original // 2) :]
        omitted[key] = omitted.get(key, 0) + original - len(value[key])
    return value, omitted


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


__all__ = ["ContextBuilder", "ContextView"]
