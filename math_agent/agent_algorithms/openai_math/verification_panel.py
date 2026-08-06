"""Fast staged-verification panel with conditional dispute arbitration."""

from __future__ import annotations

import json
import re
from typing import Any

from llm_client import classify_error


REVIEW_STATUSES = {"passed", "rejected", "incomplete", "uncertain"}
POSITIVE_STATUSES = REVIEW_STATUSES
ATTACK_STATUSES = {"no_flaw", "suspected_flaw", "confirmed_flaw", "uncertain"}
ARBITRATION_STATUSES = {"resolved", "attack_invalid", "attack_valid", "unresolved"}
REASON_TYPES = {
    "wrong_claim",
    "missing_justification",
    "invalid_dependency",
    "method_failed",
    "plan_invalid",
    "insufficient_information",
}


def run_verification_panel(agent: Any, context: dict[str, Any]) -> dict[str, Any]:
    """Run two independent reviews and arbitrate only an explicit dispute."""

    previous = context.get("verification_panel_state", {})
    if not isinstance(previous, dict):
        previous = {}
    positive = _reuse_review(previous.get("positive"))
    if positive is None:
        positive = _call_review(
            agent,
            "openai_positive_reviewer_agent",
            "positive",
            context,
            fallback_name="openai_step_verifier_agent",
        )
    adversarial = _reuse_review(previous.get("adversarial"))
    if adversarial is None:
        adversarial = _call_review(
            agent,
            "openai_adversarial_checker_agent",
            "adversarial",
            context,
        )

    positive_status = positive["status"]
    attack_status = adversarial["status"]
    dispute = _has_dispute(positive_status, attack_status, context)
    max_arbitrations = max(
        0,
        _safe_int(context.get("max_verification_arbitrations"), 1),
    )
    used_arbitrations = max(
        0,
        _safe_int(context.get("used_verification_arbitrations"), 0),
    )

    arbitration: dict[str, Any] | None = _reuse_review(previous.get("arbitration"))
    arbitration_report: dict[str, Any] | None = arbitration
    arbitration_attempted = False
    if (
        arbitration is None
        and dispute
        and used_arbitrations < max_arbitrations
        and bool(getattr(getattr(agent, "config", None), "enable_verification_arbitrator", True))
        and callable(getattr(agent, "openai_verification_arbitrator_agent", None))
    ):
        arbitration_attempted = True
        arbitration_report = _call_arbitration(agent, context, positive, adversarial)
        arbitration = (
            arbitration_report
            if bool(arbitration_report.get("protocol_ok", False))
            else None
        )

    if arbitration is not None:
        final_status = _arbitrated_status(positive_status, arbitration["status"])
    elif positive_status == "rejected" and attack_status == "confirmed_flaw":
        final_status = "rejected"
    elif positive_status == "rejected":
        # A forward rejection without an independently confirmed flaw is a
        # dispute, not a unilateral mathematical veto.
        final_status = "uncertain"
    elif positive_status == "passed" and attack_status == "no_flaw":
        final_status = "passed"
    elif positive_status == "incomplete" and attack_status == "no_flaw":
        final_status = "incomplete"
    else:
        final_status = "uncertain"

    reason_type = _select_reason_type(
        final_status,
        positive,
        adversarial,
        arbitration,
    )

    issues = [
        *list(positive.get("issues", [])),
        *list(adversarial.get("issues", [])),
    ]
    if arbitration_report:
        issues.extend(arbitration_report.get("issues", []))
    hints = [
        str(item.get("repair_hint") or "").strip()
        for item in (positive, adversarial, arbitration_report or {})
        if str(item.get("repair_hint") or "").strip()
    ]
    protocol_ok = bool(positive.get("protocol_ok")) and bool(
        adversarial.get("protocol_ok")
    )
    if arbitration_attempted:
        protocol_ok = protocol_ok and bool(
            arbitration_report and arbitration_report.get("protocol_ok")
        )
    failed_roles = [
        role for role, report in (("positive", positive), ("adversarial", adversarial), ("arbitration", arbitration_report))
        if isinstance(report, dict) and not bool(report.get("protocol_ok", True))
    ]
    error_category = next(
        (
            str(report.get("error_category") or "protocol_error")
            for report in (positive, adversarial, arbitration_report or {})
            if isinstance(report, dict) and not bool(report.get("protocol_ok", True))
        ),
        "",
    )
    return {
        "status": final_status,
        "reason_type": reason_type,
        "valid": final_status == "passed",
        "protocol_ok": protocol_ok,
        "dispute": dispute,
        "arbitration_used": arbitration is not None,
        "arbitration_attempted": arbitration_attempted,
        "arbitration_succeeded": arbitration is not None,
        "positive": positive,
        "adversarial": adversarial,
        "arbitration": arbitration_report,
        "issues": issues,
        "repair_hint": hints[0] if hints else "",
        "claim_reviews": _merge_claim_reviews(
            positive.get("claim_reviews", {}),
            adversarial.get("claim_reviews", {}),
            arbitration.get("claim_reviews", {}) if arbitration else {},
        ),
        "failed_reviewer_roles": failed_roles,
        "error_category": error_category,
    }


