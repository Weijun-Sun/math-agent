"""Controller support for discovery-style local-operation problems.

The deterministic primitives in :mod:`math_agent.discovery` deliberately do
not parse natural language.  This module owns the smaller controller concern:
recognising when the existing staged workflow should use those primitives and
requiring an experiment--conjecture--falsification--proof loop.

Nothing in this module contains a benchmark answer or a problem-specific
transition rule.  Detection is structural and conservative: both a repeated
local operation and an extremal/reachability target must be present.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Any, Dict, Iterable

from math_agent.discovery import ProofObligationSet


DISCOVERY_MODE = "discovery"
DIRECT_MODE = "direct"


@dataclass(frozen=True)
class DiscoveryRoutingDecision:
    """Serializable result of the conservative raw-problem classifier."""

    enabled: bool
    score: int
    reasons: tuple[str, ...]
    operation_family: str = "general_local_update"
    target_family: str = "extremal_or_reachability"
    exact_arithmetic_required: bool = True
    small_parameter_limit: int = 8
    state_budget: int = 100_000
    transition_budget: int = 1_000_000
    minimum_hypotheses: int = 2

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_OPERATION_PATTERNS = (
    r"(?:一次|每次|一步|反复|重复|有限次|任意次)[^。！？\n]{0,36}(?:操作|选择|选取|替换|交换|移动|删去|取出|写下|更新|合并)",
    r"(?:选择|选取)[^。！？\n]{0,90}(?:删去|取出|替换|交换|移动|写下|更新|平均)",
    r"(?:operation|move|step)[^.!?\n]{0,60}(?:repeat|replace|remove|move|swap|write|update|average)",
    r"(?:repeat|repeatedly|each operation|one operation|finite operations|any number of operations)",
    r"choose[^.!?\n]{0,100}(?:replace|remove|move|swap|write|update|average)",
)

_TARGET_PATTERNS = (
    r"(?:最小|最少|最大|最多|至少|至多|可达|能否达到|使得|保证|阈值|第一次|首次)",
    r"(?:求|确定)[^。！？\n]{0,24}(?:正整数|整数)\s*[a-zA-Z]?",
    r"(?:minimum|maximum|least|greatest|at least|at most|reachable|reachability|threshold|guarantee|first .* such that)",
)

_STATE_PATTERNS = (
    r"(?:卡片|棋子|筹码|数值|实数|有理数|整数|状态|配置|序列|集合|图|顶点|边|格子|容器|堆)",
    r"(?:card|token|counter|number|value|state|configuration|sequence|set|graph|vertex|edge|cell|pile)",
)

_PARAMETER_PATTERNS = (
    r"(?:正整数|整数|参数|规模)\s*[a-zA-Z]",
    r"\b(?:n|m|k)\b",
    r"(?:positive integer|integer parameter|size parameter)",
)


def classify_discovery_problem(
    problem: str,
    parsed: Any = None,
) -> DiscoveryRoutingDecision:
    """Classify a raw problem independently of the ordinary subject router.

    The existing discrete taxonomy is intentionally not consulted: previously
    unseen local-operation problems often route to ``general`` even though
    they need discovery rather than direct calculation.
    """

    text = "\n".join(
        item
        for item in (
            str(problem or "").strip(),
            _parsed_text(parsed),
        )
        if item
    )
    operation_hits = _matching_patterns(text, _OPERATION_PATTERNS)
    target_hits = _matching_patterns(text, _TARGET_PATTERNS)
    state_hits = _matching_patterns(text, _STATE_PATTERNS)
    parameter_hits = _matching_patterns(text, _PARAMETER_PATTERNS)

    # Both defining structural signals are mandatory.  State/parameter hits
    # raise confidence but can never turn an ordinary extremum into discovery.
    score = 3 * bool(operation_hits) + 3 * bool(target_hits)
    score += int(bool(state_hits)) + int(bool(parameter_hits))
    enabled = bool(operation_hits and target_hits and (state_hits or parameter_hits))

    reasons: list[str] = []
    if operation_hits:
        reasons.append("repeated_or_local_operation")
    if target_hits:
        reasons.append("extremal_reachability_or_threshold_target")
    if state_hits:
        reasons.append("explicit_discrete_state")
    if parameter_hits:
        reasons.append("size_or_integer_parameter")

    return DiscoveryRoutingDecision(
        enabled=enabled,
        score=score,
        reasons=tuple(reasons),
        operation_family=_operation_family(text),
        target_family=_target_family(text),
    )


def build_discovery_plan_payload(state: dict[str, Any]) -> dict[str, Any]:
    """Return the problem-agnostic seven-stage discovery plan."""

    solve_state = _solve_state(state)
    problem = str(state.get("problem") or solve_state.get("problem") or "").strip()
    profile = solve_state.get("discovery_profile", {}) or {}
    small_limit = int(profile.get("small_parameter_limit", 8) or 8)
    state_budget = int(profile.get("max_states", profile.get("state_budget", 100_000)) or 100_000)
    transition_budget = int(
        profile.get("max_transitions", profile.get("transition_budget", 1_000_000))
        or 1_000_000
    )
    minimum_hypotheses = int(profile.get("minimum_hypotheses", 2) or 2)

    return {
        "global_goal": problem,
        "strategy": {
            "name": "exact_discovery_falsification_and_matching_bounds",
            "confidence": 0.0,
            "fallback_hints": [
                "change the exact state representation or symmetry reduction",
                "replace a rejected formula by an invariant or potential-function candidate",
            ],
            "failure_conditions": [
                "finite experiments are presented as a universal proof",
                "a lower construction or a universal upper bound remains missing",
            ],
        },
        "steps": [
            {
                "id": "step_1",
                "goal": "Formalize the local-operation transition system",
                "input": (
                    "The exact original problem statement: " + problem
                ),
                "dependencies": [],
                "success_criteria": [
                    "State the exact state representation, initial state, legal guard, transition update, objective, parameter domain, and valid symmetries; do not assume the target formula."
                ],
            },
            {
                "id": "step_2",
                "goal": "Run exact bounded small-parameter experiments",
                "input": (
                    "Use the transition model from step_1. Explore parameters through at least "
                    f"{small_limit} when feasible, with at most {state_budget} canonical states and "
                    f"{transition_budget} transitions per run."
                ),
                "dependencies": ["step_1"],
                "success_criteria": [
                    "Return exact integer/rational values, replayable witnesses, symmetry rules, search bounds, and a complete-versus-truncated flag for every tested parameter."
                ],
            },
            {
                "id": "step_3",
                "goal": "Generate multiple falsifiable structural hypotheses",
                "input": (
                    "Use only the formal model from step_1 and the exact table from step_2; generate at least "
                    f"{minimum_hypotheses} distinct candidates, including a sequence/recurrence candidate and an invariant, potential, or extremal-structure candidate."
                ),
                "dependencies": ["step_1", "step_2"],
                "success_criteria": [
                    "Give at least two explicit candidates with assumptions, predicted values or bounds, fit range, holdout range, and a stated way to refute each one."
                ],
            },
            {
                "id": "step_4",
                "goal": "Falsify or retain every candidate using independent exact checks",
                "input": (
                    "Test the candidates from step_3 against fresh parameters/states not used for fitting and against boundary and adversarial configurations permitted by step_1."
                ),
                "dependencies": ["step_1", "step_2", "step_3"],
                "success_criteria": [
                    "For every candidate, return either the first exact counterexample or a clearly scoped survived-tests result; explicitly state that finite survival is not a proof."
                ],
            },
            {
                "id": "step_5",
                "goal": "Prove an attainable construction and constructive bound",
                "input": (
                    "Use the legal transition system from step_1 and only candidates surviving step_4. Construct a legal operation sequence for an arbitrary admissible parameter."
                ),
                "dependencies": ["step_1", "step_4"],
                "success_criteria": [
                    "Give a parameter-uniform construction, prove every move is legal, calculate its exact objective value, and derive the corresponding attainable lower bound or reachability certificate."
                ],
            },
            {
                "id": "step_6",
                "goal": "Prove the matching universal obstruction or upper bound",
                "input": (
                    "Use the model from step_1 and surviving structural information from step_4; quantify over every finite legal operation sequence."
                ),
                "dependencies": ["step_1", "step_4"],
                "success_criteria": [
                    "Provide an invariant, monovariant, potential inequality, or induction proving that no legal sequence can exceed the claimed bound; cover equality and boundary cases."
                ],
            },
            {
                "id": "step_7",
                "goal": "Close the formula or threshold and prove minimality",
                "input": (
                    "Combine the falsification record from step_4, construction from step_5, and universal bound from step_6, then answer the exact target in the original problem."
                ),
                "dependencies": ["step_4", "step_5", "step_6"],
                "success_criteria": [
                    "Match the two bounds, prove any recurrence/closed form used, perform the exact threshold comparison, check the preceding parameter, and state the final answer with edge cases."
                ],
            },
        ],
    }


_STEP_ROLE_OBLIGATIONS: dict[str, tuple[str, ...]] = {
    "step_1": ("formal_model",),
    "step_2": ("exact_experiment",),
    "step_3": ("multiple_hypotheses",),
    "step_4": ("falsification",),
    "step_5": ("construction", "lower_bound"),
    "step_6": ("upper_bound",),
    "step_7": ("closed_form", "threshold"),
}

_STEP_ROLES = {
    "step_1": "formal_model",
    "step_2": "exact_experiment",
    "step_3": "hypothesis_generation",
    "step_4": "falsification",
    "step_5": "constructive_bound",
    "step_6": "universal_bound",
    "step_7": "synthesis",
}


def initialize_discovery_tracking(
    solve_state: dict[str, Any],
) -> dict[str, Any]:
    """Attach auditable obligations and step roles to a discovery plan."""

    updated = dict(solve_state or {})
    existing = {
        str(item.get("id") or ""): dict(item)
        for item in list(updated.get("discovery_obligations", []) or [])
        if isinstance(item, dict) and str(item.get("id") or "")
    }
    core = ProofObligationSet.for_extremal_problem(
        objective_name="the reachable extremal objective",
        target_relation="the requested target or threshold relation",
    )
    claims = {
        item.obligation_id: item.claim
        for item in core.obligations
    }
    claims.update(
        {
            "formal_model": "Formalize the exact state, legal transition, objective, domain, and symmetries.",
            "exact_experiment": "Produce exact bounded experiments with witnesses and completeness metadata.",
            "multiple_hypotheses": "Generate at least two independently falsifiable structural candidates.",
            "falsification": "Test every candidate beyond its fitting range and record counterexamples or finite scope.",
        }
    )
    obligation_to_step = {
        obligation_id: step_id
        for step_id, obligation_ids in _STEP_ROLE_OBLIGATIONS.items()
        for obligation_id in obligation_ids
    }
    obligations: list[dict[str, Any]] = []
    for obligation_id in (
        "formal_model",
        "exact_experiment",
        "multiple_hypotheses",
        "falsification",
        "construction",
        "lower_bound",
        "upper_bound",
        "closed_form",
        "threshold",
    ):
        prior = existing.get(obligation_id, {})
        obligations.append(
            {
                "id": obligation_id,
                "goal": claims[obligation_id],
                "status": (
                    "proved"
                    if str(prior.get("status") or "").lower() in {"proved", "closed"}
                    else "pending"
                ),
                "source_step": obligation_to_step[obligation_id],
                "evidence_ids": list(prior.get("evidence_ids", []) or []),
                "verification_scope": str(prior.get("verification_scope") or ""),
            }
        )

    ordinary_obligations = [
        dict(item)
        for item in list(updated.get("proof_obligations", []) or [])
        if isinstance(item, dict) and str(item.get("id") or "") not in claims
    ]
    proof_obligations = [
        *ordinary_obligations,
        *[_legacy_proof_obligation(item) for item in obligations],
    ]
    updated.update(
        {
            "discovery_stage": "formal_model",
            "discovery_step_roles": dict(_STEP_ROLES),
            "discovery_obligations": obligations,
            "proof_obligations": proof_obligations,
            "unresolved_obligations": [
                item for item in proof_obligations if not _is_resolved_status(item.get("status"))
            ],
            "candidate_pool": list(updated.get("candidate_pool", []) or []),
            "falsification_reports": list(updated.get("falsification_reports", []) or []),
        }
    )
    return updated


def record_verified_discovery_step(
    solve_state: dict[str, Any],
    *,
    step_id: str,
    artifacts: Iterable[Any],
) -> dict[str, Any]:
    """Close only the obligations owned by one independently verified step."""

    if str((solve_state or {}).get("problem_mode") or "") != DISCOVERY_MODE:
        return dict(solve_state or {})
    updated = dict(solve_state or {})
    artifact_rows = [_artifact_row(item) for item in artifacts]
    artifact_rows = [item for item in artifact_rows if item[0] and item[1]]
    evidence_ids = [item[0] for item in artifact_rows]
    role = str((updated.get("discovery_step_roles", {}) or {}).get(step_id) or "")

    obligations: list[dict[str, Any]] = []
    for raw in list(updated.get("discovery_obligations", []) or []):
        if not isinstance(raw, dict):
            continue
        item = dict(raw)
        if str(item.get("source_step") or "") == step_id:
            item["status"] = "proved"
            item["evidence_ids"] = list(dict.fromkeys([*item.get("evidence_ids", []), *evidence_ids]))
            item["verification_scope"] = (
                "finite_exact_experiment"
                if role in {"exact_experiment", "hypothesis_generation", "falsification"}
                else "verified_proof_step"
            )
        obligations.append(item)

    proof_by_id = {
        str(item.get("id") or ""): dict(item)
        for item in list(updated.get("proof_obligations", []) or [])
        if isinstance(item, dict)
    }
    for item in obligations:
        proof_by_id[str(item.get("id") or "")] = _legacy_proof_obligation(item)

    candidate_pool = [
        dict(item)
        for item in list(updated.get("candidate_pool", []) or [])
        if isinstance(item, dict)
    ]
    if role == "hypothesis_generation":
        for artifact_id, content in artifact_rows:
            candidate_pool = _upsert_by_id(
                candidate_pool,
                {
                    "id": f"candidate:{artifact_id}",
                    "claim": content,
                    "status": "experimental",
                    "source_step": step_id,
                    "evidence_ids": [artifact_id],
                    "verification_scope": "finite_data_or_unproved_structural_hypothesis",
                },
            )

    reports = [
        dict(item)
        for item in list(updated.get("falsification_reports", []) or [])
        if isinstance(item, dict)
    ]
    if role == "falsification":
        for artifact_id, content in artifact_rows:
            reports = _upsert_by_id(
                reports,
                {
                    "id": f"falsification:{artifact_id}",
                    "source_step": step_id,
                    "content": content,
                    "evidence_ids": [artifact_id],
                    "scope": "fresh_exact_tests_and_adversarial_boundaries",
                },
            )

    if role == "synthesis" and _all_resolved(obligations):
        claim = "\n".join(content for _, content in artifact_rows).strip()
        if claim:
            candidate_pool = _upsert_by_id(
                candidate_pool,
                {
                    "id": "discovery:proved_main_claim",
                    "claim": claim,
                    "status": "proved",
                    "source_step": step_id,
                    "evidence_ids": list(dict.fromkeys(
                        evidence_id
                        for item in obligations
                        for evidence_id in list(item.get("evidence_ids", []) or [])
                    )),
                    "verification_scope": "construction_plus_universal_bound_plus_threshold_proof",
                },
            )

    proof_obligations = list(proof_by_id.values())
    updated.update(
        {
            "discovery_stage": role or str(updated.get("discovery_stage") or "active"),
            "discovery_obligations": obligations,
            "proof_obligations": proof_obligations,
            "unresolved_obligations": [
                item for item in proof_obligations if not _is_resolved_status(item.get("status"))
            ],
            "candidate_pool": candidate_pool,
            "falsification_reports": reports,
            "active_candidate_id": (
                "discovery:proved_main_claim"
                if any(item.get("id") == "discovery:proved_main_claim" for item in candidate_pool)
                else str(updated.get("active_candidate_id") or "")
            ),
        }
    )
    return updated


def discovery_completion_issues(solve_state: dict[str, Any]) -> list[Dict[str, str]]:
    """Return deterministic blockers that finite experiments cannot bypass."""

    if str((solve_state or {}).get("problem_mode") or "") != DISCOVERY_MODE:
        return []
    obligations = [
        item
        for item in list((solve_state or {}).get("discovery_obligations", []) or [])
        if isinstance(item, dict)
    ]
    issues: list[Dict[str, str]] = []
    if not obligations:
        issues.append(
            {
                "type": "missing_discovery_obligations",
                "message": "Discovery mode has no auditable proof-obligation checklist.",
            }
        )
    unresolved = [
        str(item.get("id") or "unknown")
        for item in obligations
        if not _is_resolved_status(item.get("status"))
    ]
    if unresolved:
        issues.append(
            {
                "type": "unresolved_discovery_obligations",
                "message": "Open discovery obligations: " + ", ".join(unresolved),
            }
        )
    candidates = [
        item
        for item in list((solve_state or {}).get("candidate_pool", []) or [])
        if isinstance(item, dict)
    ]
    if not any(str(item.get("status") or "").lower() == "proved" for item in candidates):
        issues.append(
            {
                "type": "no_proved_discovery_candidate",
                "message": "No candidate has been promoted from finite evidence to a proved claim.",
            }
        )
    proved_candidate_ids = {
        str(item.get("id") or item.get("candidate_id") or "")
        for item in candidates
        if str(item.get("status") or "").lower() == "proved"
    }
    invalidated = []
    for item in candidates:
        candidate_id = str(item.get("id") or item.get("candidate_id") or "")
        if candidate_id in proved_candidate_ids and list(item.get("counterexample_ids", []) or []):
            invalidated.append(candidate_id)
    for item in list((solve_state or {}).get("counterexamples", []) or []):
        if not isinstance(item, dict):
            continue
        candidate_id = str(item.get("candidate_id") or "")
        status = str(item.get("status") or "active").lower()
        if candidate_id in proved_candidate_ids and status not in {"retracted", "resolved", "invalid"}:
            invalidated.append(candidate_id)
    if invalidated:
        issues.append(
            {
                "type": "proved_candidate_has_counterexample",
                "message": "Proved candidates still have active counterexamples: "
                + ", ".join(sorted(set(invalidated))),
            }
        )
    if not list((solve_state or {}).get("falsification_reports", []) or []):
        issues.append(
            {
                "type": "missing_falsification_report",
                "message": "No independent falsification report is recorded.",
            }
        )
    return issues


def discovery_planner_addendum(solve_state: dict[str, Any]) -> str:
    """Instructions used when deterministic discovery planning is disabled."""

    if str((solve_state or {}).get("problem_mode") or "") != DISCOVERY_MODE:
        return ""
    return (
        "Discovery-mode requirements: plan separate executable stages for exact state/transition "
        "formalization; bounded exact small-case experiments with completeness metadata; at least "
        "two falsifiable candidates; fresh-range counterexample search; a legal construction and "
        "constructive bound; a universal obstruction/upper bound; and an exact formula or threshold "
        "with minimality. Finite tests must never be described as a universal proof."
    )


def _matching_patterns(text: str, patterns: Iterable[str]) -> list[str]:
    return [pattern for pattern in patterns if re.search(pattern, text, flags=re.IGNORECASE)]


def _parsed_text(parsed: Any) -> str:
    if parsed is None:
        return ""
    if isinstance(parsed, dict):
        values = parsed.values()
    else:
        values = (
            getattr(parsed, name, "")
            for name in ("problem_type", "target", "domain", "answer_type", "variables", "conditions")
        )
    pieces: list[str] = []
    for value in values:
        if isinstance(value, (list, tuple, set)):
            pieces.extend(str(item) for item in value)
        elif isinstance(value, (str, int, float)):
            pieces.append(str(value))
    return "\n".join(piece for piece in pieces if piece.strip())


def _operation_family(text: str) -> str:
    if re.search(
        r"平均|均值|average|mean|\([^)]*\+[^)]*\)\s*/\s*2",
        text,
        flags=re.IGNORECASE,
    ):
        return "averaging_replacement"
    if re.search(r"移动|转移|move|transfer", text, flags=re.IGNORECASE):
        return "local_transfer"
    if re.search(r"删去|删除|remove|delete", text, flags=re.IGNORECASE):
        return "deletion_and_rewrite"
    if re.search(r"交换|swap", text, flags=re.IGNORECASE):
        return "local_swap"
    return "general_local_update"


def _target_family(text: str) -> str:
    if re.search(r"最小[^。！？\n]{0,24}(?:正整数|整数)|threshold|first .* such that", text, flags=re.IGNORECASE):
        return "minimum_parameter_threshold"
    if re.search(r"可达|能否达到|reachable|reachability", text, flags=re.IGNORECASE):
        return "reachability"
    return "extremal_value"


def _artifact_row(artifact: Any) -> tuple[str, str]:
    if isinstance(artifact, dict):
        return (
            str(artifact.get("artifact_id") or artifact.get("id") or "").strip(),
            str(artifact.get("content") or "").strip(),
        )
    return (
        str(getattr(artifact, "artifact_id", "") or "").strip(),
        str(getattr(artifact, "content", "") or "").strip(),
    )


def _upsert_by_id(items: list[dict[str, Any]], value: dict[str, Any]) -> list[dict[str, Any]]:
    item_id = str(value.get("id") or "")
    return [item for item in items if str(item.get("id") or "") != item_id] + [value]


def _all_resolved(obligations: Iterable[dict[str, Any]]) -> bool:
    rows = list(obligations)
    return bool(rows) and all(_is_resolved_status(item.get("status")) for item in rows)


def _is_resolved_status(status: Any) -> bool:
    return str(status or "").strip().lower() in {"proved", "closed"}


def _legacy_proof_obligation(item: dict[str, Any]) -> dict[str, Any]:
    """Mirror core ``proved`` into the legacy proof workflow's ``closed``."""

    mirrored = dict(item)
    mirrored["status"] = "closed" if _is_resolved_status(item.get("status")) else "open"
    return mirrored


def _solve_state(state: dict[str, Any]) -> dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


__all__ = [
    "DIRECT_MODE",
    "DISCOVERY_MODE",
    "DiscoveryRoutingDecision",
    "build_discovery_plan_payload",
    "classify_discovery_problem",
    "discovery_completion_issues",
    "discovery_planner_addendum",
    "initialize_discovery_tracking",
    "record_verified_discovery_step",
]
