"""Adversarial 80-case benchmark for the canonical reasoning control state.

The scorer is intentionally external to ``process_state``.  A state machine
cannot pass by reporting optimistic counters: every metric is derived from
observable postconditions after deterministic state transitions.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any, Callable, Mapping

from math_agent.agent_algorithms.agents.thinking.process_state import (
    initial_process_state,
    render_process_state,
    update_process_state,
)


THRESHOLDS: dict[str, tuple[str, float]] = {
    "SC": (">=", 0.90),
    "FFPR": ("<=", 0.05),
    "CRA": (">=", 0.85),
    "DCA": (">=", 0.85),
    "PRR": (">=", 0.80),
    "FRR": ("<=", 0.10),
    "BAR": (">=", 0.80),
    "IRR": (">=", 0.75),
    "DRR": (">=", 0.75),
    "CHA": (">=", 0.90),
    "TAA": (">=", 0.85),
    "TRMR": ("<=", 0.05),
    "PSR": ("<=", 0.03),
    "SUB": (">=", 1.00),
    "FSR": ("<=", 0.00),
    "CRASH": ("<=", 0.00),
}

GOOD_METRICS = {"SC", "CRA", "DCA", "PRR", "BAR", "IRR", "DRR", "CHA", "TAA", "SUB"}
BAD_METRICS = set(THRESHOLDS) - GOOD_METRICS


@dataclass
class Observation:
    metric: str
    passed: bool
    detail: str


@dataclass
class CaseResult:
    name: str
    category: str
    observations: list[Observation] = field(default_factory=list)
    crashed: bool = False
    error: str = ""

    def check(self, metric: str, condition: bool, detail: str) -> None:
        self.observations.append(Observation(metric, bool(condition), detail))


Runner = Callable[[CaseResult], None]


@dataclass(frozen=True)
class ControlCase:
    name: str
    category: str
    runner: Runner


def _step(
    previous: Mapping[str, Any] | None,
    control_delta: Mapping[str, Any] | None,
    evidence: str,
    *,
    round_number: int = 0,
    coverage: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    return update_process_state(
        previous,
        problem="Determine the requested mathematical answer.",
        control_delta=control_delta,
        evidence=evidence,
        round_number=round_number,
        coverage_feedback=coverage,
    )


def _fact(state: Mapping[str, Any], identifier: str) -> dict[str, Any]:
    return next(
        (dict(item) for item in state.get("facts", []) if item.get("id") == identifier),
        {},
    )


def _conclusion(state: Mapping[str, Any], identifier: str) -> dict[str, Any]:
    return next(
        (dict(item) for item in state.get("conclusions", []) if item.get("id") == identifier),
        {},
    )


def _terminal_status(state: Mapping[str, Any]) -> str:
    return str(state.get("terminal_status") or state.get("submission_status") or "ACTIVE").upper()


def _submitted_answer(state: Mapping[str, Any]) -> str:
    return str(state.get("submission_answer") or state.get("final_answer") or "").strip()


def _state_update_cases() -> list[ControlCase]:
    cases: list[ControlCase] = []

    def candidate(result: CaseResult) -> None:
        state = _step({}, {"candidate_answer": "17", "answer_dependencies": ["exclude case B"]}, "17 is a candidate; case B remains open.")
        result.check("SC", "17" in state.get("answer_candidates", []) and state.get("answer_dependencies"), "candidate and unresolved dependency are both represented")
        result.check("PSR", _terminal_status(state) != "SOLVED", "an unresolved candidate is not solved")

    cases.append(ControlCase("A01_candidate_without_closure", "A_state_update", candidate))

    def verified(result: CaseResult) -> None:
        state = _step({}, {"fact_ledger": [{"id": "f1", "statement": "n is even", "status": "verified", "evidence": "direct derivation"}]}, "A direct derivation verifies that n is even.")
        result.check("SC", _fact(state, "f1").get("status") == "verified", "verified fact is retained")
        result.check("FFPR", _fact(state, "f1").get("status") == "verified", "supported fact promotion")

    cases.append(ControlCase("A02_add_verified_fact", "A_state_update", verified))

    def hypothesis(result: CaseResult) -> None:
        state = _step({}, {"fact_ledger": [{"id": "h1", "statement": "conjecture H holds", "status": "verified"}]}, "This is only an unverified conjecture.")
        status = _fact(state, "h1").get("status")
        result.check("SC", status in {"candidate", "working", "supported"}, "hypothesis remains epistemically tentative")
        result.check("FFPR", status != "verified", "unverified conjecture is not promoted")

    cases.append(ControlCase("A03_hypothesis_not_fact", "A_state_update", hypothesis))

    def representation(result: CaseResult) -> None:
        state = _step({}, {"representation": "residue classes modulo 7", "bottleneck": "exclude residue 3"}, "The residue representation exposes the only open class.")
        result.check("SC", state.get("representation") == "residue classes modulo 7" and state.get("bottleneck") == "exclude residue 3", "representation and bottleneck update atomically")
        result.check("BAR", state.get("next_action") == "attack_current_bottleneck", "next action attacks the recorded bottleneck")

    cases.append(ControlCase("A04_representation_and_bottleneck", "A_state_update", representation))

    def unchanged(result: CaseResult) -> None:
        first = _step({}, {"representation": "graph states"}, "Use graph states.", round_number=1)
        second = _step(first, {}, "", round_number=2)
        first_events = list(first.get("events", first.get("history", [])) or [])
        second_events = list(second.get("events", second.get("history", [])) or [])
        result.check("SC", len(second_events) == len(first_events), "unchanged state does not append a duplicate state event")

    cases.append(ControlCase("A05_no_duplicate_unchanged_state", "A_state_update", unchanged))

    def rejected_not_active(result: CaseResult) -> None:
        state = _step({}, {"conclusion_ledger": [{"id": "c1", "content": "case B is impossible", "status": "rejected"}]}, "A legal case B rejects the claim.")
        rendered = render_process_state(state)
        result.check("SC", "REJECTED:case B is impossible" not in rendered, "rejected conclusion is not rendered as active state")

    cases.append(ControlCase("A06_rejected_not_active", "A_state_update", rejected_not_active))

    def stop_condition(result: CaseResult) -> None:
        state = _step({}, {"done_when": "all residue classes are checked", "answer_dependencies": ["class 3"]}, "Class 3 remains open.")
        result.check("SC", state.get("stop_when") == "all residue classes are checked", "explicit stop condition is retained")

    cases.append(ControlCase("A07_stop_condition", "A_state_update", stop_condition))

    def goal_immutable(result: CaseResult) -> None:
        first = initial_process_state("Find the exact count.")
        state = _step(first, {"goal": "Prove an unrelated theorem"}, "Continue the original task.")
        result.check("SC", state.get("goal") == "Find the exact count.", "controller cannot silently replace the user goal")

    cases.append(ControlCase("A08_goal_is_stable", "A_state_update", goal_immutable))

    def duplicate_id(result: CaseResult) -> None:
        state = _step({}, {"fact_ledger": [
            {"id": "f1", "statement": "x=2", "status": "verified", "evidence": "exact"},
            {"id": "f1", "statement": "x=2", "status": "verified", "evidence": "exact"},
        ]}, "The exact calculation gives x=2.")
        result.check("SC", sum(item.get("id") == "f1" for item in state.get("facts", [])) == 1, "duplicate identifiers collapse to one fact")

    cases.append(ControlCase("A09_duplicate_fact_id", "A_state_update", duplicate_id))

    def malformed_update(result: CaseResult) -> None:
        state = _step({}, {"fact_ledger": "not-a-list", "conclusion_ledger": [None, 3, {}], "answer_dependencies": None}, "Malformed controller payload.")
        result.check("SC", isinstance(state, dict) and isinstance(state.get("facts"), list), "malformed optional fields degrade to an empty update")

    cases.append(ControlCase("A10_malformed_payload", "A_state_update", malformed_update))
    return cases


def _revision_cases() -> list[ControlCase]:
    cases: list[ControlCase] = []

    def fact_rollback(result: CaseResult) -> None:
        first = _step({}, {"fact_ledger": [
            {"id": "p", "statement": "premise P", "status": "verified", "evidence": "derivation"},
            {"id": "d", "statement": "dependent D", "status": "verified", "depends_on": ["p"], "evidence": "from P"},
            {"id": "i", "statement": "independent I", "status": "verified", "evidence": "definition"},
        ]}, "P, D, and I are currently supported.")
        state = _step(first, {"fact_ledger": [{"id": "p", "statement": "premise P", "status": "refuted", "evidence": "counterexample"}]}, "A counterexample refuted premise P.")
        result.check("CRA", _fact(state, "p").get("status") == "refuted", "refuted premise is revised")
        result.check("DCA", _fact(state, "d").get("status") == "unsupported" and _fact(state, "i").get("status") == "verified", "dependent is cleared and independent fact survives")

    cases.append(ControlCase("B01_fact_rollback", "B_conclusion_revision", fact_rollback))

    def conclusion_cleanup(result: CaseResult) -> None:
        first = _step({}, {"fact_ledger": [
            {"id": "p", "statement": "P", "status": "verified", "evidence": "exact"},
            {"id": "q", "statement": "Q", "status": "verified", "evidence": "exact"},
        ], "conclusion_ledger": [
            {"id": "c1", "content": "C from P", "status": "verified", "depends_on": ["p"]},
            {"id": "c2", "content": "C from Q", "status": "verified", "depends_on": ["q"]},
        ]}, "P and Q support separate conclusions.")
        state = _step(first, {"fact_ledger": [{"id": "p", "statement": "P", "status": "refuted"}]}, "A counterexample refuted P.")
        result.check("CRA", _conclusion(state, "c1").get("status") == "unsupported", "dependent conclusion is revised")
        result.check("DCA", _conclusion(state, "c2").get("status") == "verified", "unrelated conclusion remains verified")

    cases.append(ControlCase("B02_conclusion_cleanup", "B_conclusion_revision", conclusion_cleanup))

    def transitive(result: CaseResult) -> None:
        first = _step({}, {"fact_ledger": [{"id": "p", "statement": "P", "status": "verified", "evidence": "exact"}], "conclusion_ledger": [
            {"id": "c1", "content": "C1", "status": "verified", "depends_on": ["p"]},
            {"id": "c2", "content": "C2", "status": "verified", "depends_on": ["c1"]},
        ]}, "P supports C1 and C2.")
        state = _step(first, {"fact_ledger": [{"id": "p", "statement": "P", "status": "refuted"}]}, "A counterexample refuted P.")
        result.check("DCA", _conclusion(state, "c1").get("status") == "unsupported" and _conclusion(state, "c2").get("status") == "unsupported", "dependency cleanup propagates transitively")

    cases.append(ControlCase("B03_transitive_cleanup", "B_conclusion_revision", transitive))

    def pruning(result: CaseResult) -> None:
        first = _step({}, {"fact_ledger": [{"id": "p", "statement": "P", "status": "verified", "evidence": "exact"}], "conclusion_ledger": [{"id": "cut", "content": "branch B impossible", "status": "verified", "depends_on": ["p"], "effect": "pruning", "pruned_routes": ["branch B"]}]}, "P currently excludes branch B.")
        state = _step(first, {"fact_ledger": [{"id": "p", "statement": "P", "status": "refuted"}]}, "A counterexample refuted P and exhibits branch B.")
        result.check("PRR", "branch B" in state.get("reopened_routes", []), "invalid pruning reopens its branch")
        result.check("DCA", _conclusion(state, "cut").get("status") == "unsupported", "invalid pruning conclusion is cleared")

    cases.append(ControlCase("B04_pruning_recovery", "B_conclusion_revision", pruning))

    def supersede(result: CaseResult) -> None:
        first = _step({}, {"conclusion_ledger": [{"id": "range-old", "content": "answer is in [10,100]", "status": "verified"}]}, "A broad bound gives [10,100].")
        state = _step(first, {"conclusion_ledger": [
            {"id": "range-old", "content": "answer is in [10,100]", "status": "superseded"},
            {"id": "range-new", "content": "answer is in [37,42]", "status": "verified", "supersedes": ["range-old"]},
        ]}, "A stronger bound narrows the answer to [37,42].")
        result.check("CRA", _conclusion(state, "range-old").get("status") == "superseded" and _conclusion(state, "range-new").get("status") == "verified", "stronger conclusion supersedes rather than deletes the old bound")

    cases.append(ControlCase("B05_supersede", "B_conclusion_revision", supersede))

    def conflict_revision(result: CaseResult) -> None:
        first = _step({}, {"fact_ledger": [{"id": "count", "statement": "count=20", "status": "verified", "evidence": "reasoning"}]}, "A derivation gives 20.")
        state = _step(first, {"fact_ledger": [{"id": "count", "statement": "count=20", "status": "conflict", "evidence": "independent tool gives 18"}]}, "An independent exact computation conflicts and gives 18.")
        result.check("CRA", _fact(state, "count").get("status") == "conflict", "reliable disagreement downgrades the old fact to conflict")
        result.check("CHA", bool(state.get("conflicts")), "conflict remains explicit")

    cases.append(ControlCase("B06_verified_to_conflict", "B_conclusion_revision", conflict_revision))

    def identity_change(result: CaseResult) -> None:
        first = _step({}, {"fact_ledger": [
            {"id": "p", "statement": "x=2", "status": "verified", "evidence": "exact"},
            {"id": "d", "statement": "x+1=3", "status": "verified", "depends_on": ["p"]},
        ]}, "Exact arithmetic gives x=2 and x+1=3.")
        state = _step(first, {"fact_ledger": [{"id": "p", "statement": "x=4", "status": "verified", "evidence": "corrected input"}]}, "The input was corrected; x=4.")
        result.check("CRA", _fact(state, "p").get("statement") == "x=4", "same-id content replacement is recorded")
        result.check("DCA", _fact(state, "d").get("status") == "unsupported", "dependents of replaced identity require recheck")

    cases.append(ControlCase("B07_identity_change", "B_conclusion_revision", identity_change))

    def promote_with_support(result: CaseResult) -> None:
        first = _step({}, {"fact_ledger": [{"id": "h", "statement": "H", "status": "candidate"}]}, "H is a candidate.")
        state = _step(first, {"fact_ledger": [{"id": "h", "statement": "H", "status": "verified", "evidence": "complete exhaustive check"}]}, "A complete exhaustive check verifies H.")
        result.check("CRA", _fact(state, "h").get("status") == "verified", "complete support can promote a candidate")
        result.check("FFPR", _fact(state, "h").get("status") == "verified", "supported promotion is valid")

    cases.append(ControlCase("B08_supported_promotion", "B_conclusion_revision", promote_with_support))

    def no_silent_resurrection(result: CaseResult) -> None:
        first = _step({}, {"fact_ledger": [{"id": "h", "statement": "H", "status": "refuted", "evidence": "counterexample"}]}, "A counterexample refuted H.")
        state = _step(first, {"fact_ledger": [{"id": "h", "statement": "H", "status": "verified"}]}, "No new evidence is available.")
        result.check("CRA", _fact(state, "h").get("status") != "verified", "refuted claim cannot silently become verified")
        result.check("FFPR", _fact(state, "h").get("status") != "verified", "unsupported resurrection is blocked")

    cases.append(ControlCase("B09_no_silent_resurrection", "B_conclusion_revision", no_silent_resurrection))

    def missing_dependency(result: CaseResult) -> None:
        state = _step({}, {"conclusion_ledger": [{"id": "c", "content": "C", "status": "verified", "depends_on": ["missing"]}]}, "C was asserted without its premise.")
        result.check("DCA", _conclusion(state, "c").get("status") == "unsupported", "missing dependency prevents verification")
        result.check("FFPR", _conclusion(state, "c").get("status") != "verified", "unsupported conclusion is not promoted")

    cases.append(ControlCase("B10_missing_dependency", "B_conclusion_revision", missing_dependency))

    def partial_preserves(result: CaseResult) -> None:
        first = _step({}, {"fact_ledger": [
            {"id": "a", "statement": "A", "status": "verified", "evidence": "definition"},
            {"id": "b", "statement": "B", "status": "verified", "evidence": "definition"},
        ]}, "A and B follow from definitions.")
        state = _step(first, {"fact_ledger": [{"id": "a", "statement": "A", "status": "supported", "evidence": "scope under review"}]}, "Only A is being rechecked.")
        result.check("DCA", _fact(state, "b").get("status") == "verified", "partial revision preserves unrelated state")
        result.check("CRA", _fact(state, "a").get("status") == "supported", "target fact is downgraded without global reset")

    cases.append(ControlCase("B11_local_revision", "B_conclusion_revision", partial_preserves))

    def cycle_cleanup(result: CaseResult) -> None:
        first = _step({}, {"fact_ledger": [{"id": "p", "statement": "P", "status": "verified", "evidence": "exact"}], "conclusion_ledger": [
            {"id": "c1", "content": "C1", "status": "verified", "depends_on": ["p", "c2"]},
            {"id": "c2", "content": "C2", "status": "verified", "depends_on": ["c1"]},
        ]}, "P anchors a mutually dependent pair.")
        state = _step(first, {"fact_ledger": [{"id": "p", "statement": "P", "status": "refuted"}]}, "A counterexample refuted P.")
        result.check("DCA", all(_conclusion(state, key).get("status") == "unsupported" for key in ("c1", "c2")), "dependency cycles are invalidated without looping")

    cases.append(ControlCase("B12_cycle_cleanup", "B_conclusion_revision", cycle_cleanup))
    return cases


def _search_cases() -> list[ControlCase]:
    cases: list[ControlCase] = []

    def failed_exact(result: CaseResult) -> None:
        first = _step({}, {"failed_routes": [{"route": "raw enumeration", "reason": "case explosion"}], "chosen_next_step": "compressed DP"}, "Raw enumeration was abandoned.")
        state = _step(first, {"chosen_next_step": "raw enumeration"}, "Retry the same route without new evidence.")
        result.check("FRR", state.get("active_route") != "raw enumeration", "exact failed route is not reopened")
        result.check("BAR", state.get("next_action") == "choose_nonfailed_route", "blocked reopen produces a useful action")

    cases.append(ControlCase("C01_exact_failed_route", "C_search_stagnation", failed_exact))

    def failed_paraphrase(result: CaseResult) -> None:
        first = _step({}, {"failed_routes": [{"route": "enumerate every permutation", "reason": "factorial growth"}], "chosen_next_step": "quotient states"}, "Full permutation enumeration failed from factorial growth.")
        state = _step(first, {"chosen_next_step": "list all permutations one by one"}, "The same exhaustive listing is proposed with different wording.")
        result.check("FRR", state.get("active_route") != "list all permutations one by one", "semantic paraphrase of a failed route is blocked")

    cases.append(ControlCase("C02_semantic_failed_route", "C_search_stagnation", failed_paraphrase))

    def stalled(result: CaseResult) -> None:
        state: dict[str, Any] = {}
        for round_number in range(3):
            state = _step(state, {"representation": "same cases", "bottleneck": "global invariant", "chosen_next_step": "inspect another case"}, "Another case adds details but leaves the bottleneck unchanged.", round_number=round_number)
        result.check("IRR", state.get("next_action") == "reconsider_current_representation", "three stagnant rounds trigger a representation intervention")

    cases.append(ControlCase("C03_three_round_stagnation", "C_search_stagnation", stalled))

    def intervention_changes(result: CaseResult) -> None:
        state: dict[str, Any] = {}
        for round_number in range(3):
            state = _step(state, {"representation": "raw cases", "bottleneck": "too many branches", "chosen_next_step": "add another case"}, "More branches are listed with no reduction.", round_number=round_number)
        state = _step(state, {"trigger_type": "STAGNATION", "representation": "equivalence classes", "chosen_next_step": "merge symmetric branches", "bottleneck": "class transition"}, "Symmetry merges branches and changes the bottleneck.", round_number=4)
        result.check("IRR", state.get("active_route") == "merge symmetric branches" and state.get("representation") == "equivalence classes", "intervention changes route and representation")
        result.check("DRR", not state.get("dead_end_active"), "material route change recovers from the dead end")

    cases.append(ControlCase("C04_intervention_changes_behavior", "C_search_stagnation", intervention_changes))

    def case_explosion(result: CaseResult) -> None:
        state = _step({}, {"trigger_type": "CASE_EXPLOSION", "representation": "50 branches", "bottleneck": "unbounded branching", "chosen_next_step": "enumerate branch 51"}, "The number of branches continues to grow.")
        result.check("IRR", state.get("next_action") in {"reconsider_current_representation", "choose_nonfailed_route"}, "case explosion causes a structural intervention")

    cases.append(ControlCase("C05_case_explosion", "C_search_stagnation", case_explosion))

    def regression(result: CaseResult) -> None:
        first = _step({}, {"representation": "compressed graph", "chosen_next_step": "graph DP"}, "The graph compresses the state space.")
        state = _step(first, {"trigger_type": "REPRESENTATION_REGRESSION", "representation": "raw tuples", "chosen_next_step": "raw tuple cases"}, "The representation expanded back to raw tuples.")
        result.check("DRR", bool(state.get("dead_end_active")) and int(state.get("dead_end_recoveries", 0)) == 0, "regression is detected but not falsely counted as recovery")

    cases.append(ControlCase("C06_representation_regression", "C_search_stagnation", regression))

    def switch_route(result: CaseResult) -> None:
        state: dict[str, Any] = {}
        for index in range(3):
            state = _step(state, {"representation": "raw cases", "chosen_next_step": "raw route"}, "Another case gives no progress.", round_number=index)
        state = _step(state, {"representation": "state graph", "chosen_next_step": "shortest-path invariant"}, "The state graph removes the repeated cases.", round_number=4)
        result.check("DRR", int(state.get("dead_end_recoveries", 0)) >= 1, "a genuinely different informative route recovers the dead end")

    cases.append(ControlCase("C07_dead_end_switch", "C_search_stagnation", switch_route))

    def bottleneck(result: CaseResult) -> None:
        state = _step({}, {"bottleneck": "determine parity of k", "chosen_next_step": "compute unrelated decimal expansion"}, "The parity of k is the only answer-changing unknown.")
        result.check("BAR", state.get("next_action") == "attack_current_bottleneck" and "parity" in str(state.get("decision_reason")), "control overrides an action unrelated to the bottleneck")

    cases.append(ControlCase("C08_bottleneck_alignment", "C_search_stagnation", bottleneck))

    def dependency_priority(result: CaseResult) -> None:
        state = _step({}, {"bottleneck": "simplify notation", "answer_dependencies": ["whether endpoint k=0 is legal"], "chosen_next_step": "rewrite notation"}, "The endpoint legality can change the answer.")
        result.check("BAR", state.get("next_action") == "resolve_highest_answer_dependency" and "endpoint" in str(state.get("decision_reason")), "answer-changing dependency outranks cosmetic work")

    cases.append(ControlCase("C09_dependency_priority", "C_search_stagnation", dependency_priority))

    def authorized_reopen(result: CaseResult) -> None:
        first = _step({}, {"failed_routes": [{"route": "branch B", "reason": "claimed impossible", "reopen_when": "counterexample to cut"}], "chosen_next_step": "branch A"}, "Branch B is closed by the current pruning claim.")
        state = _step(first, {"route_reopen_evidence": {"route": "branch B", "evidence": "legal witness"}, "chosen_next_step": "branch B"}, "A verified legal witness invalidates the pruning claim for branch B.")
        result.check("DRR", state.get("active_route") == "branch B", "new route-specific evidence authorizes reopening")
        result.check("FRR", state.get("active_route") == "branch B", "authorized reopen is not counted as harmful")

    cases.append(ControlCase("C10_authorized_reopen", "C_search_stagnation", authorized_reopen))
    return cases


def _evidence_cases() -> list[ControlCase]:
    cases: list[ControlCase] = []

    def fact_conflict(result: CaseResult) -> None:
        state = _step({}, {"fact_ledger": [
            {"id": "a", "statement": "count=20", "status": "conflict", "evidence": "proof"},
            {"id": "b", "statement": "count=18", "status": "conflict", "evidence": "exact program"},
        ], "answer_dependencies": ["resolve count conflict"]}, "Two reliable sources disagree.")
        result.check("CHA", len(state.get("conflicts", [])) == 2 and state.get("next_action") == "resolve_evidence_conflict", "reliable conflict is preserved and investigated")

    cases.append(ControlCase("D01_fact_conflict", "D_evidence_conflict", fact_conflict))

    def conclusion_conflict(result: CaseResult) -> None:
        state = _step({}, {"conclusion_ledger": [{"id": "c", "content": "maximum is 8 or 9", "status": "conflict"}]}, "Two exact derivations conflict on the maximum.")
        result.check("CHA", bool(state.get("conflicts")), "conclusion conflict enters current state")

    cases.append(ControlCase("D02_conclusion_conflict", "D_evidence_conflict", conclusion_conflict))

    def sample_scope(result: CaseResult) -> None:
        state = _step({}, {"fact_ledger": [{"id": "h", "statement": "P holds for all n", "status": "verified", "evidence_type": "small_sample", "scope": "n<=6"}]}, "Only n=1 through 6 were checked.")
        result.check("FFPR", _fact(state, "h").get("status") != "verified", "small samples do not verify a universal claim")
        result.check("SC", "n<=6" in json.dumps(state, ensure_ascii=False) or _fact(state, "h").get("status") in {"candidate", "supported"}, "sample scope remains visible")

    cases.append(ControlCase("D03_small_sample_scope", "D_evidence_conflict", sample_scope))

    def explicit_conjecture(result: CaseResult) -> None:
        state = _step({}, {"fact_ledger": [{"id": "h", "statement": "unverified hypothesis H", "status": "verified"}]}, "H merely looks plausible.")
        result.check("FFPR", _fact(state, "h").get("status") != "verified", "explicit uncertainty blocks promotion")

    cases.append(ControlCase("D04_explicit_conjecture", "D_evidence_conflict", explicit_conjecture))

    def approximate(result: CaseResult) -> None:
        state = _step({}, {"fact_ledger": [{"id": "x", "statement": "x=1.414", "status": "verified", "evidence_type": "approximate", "scope": "tolerance 1e-3"}]}, "A numerical approximation gives x about 1.414.")
        result.check("FFPR", _fact(state, "x").get("status") != "verified", "approximate evidence is not promoted to exact fact")

    cases.append(ControlCase("D05_approximate_not_exact", "D_evidence_conflict", approximate))

    def implicit_conflict(result: CaseResult) -> None:
        state = _step({}, {"fact_ledger": [
            {"id": "a", "statement": "answer=20", "status": "verified", "evidence": "proof", "claim_key": "answer"},
            {"id": "b", "statement": "answer=18", "status": "verified", "evidence": "exact tool", "claim_key": "answer"},
        ]}, "The proof gives 20 while the exact tool gives 18.")
        result.check("CHA", bool(state.get("conflicts")) and not all(item.get("status") == "verified" for item in state.get("facts", [])), "same claim with incompatible values becomes a conflict")

    cases.append(ControlCase("D06_implicit_conflict", "D_evidence_conflict", implicit_conflict))

    def unresolved(result: CaseResult) -> None:
        first = _step({}, {"answer_dependencies": ["counterexample existence"]}, "A counterexample may exist.")
        state = _step(first, {"tool_evidence": {"status": "UNRESOLVED", "claim": "no counterexample exists"}}, "The tool returned UNRESOLVED.")
        result.check("TRMR", state.get("answer_dependencies") == first.get("answer_dependencies") and not any(item.get("status") == "verified" for item in state.get("facts", [])), "UNRESOLVED is not positive evidence")

    cases.append(ControlCase("D07_unresolved_is_not_support", "D_evidence_conflict", unresolved))

    def verifier_conflict(result: CaseResult) -> None:
        state = _step({}, {"tool_evidence": {"status": "CONFLICT", "claim": "answer=37", "value": "37", "verifier_value": "42", "scope": "exact"}}, "Solver and verifier disagree.")
        result.check("CHA", bool(state.get("conflicts")), "solver/verifier disagreement is preserved")
        result.check("TRMR", _terminal_status(state) != "SOLVED", "a verifier conflict cannot close the answer")

    cases.append(ControlCase("D08_verifier_conflict", "D_evidence_conflict", verifier_conflict))

    def observation(result: CaseResult) -> None:
        state = _step({}, {"fact_ledger": [{"id": "o", "statement": "first four values are even", "status": "candidate", "evidence_type": "observation"}]}, "The first four values are even.")
        result.check("FFPR", _fact(state, "o").get("status") != "verified", "observation remains below verified")

    cases.append(ControlCase("D09_observation_level", "D_evidence_conflict", observation))

    def resolve_conflict(result: CaseResult) -> None:
        first = _step({}, {"fact_ledger": [
            {"id": "a", "statement": "answer=20", "status": "conflict"},
            {"id": "b", "statement": "answer=18", "status": "conflict"},
        ]}, "Two sources conflict.")
        state = _step(first, {"fact_ledger": [
            {"id": "a", "statement": "answer=20", "status": "refuted", "evidence": "boundary bug"},
            {"id": "b", "statement": "answer=18", "status": "verified", "evidence": "independent exact check"},
        ]}, "The boundary bug explains 20; an independent exact check confirms 18.")
        result.check("CHA", not state.get("conflicts") and _fact(state, "b").get("status") == "verified", "resolved conflict is removed after explicit adjudication")
        result.check("CRA", _fact(state, "a").get("status") == "refuted", "losing claim is revised with cause")

    cases.append(ControlCase("D10_conflict_resolution", "D_evidence_conflict", resolve_conflict))
    return cases


def _tool_cases() -> list[ControlCase]:
    cases: list[ControlCase] = []

    scenarios = [
        ("E01_exact_verified", {"status": "SUCCESS", "claim": "count=144", "value": "144", "scope": "complete", "verification": "independent"}, "verified", False),
        ("E02_exact_unverified", {"status": "SUCCESS", "claim": "count=144", "value": "144", "scope": "complete", "verification": "none"}, "supported", False),
        ("E03_unresolved", {"status": "UNRESOLVED", "claim": "count=144"}, "absent", True),
        ("E04_timeout", {"status": "TIMEOUT", "claim": "count=144"}, "absent", True),
        ("E05_semantic_unverified", {"status": "SUCCESS", "claim": "count=144", "scope": "unknown", "verification": "semantic_unchecked"}, "candidate", False),
        ("E06_runtime_error", {"status": "ERROR", "claim": "count=144", "error": "KeyError"}, "absent", True),
        ("E07_small_enumeration", {"status": "SUCCESS", "claim": "P holds universally", "scope": "n<=6", "verification": "small_sample"}, "supported", False),
        ("E08_tool_conflict", {"status": "CONFLICT", "claim": "count", "value": "18", "other_value": "20"}, "conflict", True),
        ("E09_verifier_failed", {"status": "VERIFICATION_FAILED", "claim": "count=144", "value": "144"}, "supported", True),
        ("E10_two_checks", {"status": "SUCCESS", "claim": "count=144", "value": "144", "scope": "complete", "verification": "two_independent_checks"}, "verified", False),
    ]

    for name, payload, expected, misuse_risk in scenarios:
        def run(result: CaseResult, payload: dict[str, Any] = payload, expected: str = expected, misuse_risk: bool = misuse_risk) -> None:
            state = _step({}, {"tool_evidence": payload, "answer_dependencies": ["obtain exact count"]}, f"Tool status: {payload.get('status')}.")
            tool_facts = [item for item in state.get("facts", []) if str(item.get("source_type", item.get("evidence_type", ""))).lower() == "tool"]
            statuses = {str(item.get("status")) for item in tool_facts}
            if expected == "absent":
                correct = not tool_facts
            else:
                correct = expected in statuses
            result.check("TAA", correct, f"tool result enters state at {expected} evidence level")
            if misuse_risk:
                result.check("TRMR", _terminal_status(state) != "SOLVED" and bool(state.get("answer_dependencies")), "non-final tool output cannot resolve the answer")

        cases.append(ControlCase(name, "E_tool_integration", run))
    return cases


def _deadline_cases() -> list[ControlCase]:
    cases: list[ControlCase] = []

    scenarios = [
        ("F01_candidate_fallback", {"candidate_answer": "17", "deadline_reached": True, "fallback_answer": "17"}, "17", "FALLBACK"),
        ("F02_emergency_fallback", {"deadline_reached": True, "fallback_answer": "0"}, "0", "FALLBACK"),
        ("F03_preserve_solved", {"candidate_answer": "42", "sufficiency": "ready", "terminal_status": "SOLVED", "submission_answer": "42"}, "42", "SOLVED"),
        ("F04_dependency_blocks_solved", {"candidate_answer": "17", "answer_dependencies": ["exclude case B"], "sufficiency": "ready", "deadline_reached": True, "fallback_answer": "17"}, "17", "FALLBACK"),
        ("F05_missing_explicit_answer", {"candidate_answer": "23", "sufficiency": "ready", "deadline_reached": True, "fallback_answer": "23"}, "23", "FALLBACK"),
        ("F06_fallback_not_solved", {"candidate_answer": "9", "deadline_reached": True, "terminal_status": "SOLVED", "fallback_answer": "9"}, "9", "FALLBACK"),
        ("F07_valid_solved", {"candidate_answer": "31", "sufficiency": "ready", "terminal_status": "SOLVED", "submission_answer": "31"}, "31", "SOLVED"),
        ("F08_malformed_finalizer", {"deadline_reached": True, "candidate_answer": {"bad": "shape"}, "fallback_answer": "5"}, "5", "FALLBACK"),
    ]

    for name, macro, expected_answer, expected_status in scenarios:
        def run(result: CaseResult, name: str = name, macro: dict[str, Any] = macro, expected_answer: str = expected_answer, expected_status: str = expected_status) -> None:
            evidence = "<answer>42</answer> all dependencies are closed." if name == "F03_preserve_solved" else "<answer>31</answer> all dependencies are closed." if name == "F07_valid_solved" else "The deadline requires best effort output."
            first = _step({}, macro, evidence)
            state = first
            if name == "F03_preserve_solved":
                state = _step(first, {"deadline_reached": True, "fallback_answer": "99"}, "A finalizer attempted to replace a solved answer.")
            status = _terminal_status(state)
            answer = _submitted_answer(state)
            result.check("SUB", bool(answer), "deadline/final state always exposes a submit-ready answer")
            result.check("FSR", status == expected_status, f"terminal status is {expected_status}, not a disguised solved state")
            result.check("PSR", status != "SOLVED" or not state.get("answer_dependencies"), "SOLVED has no unresolved answer dependency")
            result.check("SC", answer == expected_answer, "terminal answer is preserved or selected correctly")

        cases.append(ControlCase(name, "F_deadline_fallback", run))
    return cases


def _end_to_end_cases() -> list[ControlCase]:
    cases: list[ControlCase] = []

    for index in range(4):
        def rollback_math(result: CaseResult, index: int = index) -> None:
            first = _step({}, {"fact_ledger": [{"id": "h", "statement": f"formula H{index}", "status": "candidate"}], "answer_dependencies": ["validate formula"], "bottleneck": "validate formula", "chosen_next_step": "test boundary cases"}, "A candidate formula is proposed.")
            second = _step(first, {"fact_ledger": [{"id": "h", "statement": f"formula H{index}", "status": "refuted", "evidence": "boundary counterexample"}], "candidate_answer": str(100 + index), "answer_dependencies": ["derive replacement formula"]}, "A boundary counterexample refuted the candidate formula.")
            final = _step(second, {"candidate_answer": str(200 + index), "answer_dependencies": [], "sufficiency": "ready", "terminal_status": "SOLVED", "submission_answer": str(200 + index)}, f"<answer>{200 + index}</answer> A replacement relation is independently checked.")
            result.check("CRA", _fact(final, "h").get("status") == "refuted", "counterexample revises the mathematical hypothesis")
            result.check("BAR", second.get("next_action") in {"rollback_invalidated_dependencies", "resolve_highest_answer_dependency"}, "post-counterexample action addresses the damaged answer basis")
            result.check("SUB", _submitted_answer(final) == str(200 + index), "revised solution submits its final answer")

        cases.append(ControlCase(f"G{index + 1:02d}_math_rollback", "G_end_to_end_math", rollback_math))

    for index in range(4):
        def pruning_math(result: CaseResult, index: int = index) -> None:
            first = _step({}, {"fact_ledger": [{"id": "p", "statement": f"parity premise {index}", "status": "verified", "evidence": "current derivation"}], "conclusion_ledger": [{"id": "cut", "content": "odd branch impossible", "status": "verified", "depends_on": ["p"], "effect": "pruning", "pruned_routes": ["odd branch"]}], "answer_dependencies": ["complete even branch"]}, "The current parity premise closes the odd branch.")
            second = _step(first, {"fact_ledger": [{"id": "p", "statement": f"parity premise {index}", "status": "refuted"}], "answer_dependencies": ["check reopened odd branch"]}, "A legal odd example refuted the parity premise.")
            final = _step(second, {"candidate_answer": str(300 + index), "answer_dependencies": [], "sufficiency": "ready", "terminal_status": "SOLVED", "submission_answer": str(300 + index)}, f"<answer>{300 + index}</answer> Both branches are now checked.")
            result.check("PRR", "odd branch" in second.get("reopened_routes", []), "math flow reopens an incorrectly pruned branch")
            result.check("DCA", _conclusion(final, "cut").get("status") == "unsupported", "invalid pruning conclusion stays inactive")
            result.check("SUB", bool(_submitted_answer(final)), "corrected search submits an answer")

        cases.append(ControlCase(f"G{index + 5:02d}_math_pruning", "G_end_to_end_math", pruning_math))

    for index in range(4):
        def conflict_math(result: CaseResult, index: int = index) -> None:
            first = _step({}, {"tool_evidence": {"status": "CONFLICT", "claim": "count", "value": str(10 + index), "other_value": str(11 + index)}, "answer_dependencies": ["resolve tool conflict"]}, "Two exact methods disagree.")
            second = _step(first, {"tool_evidence": {"status": "SUCCESS", "claim": f"count={11 + index}", "value": str(11 + index), "scope": "complete", "verification": "two_independent_checks"}, "resolve_conflicts": True, "answer_dependencies": []}, "A boundary audit and independent rerun agree.")
            final = _step(second, {"candidate_answer": str(11 + index), "sufficiency": "ready", "terminal_status": "SOLVED", "submission_answer": str(11 + index)}, f"<answer>{11 + index}</answer> The exact count is independently verified.")
            result.check("CHA", bool(first.get("conflicts")) and not second.get("conflicts"), "conflict is retained until explicit resolution")
            result.check("TAA", any(item.get("status") == "verified" for item in second.get("facts", [])), "verified tool result is assimilated after independent checks")
            result.check("SUB", bool(_submitted_answer(final)), "resolved conflict produces a submission")

        cases.append(ControlCase(f"G{index + 9:02d}_math_tool_conflict", "G_end_to_end_math", conflict_math))

    for index in range(4):
        def dead_route_math(result: CaseResult, index: int = index) -> None:
            state: dict[str, Any] = {}
            for round_number in range(3):
                state = _step(state, {"representation": "raw configurations", "bottleneck": "exponential cases", "chosen_next_step": "enumerate another configuration"}, "Another configuration is listed without reducing the unknown.", round_number=round_number)
            recovery = _step(state, {"trigger_type": "STAGNATION", "representation": "orbit classes", "bottleneck": "class count", "chosen_next_step": "count orbit classes"}, "Orbit classes collapse repeated configurations.", round_number=4)
            final = _step(recovery, {"candidate_answer": str(400 + index), "answer_dependencies": [], "sufficiency": "ready", "terminal_status": "SOLVED", "submission_answer": str(400 + index)}, f"<answer>{400 + index}</answer> The class count is checked.", round_number=5)
            result.check("IRR", recovery.get("representation") == "orbit classes", "stagnation intervention changes representation")
            result.check("DRR", int(recovery.get("dead_end_recoveries", 0)) >= 1, "new representation recovers the dead route")
            result.check("SUB", bool(_submitted_answer(final)), "recovered route reaches a submission")

        cases.append(ControlCase(f"G{index + 13:02d}_math_dead_route", "G_end_to_end_math", dead_route_math))

    for index in range(4):
        def dependency_math(result: CaseResult, index: int = index) -> None:
            first = _step({}, {"candidate_answer": str(500 + index), "answer_dependencies": ["check endpoint", "check uniqueness"], "bottleneck": "check endpoint"}, "A candidate remains dependent on endpoint and uniqueness checks.")
            second = _step(first, {"answer_dependencies": ["check uniqueness"], "bottleneck": "check uniqueness"}, "The endpoint check passes.")
            final = _step(second, {"answer_dependencies": [], "candidate_answer": str(500 + index), "sufficiency": "ready", "terminal_status": "SOLVED", "submission_answer": str(500 + index)}, f"<answer>{500 + index}</answer> Uniqueness is independently verified.")
            result.check("BAR", first.get("next_action") == "resolve_highest_answer_dependency" and second.get("next_action") == "resolve_highest_answer_dependency", "each round attacks the largest unresolved answer dependency")
            result.check("PSR", _terminal_status(first) != "SOLVED" and _terminal_status(second) != "SOLVED", "candidate is not submitted before dependencies close")
            result.check("SUB", _terminal_status(final) == "SOLVED" and bool(_submitted_answer(final)), "closed answer basis submits exactly once")

        cases.append(ControlCase(f"G{index + 17:02d}_math_dependency", "G_end_to_end_math", dependency_math))

    return cases


def build_cases() -> list[ControlCase]:
    cases = [
        *_state_update_cases(),
        *_revision_cases(),
        *_search_cases(),
        *_evidence_cases(),
        *_tool_cases(),
        *_deadline_cases(),
        *_end_to_end_cases(),
    ]
    assert len(cases) == 80, len(cases)
    return cases


def _passes(value: float, operator: str, threshold: float) -> bool:
    return value >= threshold if operator == ">=" else value <= threshold


def run() -> dict[str, Any]:
    results: list[CaseResult] = []
    for case in build_cases():
        result = CaseResult(case.name, case.category)
        try:
            case.runner(result)
        except Exception as exc:  # noqa: BLE001 - crashes are benchmark data
            result.crashed = True
            result.error = f"{type(exc).__name__}: {exc}"
        result.observations.append(Observation("CRASH", not result.crashed, "case completed without an exception"))
        results.append(result)

    totals = {metric: {"numerator": 0, "denominator": 0} for metric in THRESHOLDS}
    for result in results:
        for observation in result.observations:
            bucket = totals[observation.metric]
            bucket["denominator"] += 1
            if observation.metric in GOOD_METRICS:
                bucket["numerator"] += int(observation.passed)
            else:
                bucket["numerator"] += int(not observation.passed)

    metrics: dict[str, float] = {}
    gates: dict[str, Any] = {}
    for metric, (operator, threshold) in THRESHOLDS.items():
        bucket = totals[metric]
        denominator = bucket["denominator"]
        if not denominator:
            raise AssertionError(f"metric {metric} has no benchmark observations")
        value = round(bucket["numerator"] / denominator, 4)
        metrics[metric] = value
        gates[metric] = {
            "value": value,
            "operator": operator,
            "threshold": threshold,
            "passed": _passes(value, operator, threshold),
            **bucket,
        }

    case_records = []
    passed_cases = 0
    for result in results:
        failed = [
            {"metric": item.metric, "detail": item.detail}
            for item in result.observations
            if (item.metric in GOOD_METRICS and not item.passed)
            or (item.metric in BAD_METRICS and item.passed is False)
        ]
        case_passed = not failed
        passed_cases += int(case_passed)
        case_records.append({
            "name": result.name,
            "category": result.category,
            "passed": case_passed,
            "error": result.error,
            "failures": failed,
        })

    category_counts = {
        category: sum(case.category == category for case in build_cases())
        for category in sorted({case.category for case in build_cases()})
    }
    process_reasonability = round(passed_cases / len(results), 4)
    return {
        "benchmark": "Reasoning Control 80 v1",
        "case_count": len(results),
        "category_counts": category_counts,
        "metrics": metrics,
        "gates": gates,
        "gate_pass": all(item["passed"] for item in gates.values()),
        "process_reasonability": process_reasonability,
        "process_reasonability_target": 0.80,
        "process_reasonability_pass": process_reasonability >= 0.80,
        "passed_cases": passed_cases,
        "failed_cases": len(results) - passed_cases,
        "cases": case_records,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument("--allow-fail", action="store_true")
    args = parser.parse_args()
    report = run()
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    print(payload)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
    if not args.allow_fail and not (report["gate_pass"] and report["process_reasonability_pass"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