def _reuse_review(value: Any) -> dict[str, Any] | None:
    """Reuse only a successfully parsed reviewer result from a prior panel."""

    if not isinstance(value, dict) or not bool(value.get("protocol_ok")):
        return None
    result = dict(value)
    result["reused"] = True
    return result


def _call_review(
    agent: Any,
    attribute: str,
    role: str,
    context: dict[str, Any],
    *,
    fallback_name: str = "",
) -> dict[str, Any]:
    reviewer = getattr(agent, attribute, None)
    if (
        role == "adversarial"
        and not bool(getattr(getattr(agent, "config", None), "enable_adversarial_verifier", True))
    ):
        return _report("no_flaw", protocol_ok=True, skipped=True)
    if reviewer is None and fallback_name:
        reviewer = getattr(agent, fallback_name, None)
    if reviewer is None:
        if role == "adversarial":
            return _report("no_flaw", protocol_ok=True, skipped=True)
        return _report("uncertain", protocol_ok=False, skipped=True)
    try:
        response = reviewer(
            _review_prompt(role, context),
            temperature=0.0,
            max_tokens=_max_tokens(agent, role),
            thinking_mode=False,
        )
        allowed = ATTACK_STATUSES if role == "adversarial" else POSITIVE_STATUSES
        parsed = parse_marked_review(response.content or "", allowed)
        parsed["model"] = _model_trace(response)
        return parsed
    except Exception as exc:
        category = classify_error(exc)
        return _report(
            "uncertain",
            protocol_ok=False,
            error_category=category,
            issues=[{"type": f"{role}_request_failed", "message": f"{type(exc).__name__}: {exc}"}],
        )


def _call_arbitration(
    agent: Any,
    context: dict[str, Any],
    positive: dict[str, Any],
    adversarial: dict[str, Any],
) -> dict[str, Any]:
    reviewer = getattr(agent, "openai_verification_arbitrator_agent", None)
    if reviewer is None:
        return _report(
            "uncertain",
            protocol_ok=False,
            issues=[{"type": "arbitrator_unavailable", "message": "No dispute arbitrator is configured."}],
        )
    payload = {
        "verified_premises": context.get("K_verified_facts")
        or context.get("K_dependency_facts")
        or [],
        "pending_verification": context.get("P_current_step", {}),
        "current_derivation": (
            (context.get("candidate", {}) or {}).get("artifacts", [])
            or context.get("P_solving_steps", [])
            or context.get("K_verified_artifacts", [])
        ),
        "positive_review": positive,
        "adversarial_review": adversarial,
        "context": context,
    }
    try:
        response = reviewer(
            _review_prompt("arbitration", payload),
            temperature=0.0,
            max_tokens=_max_tokens(agent, "arbitration"),
            thinking_mode=False,
        )
        parsed = parse_marked_review(response.content or "", ARBITRATION_STATUSES)
        parsed["model"] = _model_trace(response)
        return parsed
    except Exception as exc:
        category = classify_error(exc)
        return _report(
            "uncertain",
            protocol_ok=False,
            error_category=category,
            issues=[{"type": "arbitration_request_failed", "message": f"{type(exc).__name__}: {exc}"}],
        )


def parse_marked_review(raw: str, allowed: set[str]) -> dict[str, Any]:
    """Parse the marker protocol; the model is never asked to emit JSON."""

    text = str(raw or "")
    status = _marked_value(text, "REVIEW_STATUS", allow_unterminated=True)
    marker_repaired = bool(status) and not _marked_value(text, "REVIEW_STATUS")
    if not status:
        # Keep the marker protocol primary, but recover the common plain-label
        # form produced by fast reviewers without accepting arbitrary prose.
        label_match = re.search(
            r"(?im)^\s*(?:REVIEW_STATUS\s*[:=]\s*)"
            r"(?P<status>passed|rejected|incomplete|uncertain|"
            r"no_flaw|suspected_flaw|confirmed_flaw|resolved|"
            r"attack_invalid|attack_valid|unresolved)\s*$",
            text,
        )
        if label_match:
            status = label_match.group("status")
            marker_repaired = True
    status = status.strip().lower()
    if status not in allowed:
        return _report(
            "uncertain",
            protocol_ok=False,
            issues=[{"type": "review_protocol_error", "message": "Review status marker is missing or invalid."}],
        )
    issues_text = _marked_value(text, "REVIEW_ISSUES")
    if issues_text:
        issues = [
            {"type": "review_issue", "message": line}
            for line in issues_text.splitlines()
            if line.strip()
        ]
    else:
        issues = []
    reason_type = _marked_value(text, "REVIEW_REASON_TYPE").strip().lower()
    if reason_type not in REASON_TYPES:
        reason_type = _infer_reason_type(status, issues)
    return _report(
        status,
        protocol_ok=True,
        protocol_repaired=marker_repaired,
        issues=issues,
        repair_hint=_marked_value(text, "REVIEW_HINT"),
        reason_type=reason_type,
        claim_reviews=_parse_claim_reviews(_marked_value(text, "CLAIM_REVIEWS")),
    )


