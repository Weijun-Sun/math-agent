"""Fast staged-verification panel with conditional dispute arbitration."""

from __future__ import annotations

import json
import re
from typing import Any


REVIEW_STATUSES = {"passed", "rejected", "incomplete", "uncertain"}
POSITIVE_STATUSES = REVIEW_STATUSES
ATTACK_STATUSES = {"no_flaw", "suspected_flaw", "confirmed_flaw", "uncertain"}
ARBITRATION_STATUSES = {"resolved", "attack_invalid", "attack_valid", "unresolved"}


def run_verification_panel(agent: Any, context: dict[str, Any]) -> dict[str, Any]:
    """Run two independent reviews and arbitrate only an explicit dispute."""

    positive = _call_review(
        agent,
        "openai_positive_reviewer_agent",
        "positive",
        context,
        fallback_name="openai_step_verifier_agent",
    )
    adversarial = _call_review(
        agent,
        "openai_adversarial_checker_agent",
        "adversarial",
        context,
    )

    positive_status = positive["status"]
    attack_status = adversarial["status"]
    dispute = _has_dispute(positive_status, attack_status, context)
    budget = context.get("B_budget", {})
    budget_available = any(
        _safe_int(budget.get(key), 0) > 0
        for key in ("reasoning_rounds", "replans", "total_reasoning_rounds")
    ) if isinstance(budget, dict) else False

    arbitration: dict[str, Any] | None = None
    if (
        dispute
        and budget_available
        and bool(getattr(getattr(agent, "config", None), "enable_verification_arbitrator", True))
    ):
        arbitration = _call_arbitration(agent, context, positive, adversarial)

    if arbitration is not None:
        final_status = _arbitrated_status(positive_status, arbitration["status"])
    elif positive_status == "rejected":
        final_status = "rejected"
    elif positive_status == "passed" and attack_status == "no_flaw":
        final_status = "passed"
    elif positive_status == "incomplete" and attack_status == "no_flaw":
        final_status = "incomplete"
    else:
        final_status = "uncertain"

    issues = [
        *list(positive.get("issues", [])),
        *list(adversarial.get("issues", [])),
    ]
    if arbitration:
        issues.extend(arbitration.get("issues", []))
    hints = [
        str(item.get("repair_hint") or "").strip()
        for item in (positive, adversarial, arbitration or {})
        if str(item.get("repair_hint") or "").strip()
    ]
    protocol_ok = bool(positive.get("protocol_ok")) and bool(
        adversarial.get("protocol_ok")
    )
    if arbitration is not None:
        protocol_ok = protocol_ok and bool(arbitration.get("protocol_ok"))
    return {
        "status": final_status,
        "valid": final_status == "passed",
        "protocol_ok": protocol_ok,
        "dispute": dispute,
        "arbitration_used": arbitration is not None,
        "positive": positive,
        "adversarial": adversarial,
        "arbitration": arbitration,
        "issues": issues,
        "repair_hint": hints[0] if hints else "",
    }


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
        return _report(
            "uncertain",
            protocol_ok=False,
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
        return _report(
            "uncertain",
            protocol_ok=False,
            issues=[{"type": "arbitration_request_failed", "message": f"{type(exc).__name__}: {exc}"}],
        )


def parse_marked_review(raw: str, allowed: set[str]) -> dict[str, Any]:
    """Parse the marker protocol; the model is never asked to emit JSON."""

    text = str(raw or "")
    status = _marked_value(text, "REVIEW_STATUS", allow_unterminated=True)
    marker_repaired = bool(status) and not _marked_value(text, "REVIEW_STATUS")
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
    return _report(
        status,
        protocol_ok=True,
        protocol_repaired=marker_repaired,
        issues=issues,
        repair_hint=_marked_value(text, "REVIEW_HINT"),
    )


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
    return positive_status == "incomplete" and attack_status in {
        "suspected_flaw",
        "confirmed_flaw",
        "uncertain",
    }


def _arbitrated_status(positive_status: str, arbitration_status: str) -> str:
    """Map a dispute decision to the public artifact-review status."""

    if arbitration_status == "attack_valid":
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
        "[[REVIEW_ISSUES_BEGIN]]\n"
        "one concrete issue per line, or empty\n"
        "[[REVIEW_ISSUES_END]]\n"
        "[[REVIEW_HINT_BEGIN]]\n"
        "one repair or verification obligation, or empty\n"
        "[[REVIEW_HINT_END]]\n\n"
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
