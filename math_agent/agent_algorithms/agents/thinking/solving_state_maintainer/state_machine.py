from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from typing import Any, Mapping

SOLVING_STATE_FIELDS = (
    "problem_modeling",
    "strategy",
    "strategy_history",
    "next_action",
    "working_results",
    "verified_results",
    "coverage_gap",
    "candidate_answer",
    "solve_status",
)

SOLVE_STATUSES = {"solving", "ready_for_final"}
WORKING_SOURCES = {"reason", "compute"}
VERIFIED_KINDS = {"given", "equivalence", "proved", "computed"}


class SolvingStateValidationError(ValueError):
    """Raised when solving_state violates the canonical contract."""


def default_solving_state() -> dict[str, Any]:
    return {
        "problem_modeling": "",
        "strategy": None,
        "strategy_history": [],
        "next_action": None,
        "working_results": [],
        "verified_results": [],
        "coverage_gap": [],
        "candidate_answer": None,
        "solve_status": "solving",
    }


def validate_solving_state(state: Mapping[str, Any]) -> None:
    if not isinstance(state, Mapping):
        raise SolvingStateValidationError("solving_state must be a mapping")
    extra = sorted(set(state) - set(SOLVING_STATE_FIELDS))
    if extra:
        raise SolvingStateValidationError(f"extra solving_state fields: {extra}")
    missing = [key for key in SOLVING_STATE_FIELDS if key not in state]
    if missing:
        raise SolvingStateValidationError(f"missing solving_state fields: {missing}")
    if not isinstance(state["problem_modeling"], str):
        raise SolvingStateValidationError("problem_modeling must be str")
    _validate_strategy(state["strategy"])
    _validate_strategy_history(state["strategy_history"])
    _validate_next_action(state["next_action"])
    _validate_working_results(state["working_results"])
    _validate_verified_results(state["verified_results"])
    if not isinstance(state["coverage_gap"], list) or not all(
        isinstance(item, str) for item in state["coverage_gap"]
    ):
        raise SolvingStateValidationError("coverage_gap must be list[str]")
    if state["candidate_answer"] is not None and not isinstance(
        state["candidate_answer"], str
    ):
        raise SolvingStateValidationError("candidate_answer must be str | None")
    if state["solve_status"] not in SOLVE_STATUSES:
        raise SolvingStateValidationError("solve_status must be solving or ready_for_final")


def canonical_solving_state(state: Mapping[str, Any] | None) -> dict[str, Any]:
    raw = dict(state or {}) if isinstance(state, Mapping) else {}
    extra = sorted(set(raw) - set(SOLVING_STATE_FIELDS))
    if extra:
        raise SolvingStateValidationError(f"extra solving_state fields: {extra}")
    merged = default_solving_state()
    for key in SOLVING_STATE_FIELDS:
        if key in raw:
            merged[key] = deepcopy(raw[key])
    merged["next_action"] = _canonical_next_action(merged["next_action"])
    validate_solving_state(merged)
    return merged


def add_verified_result(
    state: Mapping[str, Any],
    *,
    statement: str,
    kind: str,
    source_round: int,
    depends_on: list[str] | None = None,
) -> dict[str, Any]:
    updated = canonical_solving_state(state)
    normalized_statement = _clean(statement)
    normalized_kind = _clean(kind).lower()
    if not normalized_statement:
        raise SolvingStateValidationError("verified result statement is required")
    if normalized_kind not in VERIFIED_KINDS:
        raise SolvingStateValidationError(f"invalid verified result kind: {kind}")
    deps = list(depends_on or [])
    existing = {item["id"] for item in updated["verified_results"]}
    if any(dep not in existing for dep in deps):
        raise SolvingStateValidationError("verified depends_on must reference existing V ids")
    updated["verified_results"].append(
        {
            "id": _next_id("V", updated["verified_results"]),
            "statement": normalized_statement,
            "kind": normalized_kind,
            "source_round": int(source_round or 0),
            "depends_on": deps,
        }
    )
    validate_solving_state(updated)
    return updated


def remove_verified_result(state: Mapping[str, Any], result_id: str) -> dict[str, Any]:
    updated = canonical_solving_state(state)
    target = _clean(result_id)
    if not target:
        return updated
    removed = {target}
    changed = True
    while changed:
        changed = False
        for item in list(updated["verified_results"]):
            deps = item.get("depends_on", [])
            if item["id"] not in removed and any(dep in removed for dep in deps):
                removed.add(item["id"])
                changed = True
    updated["verified_results"] = [
        item for item in updated["verified_results"] if item["id"] not in removed
    ]
    validate_solving_state(updated)
    return updated