def _parse_claim_reviews(value: str) -> dict[str, dict[str, str]]:
    """Parse optional per-claim review lines without requiring JSON output."""

    reviews: dict[str, dict[str, str]] = {}
    for line in str(value or "").splitlines():
        parts = [part.strip() for part in line.split("|", 2)]
        if len(parts) < 2:
            continue
        claim_id, status = parts[0], parts[1].lower()
        if not claim_id or status not in REVIEW_STATUSES:
            continue
        reviews[claim_id] = {
            "status": status,
            "reason": parts[2] if len(parts) == 3 else "",
        }
    return reviews


def _merge_claim_reviews(*groups: Any) -> dict[str, dict[str, str]]:
    merged: dict[str, dict[str, str]] = {}
    for group in groups:
        if not isinstance(group, dict):
            continue
        for claim_id, review in group.items():
            if not isinstance(review, dict):
                continue
            status = str(review.get("status") or "uncertain").lower()
            if status not in REVIEW_STATUSES:
                continue
            current = merged.get(str(claim_id))
            if current is None or status in {"rejected", "uncertain"}:
                merged[str(claim_id)] = {
                    "status": status,
                    "reason": str(review.get("reason") or ""),
                }
    return merged


def _select_reason_type(
    final_status: str,
    positive: dict[str, Any],
    adversarial: dict[str, Any],
    arbitration: dict[str, Any] | None,
) -> str:
    if final_status == "passed":
        return ""
    for report in (arbitration or {}, positive, adversarial):
        reason_type = str(report.get("reason_type") or "").strip().lower()
        if reason_type in REASON_TYPES:
            return reason_type
    return _infer_reason_type(final_status, [])


def _infer_reason_type(status: str, issues: list[dict[str, str]]) -> str:
    text = " ".join(
        str(item.get("message") or item.get("type") or "")
        for item in issues
        if isinstance(item, dict)
    ).casefold()
    if any(token in text for token in ("depend", "premise", "fact")):
        return "invalid_dependency"
    if any(token in text for token in ("method", "approach", "strategy")):
        return "method_failed"
    if any(token in text for token in ("missing", "incomplete", "justif", "proof")):
        return "missing_justification"
    if any(token in text for token in ("information", "evidence", "condition")):
        return "insufficient_information"
    if status in {"rejected", "confirmed_flaw", "attack_valid"}:
        return "wrong_claim"
    if status in {"uncertain", "suspected_flaw", "unresolved"}:
        return "insufficient_information"
    return ""


def _has_dispute(
    positive_status: str,
    attack_status: str,
    context: dict[str, Any] | None = None,
) -> bool:
    """Return true only for an explicit review conflict or unresolved doubt."""

    if context and all(
        bool(context.get(key))
        for key in ("verification_uncertain", "critical_step", "affects_final_answer")
    ):
        return True
    if positive_status == "passed" and attack_status in {
        "suspected_flaw",
        "confirmed_flaw",
        "uncertain",
    }:
        return True
    # A forward rejection and an adversarial clean report disagree about
    # whether there is a concrete mathematical defect. Do not grant either
    # reviewer unilateral control over the artifact.
    if positive_status == "rejected" and attack_status == "no_flaw":
        return True
    return positive_status == "incomplete" and attack_status in {
        "suspected_flaw",
        "confirmed_flaw",
        "uncertain",
    }


def _arbitrated_status(positive_status: str, arbitration_status: str) -> str:
    """Map a dispute decision to the public artifact-review status."""

    if arbitration_status == "attack_valid":
        return "rejected"
    if positive_status == "rejected" and arbitration_status == "attack_invalid":
        return "passed"
    if positive_status == "rejected" and arbitration_status == "resolved":
        return "rejected"
    if arbitration_status in {"resolved", "attack_invalid"}:
        return "passed" if positive_status == "passed" else "incomplete"
    return "uncertain"


