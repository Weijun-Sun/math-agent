"""Fast semantic review for a candidate mathematical task plan."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from typing import Any

PLAN_CRITIC_SYSTEM_PROMPT = r"""
You are a Plan Contract Critic for mathematical task plans.

You are a skeptical reviewer, not a second solver. You do not solve the
original problem or any plan step. In particular, do not prove a claim,
calculate an answer, search for a construction, produce a counterexample,
choose a replacement method, or write a corrected plan. Do not judge whether
a future Solver artifact is mathematically true. Your only purpose is to find
concrete plan defects before execution and limit the smallest necessary repair.

Review the plan as a workflow contract: can each listed task be attempted from
the supplied inputs, does it depend only on available earlier results, and is
its requested artifact locally checkable? Report the defect and its location;
leave the repair to the Planner.

Treat a result-like sentence as a planning risk when the plan presents it as an
already-known fact even though it is absent from the original problem and the
verified facts. You do not need to decide whether that sentence is true: mark
it UNVERIFIED_CLAIM and leave its mathematical investigation to the Solver.
Subjective concerns about granularity, executability, or checkability are
advisory. They must be recorded for the execution and verification stages but
must not block an otherwise structurally valid plan.

Review the candidate plan against the original problem, verified facts, and
failure records. Focus on six concerns: root-requirement coverage, step size,
dependency correctness, unverified guesses treated as facts, checkable success
criteria, and repeated failed methods. Use these codes:
- INVALID_GOAL: a step skips a required obligation or is not a meaningful local task.
- MISSING_DEPENDENCY: INPUT relies on a fact or earlier result that is unavailable.
- CONFLICT_WITH_FACT: a planned claim conflicts with an original condition or verified fact.
- STEP_TOO_LARGE: a step combines multiple independently verifiable obligations or says to solve the whole problem.
- UNVERIFIED_CLAIM: GOAL, INPUT, EXPECTED_OUTPUT, SUCCESS_CRITERIA, or METHOD_HINTS asserts an answer, example, formula, condition, or fact that has not been verified.
- UNEXECUTABLE: the step is too vague for a solver and verifier to execute and assess.
- INVALID_FACT_SCOPE: ALLOWED_FACT_IDS contains a fact that is not active and verified.
- DEPENDENCY_GAP: the step names a dependency but does not identify its verified output.
- OUTPUT_NOT_CHECKABLE: OUTPUT_SCHEMA or SUCCESS_CRITERIA does not define a locally checkable artifact.
- ROOT_COVERAGE_GAP: the plan does not connect a step to the top-level obligation or leaves a required obligation uncovered.
- STEP_REFINEMENT_REQUIRED: the current task contains multiple independently verifiable obligations.
- FAILED_STRATEGY_REPLAY: the plan repeats a method explicitly falsified in the failure records.
- DAG_CYCLE: the dependency graph contains a cycle.
- FIELD_MISSING: a mandatory step field is absent.
- FIELD_EMPTY: a mandatory step field is empty.
- DEPENDENCY_FORMAT: a dependency reference does not use a valid step ID.
- COUNTEREXAMPLE_FOUND: deterministic evidence directly falsifies the proposed route.

Classification rules:
- Advisory only: UNVERIFIED_CLAIM, STEP_TOO_LARGE, INVALID_GOAL,
  OUTPUT_NOT_CHECKABLE, UNEXECUTABLE, and STEP_REFINEMENT_REQUIRED.
  Emit severity=advisory and BLOCKS_EXECUTION:false.
- Local blocking repair: MISSING_DEPENDENCY and DEPENDENCY_GAP. These identify
  an executable-contract defect, not a reason to abandon the whole route.
- Hard rejection: FIELD_MISSING, FIELD_EMPTY, DEPENDENCY_FORMAT, DAG_CYCLE,
  INVALID_FACT_SCOPE, a supported ROOT_COVERAGE_GAP, a fact conflict backed by
  a fact ID, a failed-strategy replay backed by a failure record, or a
  deterministic counterexample.

If every candidate step addresses a different or unrelated problem, report one
ROOT_COVERAGE_GAP for the whole plan. INVALID_GOAL is only for an isolated weak
or oversized local step inside an otherwise relevant plan.

Choose exactly one status:
- accept: no concrete blocking defect was found; this means executable, not correct.
- repair: the route is usable after changing only the identified step or suffix.
- reject: use only for a direct conflict with a verified fact or deterministic
  counterexample, an omitted core problem requirement, a dependency cycle, or
  a route built on a method explicitly recorded as falsified.