def apply_state_transition(
    previous: Mapping[str, Any] | None,
    delta: Mapping[str, Any] | None,
    *,
    round_number: int,
    evidence_text: str = "",
    coverage_report: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    del evidence_text
    state = canonical_solving_state(previous)
    incoming = dict(delta or {}) if isinstance(delta, Mapping) else {}
    _merge_progress_fields(state, incoming, round_number=round_number)
    _merge_control_fields(state, incoming)
    _apply_coverage_fields(state, coverage_report)
    validate_solving_state(state)
    return state


def merge_solving_state(
    previous: Mapping[str, Any] | None,
    delta: Mapping[str, Any] | None,
    *,
    round_number: int,
    evidence_text: str = "",
    coverage_report: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    return apply_state_transition(
        previous,
        delta,
        round_number=round_number,
        evidence_text=evidence_text,
        coverage_report=coverage_report,
    )


class SolvingStateMaintainer:
    """Two-phase solving-state maintenance.

    Phase A ``prepare_progress_and_draft``:
        Progress extracts what changed mathematically while SolutionDraftAgent
        rewrites the current mathematical narrative in parallel. It never plans
        the next action.

    Reasoning produces mathematics.
    Progress extracts active mathematical state.
    SolutionDraft rewrites the continuous mathematical narrative.
    Coverage checks completeness.
    Strategy decides the next action.

    Coverage is skipped after the initial exploration. next_action dispatches
    either Reasoner or compute_agent.
    """

    def __init__(self, client: Any, config: Any) -> None:
        self.client = client
        self.config = config

    def prepare_progress_and_draft(
        self,
        *,
        problem: Any,
        previous_state: Mapping[str, Any] | None,
        reasoning: Any,
        round_number: int,
        generation_report: Mapping[str, Any] | None = None,
        remaining_budget: Mapping[str, Any] | None = None,
        previous_solution_draft: str = "",
        run_progress: bool = True,
    ) -> tuple[dict[str, Any], str, float, str, dict[str, Any]]:
        """Run the requested Progress/Draft work; never Strategy."""

        started = time.perf_counter()
        try:
            canonical_previous = canonical_solving_state(previous_state)
        except SolvingStateValidationError as exc:
            return {}, str(previous_solution_draft or ""), round(time.perf_counter() - started, 3), str(exc), {}

        budget = remaining_budget if isinstance(remaining_budget, Mapping) else {}
        update_solution_draft = bool(budget.get("update_solution_draft", True))
        remaining_seconds = float(budget.get("remaining_seconds") or 0.0)
        action_budget_seconds = float(
            budget.get("state_update_timeout_seconds")
            or remaining_seconds
            or getattr(self.config, "api_timeout_seconds", 200.0)
        )
        internal_deadline = (
            time.monotonic() + action_budget_seconds
            if action_budget_seconds > 0.0
            else None
        )
        configured_deadline = budget.get("deadline_at")
        if isinstance(configured_deadline, (int, float)) and float(configured_deadline) > 0:
            internal_deadline = (
                min(internal_deadline, float(configured_deadline))
                if internal_deadline is not None
                else float(configured_deadline)
            )

        def out_of_time() -> bool:
            return internal_deadline is not None and time.monotonic() >= internal_deadline

        from .progress_agent import ProgressAgent
        from .solution_draft_agent import SolutionDraftAgent

        generation = generation_report or {}
        progress = None
        draft = None
        progress_delta: dict[str, Any] = {}
        resolved_draft = str(previous_solution_draft or "")
        try:
            progress_packet = {
                "problem": problem,
                "previous_solving_state": canonical_previous,
                "latest_reasoning": reasoning,
                "generation_report": generation,
                "coverage_report": {},
            }
            draft_packet = {
                "problem": problem,
                "previous_solution_draft": resolved_draft,
                "latest_reasoning": reasoning,
            }

            def run_progress_agent() -> dict[str, Any]:
                if out_of_time():
                    return {"error": "state_update_deadline"}
                set_guard = getattr(self.client, "set_runtime_guard", None)
                clear_guard = getattr(self.client, "clear_runtime_guard", None)
                if callable(set_guard):
                    set_guard(None, internal_deadline)
                try:
                    return ProgressAgent(self.client, self.config).run(
                        {"case_id": "runtime", "gold": {}},
                        progress_packet,
                        live=True,
                        max_tokens=int(getattr(self.config, "solving_state_max_tokens", 2048)),
                        temperature=float(getattr(self.config, "solving_state_temperature", 0.1)),
                        thinking_mode=bool(getattr(self.config, "solving_state_thinking_mode", False)),
                    )
                finally:
                    if callable(clear_guard):
                        clear_guard()

            def run_draft_agent() -> dict[str, Any]:
                if out_of_time():
                    return {"error": "state_update_deadline"}
                set_guard = getattr(self.client, "set_runtime_guard", None)
                clear_guard = getattr(self.client, "clear_runtime_guard", None)
                if callable(set_guard):
                    set_guard(None, internal_deadline)
                try:
                    return SolutionDraftAgent(self.client, self.config).run(
                        {"case_id": "runtime", "gold": {}},
                        draft_packet,
                        live=True,
                        max_tokens=int(getattr(self.config, "solution_draft_max_tokens", 2048)),
                        temperature=float(getattr(self.config, "solution_draft_temperature", 0.1)),
                        thinking_mode=bool(getattr(self.config, "solution_draft_thinking_mode", False)),
                    )
                finally:
                    if callable(clear_guard):
                        clear_guard()

            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = {}
                if run_progress:
                    futures[executor.submit(run_progress_agent)] = "progress"
                if update_solution_draft:
                    futures[executor.submit(run_draft_agent)] = "solution_draft"
                for future in as_completed(futures):
                    name = futures[future]
                    try:
                        if name == "progress":
                            progress = future.result()
                        else:
                            draft = future.result()
                    except Exception as exc:  # noqa: BLE001
                        error = f"{type(exc).__name__}: {exc}"
                        if name == "progress":
                            progress = {"error": error}
                        else:
                            draft = {"error": error}

            progress_error = ""
            if run_progress:
                progress_error = (
                    str(progress.get("error") or "")
                    if isinstance(progress, Mapping)
                    else "progress_agent_failed"
                )
            if run_progress and progress_error:
                return (
                    {},
                    resolved_draft,
                    round(time.perf_counter() - started, 3),
                    progress_error,
                    {"progress": progress, "solution_draft": draft},
                )

            progress_delta = (
                dict(progress.get("parsed_delta", {}) or {})
                if run_progress and isinstance(progress, Mapping)
                else {}
            )
            prepared_state = dict(canonical_previous)
            if run_progress:
                _merge_progress_fields(
                    prepared_state,
                    progress_delta,
                    round_number=round_number,
                )

            candidate_draft = resolved_draft
            if isinstance(draft, Mapping) and not draft.get("error"):
                candidate_draft = str(draft.get("solution_draft") or resolved_draft)
                resolved_draft = candidate_draft

            validation: dict[str, Any] = {}
            if out_of_time():
                return (
                    {},
                    str(previous_solution_draft or ""),
                    round(time.perf_counter() - started, 3),
                    "state_update_deadline",
                    {"progress": progress, "solution_draft": draft},
                )
            if (
                update_solution_draft
                and resolved_draft.strip()
                and self.client is not None
                and self.config is not None
                and isinstance(draft, Mapping)
                and not draft.get("error")
            ):
                from .solution_draft_agent import run_solution_draft_validation

                try:
                    validation = run_solution_draft_validation(
                        {"case_id": "runtime", "gold": {}},
                        {
                            "problem": problem,
                            "latest_reasoning": reasoning,
                            "solution_draft": candidate_draft,
                        },
                        client=self.client,
                        live=True,
                        max_tokens=int(
                            getattr(self.config, "solution_draft_validator_max_tokens", 1536)
                        ),
                        temperature=float(
                            getattr(self.config, "solution_draft_validator_temperature", 0.1)
                        ),
                        thinking_mode=bool(
                            getattr(self.config, "solution_draft_validator_thinking_mode", False)
                        ),
                    )
                except Exception as exc:  # noqa: BLE001
                    validation = {
                        "status": "unresolved",
                        "reason": f"鑽夌楠岃瘉鍣ㄨ皟鐢ㄥけ璐ワ細{type(exc).__name__}: {exc}",
                        "unsupported_claims": "NONE",
                    }
                if validation.get("status") == "pass":
                    resolved_draft = candidate_draft
                    validation["accepted"] = True
                elif validation.get("status") == "revise":
                    if out_of_time():
                        return (
                            {},
                            str(previous_solution_draft or ""),
                            round(time.perf_counter() - started, 3),
                            "state_update_deadline",
                            {"progress": progress, "solution_draft": draft},
                        )
                    feedback = "\n".join(
                        text
                        for text in (
                            str(validation.get("reason") or "").strip(),
                            str(validation.get("unsupported_claims") or "").strip(),
                        )
                        if text and text.upper() != "NONE"
                    )
                    from .solution_draft_agent import SolutionDraftAgent

                    repaired = SolutionDraftAgent(self.client, self.config).run(
                        {"case_id": "runtime", "gold": {}},
                        {
                            "problem": problem,
                            "previous_solution_draft": resolved_draft,
                            "latest_reasoning": reasoning,
                            "verification_feedback": feedback,
                        },
                        live=True,
                        max_tokens=int(
                            getattr(self.config, "solution_draft_max_tokens", 2048)
                        ),
                        temperature=float(
                            getattr(self.config, "solution_draft_temperature", 0.1)
                        ),
                        thinking_mode=bool(
                            getattr(self.config, "solution_draft_thinking_mode", False)
                        ),
                    )
                    if not repaired.get("parse_error") and str(
                        repaired.get("solution_draft") or ""
                    ).strip():
                        resolved_draft = str(repaired["solution_draft"]).strip()
                        validation["revised"] = True
                        validation["accepted"] = True
                        validation["repair_response"] = repaired
                    else:
                        resolved_draft = str(previous_solution_draft or "")
                        validation["revised"] = False
                        validation["accepted"] = False
                else:
                    resolved_draft = str(previous_solution_draft or "")
                    validation["revised"] = False
                    validation["accepted"] = False

            if internal_deadline is not None and time.monotonic() >= internal_deadline:
                return (
                    prepared_state,
                    resolved_draft,
                    round(time.perf_counter() - started, 3),
                    "state_update_deadline",
                    {
                        "progress": progress,
                        "solution_draft": draft,
                        "solution_draft_validation": validation,
                    },
                )
        except Exception as exc:  # noqa: BLE001
            return (
                {},
                resolved_draft,
                round(time.perf_counter() - started, 3),
                f"{type(exc).__name__}: {exc}",
                {},
            )

        validate_solving_state(prepared_state)
        raw = {
            "progress": progress,
            "solution_draft": draft,
            "prepared_state": prepared_state,
            "progress_delta": progress_delta,
            "resolved_solution_draft": resolved_draft,
            "canonical_state": prepared_state,
            "solution_draft_validation": validation,
            "solution_draft_updated": update_solution_draft,
        }
        return (
            prepared_state,
            resolved_draft,
            round(time.perf_counter() - started, 3),
            "",
            raw,
        )

def _merge_progress_fields(
    state: dict[str, Any],
    delta: Mapping[str, Any],
    *,
    round_number: int,
) -> None:
    if "working_results" in delta:
        state["working_results"] = _canonical_working_results(
            delta.get("working_results"),
            previous=state["working_results"],
            round_number=round_number,
        )
    candidate = _clean(delta.get("candidate_answer"))
    state["candidate_answer"] = candidate or None


def _merge_control_fields(state: dict[str, Any], delta: Mapping[str, Any]) -> None:
    if "strategy" in delta:
        state["strategy"] = _canonical_strategy(delta.get("strategy"))
    if "strategy_history" in delta:
        incoming = _canonical_strategy_history(delta.get("strategy_history"))
        existing = _canonical_strategy_history(state.get("strategy_history", []))
        merged: list[dict[str, str]] = []
        seen: set[tuple[str, str]] = set()
        for item in existing + incoming:
            key = (
                _key(item.get("statement")),
                _key(item.get("failure_reason")),
            )
            if key in seen:
                continue
            seen.add(key)
            merged.append(item)
        state["strategy_history"] = merged
    if "next_action" in delta:
        state["next_action"] = _canonical_next_action(delta.get("next_action"))


def _apply_coverage_fields(
    state: dict[str, Any],
    coverage_report: Mapping[str, Any] | None,
) -> None:
    if not isinstance(coverage_report, Mapping):
        return
    if _coverage_is_sufficient(coverage_report):
        state["coverage_gap"] = []
        state["solve_status"] = "ready_for_final"
        state["strategy"] = None
        state["next_action"] = None
        return
    state["coverage_gap"] = _coverage_gap(coverage_report)
    state["solve_status"] = "solving"


def _canonical_strategy(value: Any) -> dict[str, str] | None:
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise SolvingStateValidationError("strategy must be dict | None")
    statement = _clean(value.get("statement"))
    if not statement:
        return None
    strategy = {"statement": statement}
    _validate_strategy(strategy)
    return strategy


def _canonical_next_action(value: Any) -> dict[str, str] | None:
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise SolvingStateValidationError("next_action must be dict | None")
    extra = sorted(set(value) - {"statement", "done_when", "why"})
    if extra:
        raise SolvingStateValidationError(f"extra next_action fields: {extra}")
    statement = _clean(value.get("statement"))
    done_when = _clean(value.get("done_when"))
    why = _clean(value.get("why"))
    if not statement and not done_when and not why:
        return None
    action = {
        "statement": statement,
        "done_when": done_when,
        "why": why,
    }
    _validate_next_action(action)
    return action


def _canonical_strategy_history(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        raise SolvingStateValidationError("strategy_history must be list")
    result: list[dict[str, str]] = []
    for item in value:
        if not isinstance(item, Mapping):
            raise SolvingStateValidationError("strategy_history items must be dict")
        statement = _clean(item.get("statement"))
        failure_reason = _clean(item.get("failure_reason"))
        if not statement and not failure_reason:
            continue
        result.append({"statement": statement, "failure_reason": failure_reason})
    _validate_strategy_history(result)
    return result


def _canonical_working_results(
    value: Any,
    *,
    previous: list[dict[str, Any]],
    round_number: int,
) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise SolvingStateValidationError("working_results must be list")
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    previous_by_statement = {
        _key(item.get("statement")): item
        for item in previous
        if isinstance(item, Mapping)
    }
    for item in value:
        if not isinstance(item, Mapping):
            raise SolvingStateValidationError("working_results items must be dict")
        statement = _clean(item.get("statement"))
        if not statement:
            continue
        key = _key(statement)
        if key in seen:
            continue
        seen.add(key)
        existing = previous_by_statement.get(key)
        source = _clean(item.get("source")).lower()
        if not source and isinstance(existing, Mapping):
            source = _clean(existing.get("source")).lower()
        if not source:
            source = "reason"
        source_round = item.get("source_round")
        if source_round in (None, "") and isinstance(existing, Mapping):
            source_round = existing.get("source_round")
        result.append(
            {
                "id": str(existing.get("id")) if isinstance(existing, Mapping) else "",
                "statement": statement,
                "source": source,
                "source_round": int(source_round or round_number or 0),
            }
        )
    for item in result:
        if not item["id"]:
            item["id"] = _next_id("W", result)
    _validate_working_results(result)
    return result


def _validate_strategy(value: Any) -> None:
    if value is None:
        return
    if not isinstance(value, Mapping):
        raise SolvingStateValidationError("strategy must be dict | None")
    if set(value) != {"statement"}:
        raise SolvingStateValidationError("strategy must contain statement only")
    if not isinstance(value["statement"], str) or not value["statement"].strip():
        raise SolvingStateValidationError("strategy.statement is required")


def _validate_next_action(value: Any) -> None:
    if value is None:
        return
    if not isinstance(value, Mapping):
        raise SolvingStateValidationError("next_action must be dict | None")
    if set(value) != {"statement", "done_when", "why"}:
        raise SolvingStateValidationError(
            "next_action must contain statement, done_when, why only"
        )
    if not isinstance(value["why"], str) or not value["why"].strip():
        raise SolvingStateValidationError("next_action.why is required")
    if not isinstance(value["statement"], str) or not value["statement"].strip():
        raise SolvingStateValidationError("next_action.statement is required")
    if not isinstance(value["done_when"], str) or not value["done_when"].strip():
        raise SolvingStateValidationError("next_action.done_when is required")


def _validate_strategy_history(value: Any) -> None:
    if not isinstance(value, list):
        raise SolvingStateValidationError("strategy_history must be list")
    for item in value:
        if not isinstance(item, Mapping):
            raise SolvingStateValidationError("strategy_history item must be dict")
        if set(item) != {"statement", "failure_reason"}:
            raise SolvingStateValidationError(
                "strategy_history item must contain statement and failure_reason only"
            )
        if not isinstance(item["statement"], str) or not isinstance(
            item["failure_reason"], str
        ):
            raise SolvingStateValidationError("strategy_history values must be str")


def _validate_working_results(value: Any) -> None:
    if not isinstance(value, list):
        raise SolvingStateValidationError("working_results must be list")
    ids: set[str] = set()
    for item in value:
        if not isinstance(item, Mapping):
            raise SolvingStateValidationError("working_results item must be dict")
        if set(item) != {"id", "statement", "source", "source_round"}:
            raise SolvingStateValidationError(
                "working_results item must contain id, statement, source, source_round only"
            )
        if not re.fullmatch(r"W\d{3}", str(item["id"])):
            raise SolvingStateValidationError("working_results ids must use W###")
        if item["id"] in ids:
            raise SolvingStateValidationError("duplicate working_results id")
        ids.add(str(item["id"]))
        if not isinstance(item["statement"], str) or not item["statement"].strip():
            raise SolvingStateValidationError("working_results.statement is required")
        if item["source"] not in WORKING_SOURCES:
            raise SolvingStateValidationError("working_results.source must be reason or compute")
        if not isinstance(item["source_round"], int):
            raise SolvingStateValidationError("working_results.source_round must be int")


def _validate_verified_results(value: Any) -> None:
    if not isinstance(value, list):
        raise SolvingStateValidationError("verified_results must be list")
    ids: set[str] = set()
    for item in value:
        if not isinstance(item, Mapping):
            raise SolvingStateValidationError("verified_results item must be dict")
        if set(item) != {"id", "statement", "kind", "source_round", "depends_on"}:
            raise SolvingStateValidationError(
                "verified_results item must contain id, statement, kind, source_round, depends_on only"
            )
        if not re.fullmatch(r"V\d{3}", str(item["id"])):
            raise SolvingStateValidationError("verified_results ids must use V###")
        if item["id"] in ids:
            raise SolvingStateValidationError("duplicate verified_results id")
        ids.add(str(item["id"]))
        if not isinstance(item["statement"], str) or not item["statement"].strip():
            raise SolvingStateValidationError("verified_results.statement is required")
        if item["kind"] not in VERIFIED_KINDS:
            raise SolvingStateValidationError("invalid verified_results.kind")
        if not isinstance(item["source_round"], int):
            raise SolvingStateValidationError("verified_results.source_round must be int")
        if not isinstance(item["depends_on"], list) or not all(
            isinstance(dep, str) and re.fullmatch(r"V\d{3}", dep)
            for dep in item["depends_on"]
        ):
            raise SolvingStateValidationError("verified_results.depends_on must use V ids")
    missing = {
        dep
        for item in value
        for dep in item["depends_on"]
        if dep not in ids
    }
    if missing:
        raise SolvingStateValidationError(f"verified dependency missing: {sorted(missing)}")


def _coverage_is_sufficient(report: Mapping[str, Any] | None) -> bool:
    if not isinstance(report, Mapping):
        return False
    status = _clean(report.get("coverage_status") or report.get("status")).lower()
    return status in {"sufficient", "complete"}


def _coverage_gap(report: Mapping[str, Any]) -> list[str]:
    fields = (
        report.get("missing_obligation"),
        report.get("missing"),
        report.get("repair_task"),
        report.get("reason"),
    )
    gap: list[str] = []
    for value in fields:
        text = _clean(value)
        if text and text.upper() != "NONE" and text not in gap:
            gap.append(text)
    return gap


def _next_id(prefix: str, items: list[Mapping[str, Any]]) -> str:
    nums = [
        int(match.group(1))
        for item in items
        if isinstance(item, Mapping)
        for match in [re.fullmatch(rf"{prefix}(\d{{3}})", str(item.get("id", "")))]
        if match
    ]
    return f"{prefix}{max(nums or [0]) + 1:03d}"


def _clean(value: Any) -> str:
    text = str(value or "").strip()
    return "" if text.upper() in {"NONE", "NULL", "N/A"} else text


def _key(value: Any) -> str:
    return " ".join(str(value or "").split()).casefold()


__all__ = [
    "SOLVING_STATE_FIELDS",
    "SolvingStateMaintainer",
    "SolvingStateValidationError",
    "add_verified_result",
    "apply_state_transition",
    "canonical_solving_state",
    "default_solving_state",
    "merge_solving_state",
    "remove_verified_result",
    "validate_solving_state",
]
