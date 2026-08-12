"""对原子数学命题执行保守的确定性检查。"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Any, Callable, Dict

import sympy as sp


_ASSIGNMENT_RE = re.compile(
    r"^\s*(?P<lhs>[A-Za-z_]\w*)\s*=\s*(?P<rhs>[^=\r\n]{1,256})\s*$"
)
_SAFE_EXPRESSION_RE = re.compile(r"^[A-Za-z0-9_+\-*/().\s^]+$")
_FUNCTION_CALL_RE = re.compile(r"\b[A-Za-z_]\w*\s*\(")


def _run_with_timeout(func: Callable[[], Any], *, timeout: float) -> Any:
    """在算法时间边界内执行小规模符号运算。"""

    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(func)
    try:
        return future.result(timeout=max(0.01, float(timeout)))
    except FuturesTimeoutError:
        future.cancel()
        return None
    except Exception:
        return None
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def run_consistency_check(
    *,
    claims: list[dict[str, Any]],
    fact_ledger: Dict[str, Any],
    hard_constraints: list[str],
    default_branch_id: str = "",
) -> Dict[str, Any]:
    """只拒绝精确且作用域相容的确定性矛盾。"""

    issues: list[dict[str, str]] = []
    details: list[str] = []
    checked = False
    constraints = [
        parsed
        for item in hard_constraints
        if (parsed := _parse_equation(str(item or ""))) is not None
    ]

    for claim in claims:
        if not isinstance(claim, dict):
            continue
        assignment = _parse_assignment(str(claim.get("statement") or ""))
        if assignment is None:
            continue
        variable, candidate_value = assignment
        branch_id = _branch_id(claim.get("scope"), default_branch_id)

        constraint_result = _check_constraints(variable, candidate_value, constraints)
        if constraint_result:
            checked = True
            if constraint_result[0] == "contradicted":
                issues.append(
                    {
                        "type": "consistency_check",
                        "check": "hard_constraint_substitution",
                        "message": constraint_result[1],
                    }
                )
            else:
                details.append(constraint_result[1])

        fact_result = _check_verified_facts(
            variable,
            candidate_value,
            branch_id=branch_id,
            fact_ledger=fact_ledger,
        )
        if fact_result:
            checked = True
            if fact_result[0] == "contradicted":
                issues.append(
                    {
                        "type": "consistency_check",
                        "check": "verified_fact_conflict",
                        "message": fact_result[1],
                    }
                )
            else:
                details.append(fact_result[1])

    return {
        "checked": checked,
        "contradicted": bool(issues),
        "reason_type": "wrong_claim" if issues else "",
        "issues": issues,
        "details": details,
    }


def _check_constraints(
    variable: str,
    candidate_value: Any,
    constraints: list[tuple[Any, Any]],
) -> tuple[str, str] | None:
    symbol = sp.Symbol(variable)
    checked_any = False
    for lhs, rhs in constraints:
        if symbol not in getattr(lhs, "free_symbols", set()) and symbol not in getattr(
            rhs, "free_symbols", set()
        ):
            continue
        residual = _safe_simplify((lhs - rhs).subs(symbol, candidate_value))
        if residual is None or getattr(residual, "free_symbols", set()):
            continue
        checked_any = True
        if _is_zero(residual):
            continue
        return (
            "contradicted",
            f"Claim {variable}={candidate_value} violates hard constraint {lhs}={rhs}.",
        )
    if checked_any:
        return "passed", f"Claim {variable}={candidate_value} satisfies parsed hard constraints."
    return None


def _check_verified_facts(
    variable: str,
    candidate_value: Any,
    *,
    branch_id: str,
    fact_ledger: Dict[str, Any],
) -> tuple[str, str] | None:
    if not isinstance(fact_ledger, dict):
        return None
    checked_any = False
    for fact_id, fact in fact_ledger.items():
        if not isinstance(fact, dict) or str(fact.get("status") or "").lower() != "verified":
            continue
        if _branch_id(fact.get("scope"), "") != branch_id:
            continue
        known = _parse_assignment(str(fact.get("statement") or fact.get("result") or ""))
        if known is None or known[0] != variable:
            continue
        checked_any = True
        difference = _safe_simplify(known[1] - candidate_value)
        if difference is None or getattr(difference, "free_symbols", set()):
            continue
        if not _is_zero(difference):
            return (
                "contradicted",
                f"Claim {variable}={candidate_value} conflicts with verified fact {fact_id}: "
                f"{variable}={known[1]}.",
            )
    if checked_any:
        return "passed", f"Claim {variable}={candidate_value} agrees with scoped verified facts."
    return None


def _parse_assignment(value: str) -> tuple[str, Any] | None:
    match = _ASSIGNMENT_RE.fullmatch(str(value or ""))
    if not match:
        return None
    parsed = _safe_parse(match.group("rhs"))
    if parsed is None:
        return None
    return match.group("lhs"), parsed


def _parse_equation(value: str) -> tuple[Any, Any] | None:
    text = str(value or "").strip()
    if text.count("=") != 1 or "\n" in text or "\r" in text:
        return None
    lhs_raw, rhs_raw = (part.strip() for part in text.split("=", 1))
    lhs = _safe_parse(lhs_raw)
    rhs = _safe_parse(rhs_raw)
    if lhs is None or rhs is None:
        return None
    return lhs, rhs


def _safe_parse(value: str) -> Any:
    text = str(value or "").strip().replace("^", "**")
    if (
        not text
        or len(text) > 256
        or "__" in text
        or not _SAFE_EXPRESSION_RE.fullmatch(text)
        or _FUNCTION_CALL_RE.search(text)
    ):
        return None
    names = set(re.findall(r"\b[A-Za-z_]\w*\b", text))
    local_symbols = {name: sp.Symbol(name) for name in names}
    try:
        return _run_with_timeout(
            lambda: sp.sympify(text, locals=local_symbols, evaluate=True),
            timeout=1.0,
        )
    except Exception:
        return None


def _safe_simplify(value: Any) -> Any:
    try:
        return _run_with_timeout(lambda: sp.simplify(value), timeout=1.0)
    except Exception:
        return None


def _is_zero(value: Any) -> bool:
    if value == 0:
        return True
    try:
        return abs(complex(value.evalf())) <= 1e-9
    except Exception:
        return False


def _branch_id(scope: Any, default: str) -> str:
    if not isinstance(scope, dict):
        return str(default or "").strip()
    return str(scope.get("branch_id") or default or "").strip()


__all__ = ["run_consistency_check"]
