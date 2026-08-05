"""Small, deterministic helpers for remembering falsified solver strategies.

This ledger is deliberately separate from the mathematical Fact Ledger.  A
failed method is useful control state, never a premise for a later proof.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any, Iterable


def normalize_method_family(method: Any = "", hypothesis: Any = "", goal: Any = "") -> str:
    """Return a stable family label without deciding whether a claim is true."""

    text = " ".join(str(item or "") for item in (method, hypothesis, goal)).casefold()
    text = re.sub(r"\s+", " ", text).strip()
    families = (
        (r"binary|bit|二进制", "binary_encoding"),
        (r"potential|ranking|势函数|势能", "potential_or_ranking"),
        (r"invariant|不变量", "invariant"),
        (r"induction|归纳", "induction"),
        (r"contradiction|反证", "contradiction"),
        (r"enumerat|brute|finite.?search|枚举|穷举", "finite_search"),
        (r"matrix.?tree|spanning.?tree|矩阵树|生成树", "matrix_tree"),
    )
    for pattern, family in families:
        if re.search(pattern, text, flags=re.IGNORECASE):
            return family
    return re.sub(r"[^a-z0-9_]+", "_", text)[:96].strip("_") or "unknown"


def claim_fingerprint(claim: Any = "", *, method_family: str = "") -> str:
    """Fingerprint a method claim for duplicate/replay detection."""

    normalized = " ".join(str(claim or "").casefold().split())
    payload = f"{method_family.casefold()}::{normalized}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:20]


def record_failed_strategy(
    entries: Iterable[Any] | None,
    *,
    method: Any = "",
    hypothesis: Any = "",
    goal: Any = "",
    reason: Any = "",
    counterexample: Any = "",
    step_id: Any = "",
    round_id: Any = 0,
) -> list[dict[str, Any]]:
    """Upsert one failure without ever promoting it to a trusted fact."""

    result = [dict(item) for item in (entries or []) if isinstance(item, dict)]
    family = normalize_method_family(method, hypothesis, goal)
    claim = str(hypothesis or method or goal or "").strip()
    fingerprint = claim_fingerprint(claim, method_family=family)
    counterexample_text = str(counterexample or "").strip()
    record = {
        "method_family": family,
        "claim_fingerprint": fingerprint,
        "strategy": str(method or family).strip(),
        "method": str(method or "").strip(),
        "hypothesis": str(hypothesis or "").strip(),
        "step_id": str(step_id or "").strip(),
        "reason": str(reason or "failed").strip(),
        "counterexample": counterexample_text,
        "status": "falsified" if counterexample_text else "failed",
        "usable_as_premise": False,
        "forbidden_until_replanned": bool(counterexample_text),
        "round": int(round_id or 0),
    }
    for index, old in enumerate(result):
        if (
            str(old.get("claim_fingerprint") or "") == fingerprint
            or (
                str(old.get("method_family") or "") == family
                and str(old.get("step_id") or "") == record["step_id"]
            )
        ):
            merged = {**old, **record}
            if not counterexample_text:
                merged["counterexample"] = str(old.get("counterexample") or "")
                merged["forbidden_until_replanned"] = bool(old.get("forbidden_until_replanned", False))
                merged["status"] = old.get("status", record["status"])
            result[index] = merged
            return result
    result.append(record)
    return result


def forbidden_method_families(entries: Iterable[Any] | None) -> set[str]:
    return {
        str(item.get("method_family") or "").strip()
        for item in (entries or [])
        if isinstance(item, dict) and item.get("forbidden_until_replanned")
    }


__all__ = [
    "claim_fingerprint",
    "forbidden_method_families",
    "normalize_method_family",
    "record_failed_strategy",
]