def _review_prompt(role: str, context: dict[str, Any]) -> str:
    payload = json.dumps(context, ensure_ascii=False, default=str)
    final_scope = context.get("context_type") == "final_verifier"
    if role == "positive":
        instruction = (
            "Perform only the forward sufficiency review: check whether all verified premises "
            "and the recorded derivation are sufficient to cover every requirement of the original problem. "
            "Do not perform adversarial search."
            if final_scope
            else
            "Perform only the forward sufficiency review: check whether verified premises "
            "and the current derivation are sufficient to establish the current goal. "
            "Do not perform adversarial search."
        ) + " Inspect dependencies, domains, conditions, quantifiers, and logical jumps."
    elif role == "adversarial":
        instruction = (
            "Perform only adversarial error search. Try to break the complete recorded solution. Search for counterexamples, missing "
            "conditions, quantifier substitution, necessity/sufficiency confusion, "
            "circular reasoning, and invalid generalization. Do not repair the proof."
            if final_scope
            else
            "Perform only adversarial error search. Try to break the current derivation. Search for counterexamples, missing "
            "conditions, quantifier substitution, necessity/sufficiency confusion, "
            "circular reasoning, and invalid generalization. Do not repair the proof."
        )
    else:
        instruction = (
            "Perform only dispute arbitration. Resolve the concrete dispute using the original problem, verified premises, "
            "the derivation, both reports, and only stated verification obligations. "
            "Decide whether the attack is valid and what remains to verify; do not re-solve the problem or vote."
        )
    return (
        f"{instruction}\n\n"
        "Do not solve later steps or produce a final answer. Use fast mode and output "
        "only these markers:\n"
        "[[REVIEW_STATUS_BEGIN]]\n"
        "one allowed status\n"
        "[[REVIEW_STATUS_END]]\n"
        "[[REVIEW_REASON_TYPE_BEGIN]]\n"
        "one of wrong_claim, missing_justification, invalid_dependency, "
        "method_failed, plan_invalid, insufficient_information, or empty\n"
        "[[REVIEW_REASON_TYPE_END]]\n"
        "[[REVIEW_ISSUES_BEGIN]]\n"
        "one concrete issue per line, or empty\n"
        "[[REVIEW_ISSUES_END]]\n"
        "[[REVIEW_HINT_BEGIN]]\n"
        "one repair or verification obligation, or empty\n"
        "[[REVIEW_HINT_END]]\n\n"
        "Optionally review each submitted atomic claim without JSON:\n"
        "[[CLAIM_REVIEWS_BEGIN]]\n"
        "claim_id | passed|incomplete|rejected|uncertain | one short reason\n"
        "[[CLAIM_REVIEWS_END]]\n\n"
        f"Role: {role}\nMaterial:\n{payload}"
    )


def _marked_value(text: str, name: str, *, allow_unterminated: bool = False) -> str:
    pattern = rf"\[\[{name}_BEGIN\]\]\s*(.*?)\s*\[\[{name}_END\]\]"
    match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
    if match:
        return match.group(1).strip()
    if not allow_unterminated:
        return ""
    begin = re.search(rf"\[\[{name}_BEGIN\]\]", text, flags=re.IGNORECASE)
    if not begin:
        return ""
    remainder = text[begin.end():]
    next_marker = re.search(r"\[\[[A-Z0-9_]+_BEGIN\]\]", remainder, flags=re.IGNORECASE)
    value = remainder[: next_marker.start()] if next_marker else remainder
    return value.strip()


def _report(
    status: str,
    *,
    protocol_ok: bool,
    issues: list[dict[str, str]] | None = None,
    repair_hint: str = "",
    **extra: Any,
) -> dict[str, Any]:
    return {
        "status": status,
        "protocol_ok": protocol_ok,
        "issues": list(issues or []),
        "repair_hint": repair_hint,
        **extra,
    }


def _max_tokens(agent: Any, role: str) -> int:
    config = getattr(agent, "config", None)
    field = {
        "positive": "positive_reviewer_max_tokens",
        "adversarial": "adversarial_checker_max_tokens",
        "arbitration": "verification_arbitrator_max_tokens",
    }[role]
    return max(256, int(getattr(config, field, 2048)))


def _model_trace(response: Any) -> dict[str, Any]:
    usage = getattr(response, "usage", None)
    return {
        "finish_reason": str(getattr(response, "finish_reason", "") or ""),
        "content_length": len(str(getattr(response, "content", "") or "")),
        "usage": usage.to_dict() if hasattr(usage, "to_dict") else {},
    }


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


__all__ = [
    "ARBITRATION_STATUSES",
    "ATTACK_STATUSES",
    "POSITIVE_STATUSES",
    "REVIEW_STATUSES",
    "parse_marked_review",
    "run_verification_panel",
]