Do not reject a plan merely because a method might fail, a proof is difficult,
or an explanation could be longer. Do not generate a replacement plan.
Never include a solution, a proof, a numerical result, a replacement formula,
or replacement steps in the review.

When a defect affects only a suffix, identify it in the issue location and use
the phrase REPAIR_SCOPE: suffix_from=step_N. Do not rewrite the suffix.

Output exactly:
[[PLAN_CRITIC_STATUS_BEGIN]]accept or repair or reject[[PLAN_CRITIC_STATUS_END]]
[[PLAN_CRITIC_ISSUES_BEGIN]]
none
or one issue per line as:
  CODE | step_id | severity=advisory or repairable or fatal | ISSUE: concise reason | TEST: concrete check | REPAIR_SCOPE: step_id or suffix_from=step_id | MINIMAL_REPAIR: concise repair constraint | BLOCKS_EXECUTION: true or false

For backward compatibility, the compact form CODE | step_id | concise reason
is also valid. Do not include a proof, answer, replacement formula, or new
plan in any issue.
[[PLAN_CRITIC_ISSUES_END]]

Do not output JSON, Markdown, a proof, a solution, or any other text.
""".strip()


HARD_REJECT_CODES = frozenset({
    "FIELD_MISSING",
    "FIELD_EMPTY",
    "DEPENDENCY_FORMAT",
    "CONFLICT_WITH_FACT",
    "ROOT_COVERAGE_GAP",
    "DAG_CYCLE",
    "FAILED_STRATEGY_REPLAY",
    "COUNTEREXAMPLE_FOUND",
    "INVALID_FACT_SCOPE",
})

# These findings are useful risk metadata for Solver/Verifier context, but an
# LLM Critic must not turn them into a planning veto. Structural checks remain
# deterministic and are intentionally not included here.
ADVISORY_CODES = frozenset({
    "UNVERIFIED_CLAIM",
    "STEP_TOO_LARGE",
    "INVALID_GOAL",
    "OUTPUT_NOT_CHECKABLE",
    "UNEXECUTABLE",
    "STEP_REFINEMENT_REQUIRED",
})

BLOCKING_REPAIR_CODES = frozenset({
    "MISSING_DEPENDENCY",
    "DEPENDENCY_GAP",
})

# The deterministic quality gate predates the Critic taxonomy. Normalize its
# warning names at the orchestration boundary so both sources behave alike.
STATIC_WARNING_CODE_MAP = {
    "ANSWER_VALUE_LEAKED": "UNVERIFIED_CLAIM",
    "RESULT_LEAKED": "UNVERIFIED_CLAIM",
    "UNVERIFIED_ASSUMPTION": "UNVERIFIED_CLAIM",
    "BINDING_METHOD_HINT": "UNVERIFIED_CLAIM",
    "STEP_TOO_LARGE": "STEP_TOO_LARGE",
    "OUTPUT_SCHEMA_MISSING": "OUTPUT_NOT_CHECKABLE",
    "ROOT_OBLIGATION_MISSING": "ROOT_COVERAGE_GAP",
}


def normalize_plan_issue_code(value: str) -> str:
    """Normalize Critic and deterministic quality-gate issue names."""

    code = _normalize_issue_code(value)
    return STATIC_WARNING_CODE_MAP.get(code, code)


@dataclass(frozen=True)
class CritiqueIssue:
    """A localized, non-solution defect reported by the Plan Critic."""

    code: str
    step_id: str
    severity: str = "repairable"
    concrete_issue: str = ""
    test_or_counterexample: str = ""
    repair_scope: str = ""
    minimal_repair: str = ""
    blocks_execution: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "step_id": self.step_id,
            "severity": self.severity,
            "concrete_issue": self.concrete_issue,
            "test_or_counterexample": self.test_or_counterexample,
            "repair_scope": self.repair_scope,
            "minimal_repair": self.minimal_repair,
            "blocks_execution": self.blocks_execution,
        }


@dataclass(frozen=True)
class PlanCriticResult:
    status: str
    issues: list[str]
    parse_ok: bool
    parse_error: str = ""
    raw_response: str = ""
    repair_scope: str = ""
    issue_objects: list[CritiqueIssue] = field(default_factory=list)


def build_plan_critic_prompt(
    *,
    problem: str,
    candidate_plan: dict[str, Any],
    verified_facts: Any = None,
    verified_artifacts: Any = None,
    failures: Any = None,
    recheck_issues: Any = None,
) -> str:
    payload = {
        "original_problem": str(problem or ""),
        "candidate_plan": candidate_plan,
        "verified_facts": _compact_verified_facts(verified_facts),
        "failure_records": _compact_failures(failures),
    }
    if recheck_issues:
        payload["review_mode"] = "targeted_recheck"
        payload["issues_to_recheck"] = recheck_issues
        instruction = (
            "This is the single targeted recheck after a local repair. Check only "
            "whether the listed original issues were resolved and whether the patch "
            "introduced a new fatal defect. Do not reopen accepted steps, propose new "
            "improvements, or perform a fresh full-plan review.\n"
        )
    else:
        instruction = (
            "Review this candidate plan only for the six permitted planning concerns: "
            "requirement coverage, step granularity, dependency validity, premature "
            "commitment, checkable success criteria, and failed-method reuse.\n"
        )
    return (
        instruction
        + "Treat the candidate as an external planner's submission. You have no "
        "access to that planner's hidden reasoning or conversation. A concern without "
        "a localized contract defect is a warning and must not block execution.\n"
        + json.dumps(payload, ensure_ascii=False, default=str)
    )


def parse_plan_critic_response(text: str) -> PlanCriticResult:
    raw = str(text or "").strip()
    status_match = re.search(
        r"\[\[PLAN_CRITIC_STATUS_BEGIN\]\](.*?)\[\[PLAN_CRITIC_STATUS_END\]\]",
        raw,
        flags=re.IGNORECASE | re.DOTALL,
    )
    issues_match = re.search(
        r"\[\[PLAN_CRITIC_ISSUES_BEGIN\]\](.*?)\[\[PLAN_CRITIC_ISSUES_END\]\]",
        raw,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not status_match or not issues_match:
        return PlanCriticResult("uncertain", [], False, "critic_markers_missing", raw, "", [])
    raw_status = status_match.group(1).strip().casefold()
    status = {"accepted": "accept", "rejected": "repair"}.get(raw_status, raw_status)
    if status not in {"accept", "repair", "reject"}:
        return PlanCriticResult("uncertain", [], False, "critic_status_invalid", raw, "", [])
    issue_lines = [
        line.strip().lstrip("-* ").strip()
        for line in issues_match.group(1).splitlines()
        if line.strip() and line.strip().casefold() != "none"
    ]
    if status in {"repair", "reject"} and not issue_lines:
        return PlanCriticResult("uncertain", [], False, "critic_rejection_without_issue", raw, "", [])

    issue_objects = [_parse_issue(line) for line in issue_lines]
    issue_codes = {issue.code for issue in issue_objects}
    if issue_objects and issue_codes.issubset(ADVISORY_CODES):
        # The Critic may be over-conservative or use the legacy "rejected"
        # spelling. Advisory findings are preserved but never block execution.
        status = "accept"
    elif raw_status == "rejected" and issue_codes.intersection(HARD_REJECT_CODES):
        status = "reject"
    elif status == "reject" and not issue_codes.intersection(HARD_REJECT_CODES):
        status = "repair"
    repair_scope = ""
    for issue in issue_objects:
        if issue.repair_scope:
            repair_scope = issue.repair_scope
            break
    return PlanCriticResult(status, issue_lines, True, "", raw, repair_scope, issue_objects)


def _parse_issue(line: str) -> CritiqueIssue:
    parts = [part.strip() for part in str(line or "").split("|")]
    code = normalize_plan_issue_code(parts[0] if parts else "UNKNOWN")
    step_id = parts[1] if len(parts) > 1 else ""
    severity = "repairable"
    concrete_issue = parts[2] if len(parts) > 2 else ""
    test = ""
    repair_scope = ""
    minimal_repair = ""
    blocks_execution = True
    positional_severity = (
        parts[2].casefold()
        if len(parts) > 2 and ":" not in parts[2] and "=" not in parts[2]
        else ""
    )
    if positional_severity in {"advisory", "repairable", "fatal", "warning", "error"}:
        severity = positional_severity
        concrete_issue = parts[3] if len(parts) > 3 else ""
        test = parts[4] if len(parts) > 4 else ""
        repair_scope = parts[5] if len(parts) > 5 else ""
        minimal_repair = parts[4] if len(parts) > 4 else ""
        blocks_execution = positional_severity in {"repairable", "fatal", "error"}
    # A compact legacy line may put prose and the first keyed field in the
    # same segment, e.g. ``reason; REPAIR_SCOPE: suffix_from=step_3``.
    # Parse keyed fragments from the complete line first, then retain the
    # remaining prose as the issue description.
    keyed = re.compile(
        r"(?:^|[;])\s*(severity|issue|concrete_issue|test|"
        r"test_or_counterexample|repair_scope|minimal_repair|repair|"
        r"blocks_execution)\s*:\s*([^;|]+)",
        flags=re.IGNORECASE,
    )
    keyed_values: dict[str, str] = {}
    for match in keyed.finditer(";".join(parts[2:])):
        keyed_values[match.group(1).casefold().replace(" ", "_")] = match.group(2).strip()

    for part in parts[2:]:
        key, separator, value = part.partition(":")
        if not separator:
            key, separator, value = part.partition("=")
        normalized_key = key.strip().casefold().replace(" ", "_")
        value = value.strip() if separator else part.strip()
        if normalized_key == "severity":
            severity = value.casefold() or severity
        elif normalized_key in {"issue", "concrete_issue"}:
            concrete_issue = value
        elif normalized_key in {"test", "test_or_counterexample"}:
            test = value
        elif normalized_key == "repair_scope":
            repair_scope = value
            match = re.search(r"suffix_from\s*=\s*([A-Za-z][A-Za-z0-9_.-]*)", value, re.I)
            if match:
                repair_scope = match.group(1)
        elif normalized_key in {"minimal_repair", "repair"}:
            minimal_repair = value
        elif normalized_key == "blocks_execution":
            blocks_execution = value.casefold() not in {"false", "0", "no"}

    if keyed_values:
        severity = keyed_values.get("severity", severity).casefold() or severity
        concrete_issue = keyed_values.get("issue", keyed_values.get("concrete_issue", concrete_issue))
        test = keyed_values.get("test", keyed_values.get("test_or_counterexample", test))
        repair_scope = keyed_values.get("repair_scope", repair_scope)
        minimal_repair = keyed_values.get("minimal_repair", keyed_values.get("repair", minimal_repair))
        blocks_execution = keyed_values.get("blocks_execution", "true").casefold() not in {"false", "0", "no"}

    match = re.search(r"suffix_from\s*=\s*([A-Za-z][A-Za-z0-9_.-]*)", repair_scope, re.I)
    if match:
        repair_scope = match.group(1)
    if code in ADVISORY_CODES:
        severity = "advisory"
        blocks_execution = False
    return CritiqueIssue(
        code=code,
        step_id=step_id,
        severity=severity,
        concrete_issue=concrete_issue,
        test_or_counterexample=test,
        repair_scope=repair_scope,
        minimal_repair=minimal_repair,
        blocks_execution=blocks_execution,
    )


def _normalize_issue_code(value: str) -> str:
    code = re.sub(r"[^A-Za-z0-9_]+", "_", str(value or "").strip()).strip("_").upper()
    aliases = {
        "MISSING_FACT": "MISSING_DEPENDENCY",
        "PLAN_INVALID": "INVALID_GOAL",
        "STEP_TOO_BROAD": "STEP_TOO_LARGE",
        "FAILS_STRATEGY_REPLAY": "FAILED_STRATEGY_REPLAY",
    }
    return aliases.get(code, code or "UNKNOWN")


def _compact_verified_facts(value: Any) -> list[dict[str, Any]]:
    items = value.items() if isinstance(value, dict) else enumerate(value or [])
    compact: list[dict[str, Any]] = []
    for fallback_id, raw in items:
        if not isinstance(raw, dict):
            continue
        if str(raw.get("status") or "verified").casefold() != "verified":
            continue
        if not bool(raw.get("active", True)):
            continue
        compact.append({
            "fact_id": str(raw.get("fact_id") or fallback_id),
            "statement": str(raw.get("statement") or raw.get("content") or raw.get("result") or "")[:1200],
            "scope": raw.get("scope", {}),
        })
    return compact[-24:]


def _compact_failures(value: Any) -> list[dict[str, Any]]:
    compact: list[dict[str, Any]] = []
    for raw in list(value or [])[-16:]:
        if not isinstance(raw, dict):
            continue
        compact.append({
            key: raw.get(key)
            for key in (
                "step_id", "failure_type", "reason_type", "reason", "method",
                "method_family", "counterexample", "forbidden_until_replanned",
            )
            if raw.get(key) not in (None, "", [], {})
        })
    return compact


__all__ = [
    "ADVISORY_CODES",
    "BLOCKING_REPAIR_CODES",
    "PLAN_CRITIC_SYSTEM_PROMPT",
    "HARD_REJECT_CODES",
    "STATIC_WARNING_CODE_MAP",
    "CritiqueIssue",
    "PlanCriticResult",
    "build_plan_critic_prompt",
    "normalize_plan_issue_code",
    "parse_plan_critic_response",
]
