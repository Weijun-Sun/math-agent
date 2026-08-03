from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable, List
from uuid import uuid4

from ..answering import answer_extractor

PROTOCOL_VERSION = "mathmcp/0.1"

MODEL_ACTIONS = {
    "call_tools",
    "submit_answer",
    "submit_step_result",
    "request_reroute",
    "handoff_to_fallback",
    "stop",
}

SYSTEM_ACTIONS = {"finalize", "accept_answer"}

MODEL_ACTION_SCHEMA: Dict[str, Any] = {
    "action": "call_tools | submit_step_result | submit_answer | request_reroute | handoff_to_fallback | stop",
    "tool_calls": [
        {
            "request_id": "t1",
            "tool_name": "registered_tool_name",
            "arguments": {},
        }
    ],
    "conclusions": [
        {
            "part_id": 1,
            "role": "computed | inferred | logical",
            "conclusion_type": "numeric | symbolic | equation_solution | matrix_computation | calculus_computation | logical",
            "content": "mathematical conclusion",
            "statement": "optional theorem statement for proof problems",
            "proof": "optional complete proof for proof problems",
            "tool_ids": [],
            "depends_on": [],
        }
    ],
    "reroute": {"reason": "why current capabilities are insufficient", "capability": "required capability"},
}

CONCLUSION_TYPES_REQUIRING_EVIDENCE = {
    "numeric",
    "symbolic",
    "equation_solution",
    "matrix_computation",
    "calculus_computation",
}

ROUTE_CONCLUSION_TYPE_HINTS = {
    "derivatives_extrema": "calculus_computation",
    "limits_continuity": "calculus_computation",
    "integrals_methods": "calculus_computation",
    "series_convergence": "calculus_computation",
    "linear_system_elimination": "equation_solution",
    "determinant_matrix_ops": "matrix_computation",
    "eigen_diagonalization": "matrix_computation",
    "quadratic_forms_definiteness": "matrix_computation",
    "linear_algebra_symbolic": "matrix_computation",
    "simple_residue": "symbolic",
    "complex_integral_residue": "symbolic",
    "divisibility_congruence": "numeric",
    "crt_inverse_order": "numeric",
    "combinatorial_counting": "numeric",
}


@dataclass
class MathMCPMessage:
    protocol_version: str = PROTOCOL_VERSION
    session_id: str = ""
    message_id: str = ""
    message_type: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class MathMCPActionRequest(MathMCPMessage):
    message_type: str = "action_request"
    action: str = ""
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    conclusions: List[Dict[str, Any]] = field(default_factory=list)
    reroute: Dict[str, Any] | None = None
    step_result: Dict[str, Any] | None = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "protocol_version": self.protocol_version,
            "session_id": self.session_id,
            "message_id": self.message_id,
            "message_type": self.message_type,
            "action": self.action,
            "tool_calls": list(self.tool_calls),
            "conclusions": list(self.conclusions),
            "reroute": dict(self.reroute) if isinstance(self.reroute, dict) else None,
            "step_result": dict(self.step_result) if isinstance(self.step_result, dict) else None,
        }


@dataclass
class ToolEvidence(MathMCPMessage):
    message_type: str = "tool_evidence"
    tool_id: str = ""
    request_id: str = ""
    conclusion_id: str = ""
    status: str = "success"
    source: Dict[str, Any] = field(default_factory=dict)
    result: Any = None
    result_type: str = ""
    domain: str = "real"
    verified: bool = False
    error: str | None = None
    error_type: str = ""
    retryable: bool = False


@dataclass
class MathConclusion(MathMCPMessage):
    message_type: str = "conclusion_update"
    conclusion_id: str = ""
    part_id: int = 1
    role: str = "inferred"
    content: str = ""
    statement: str = ""
    proof: str = ""
    depends_on: List[str] = field(default_factory=list)
    tool_ids: List[str] = field(default_factory=list)
    status: str = "proposed"
    conclusion_type: str = "logical"
    verification_kind: str = "logical"


@dataclass
class MathMCPSolveState(MathMCPMessage):
    message_type: str = "context_snapshot"
    protocol_version: str = PROTOCOL_VERSION
    session_id: str = ""
    phase: str = "initialize"
    problem_resource: Dict[str, Any] = field(default_factory=dict)
    capability_resource: Dict[str, Any] = field(default_factory=dict)
    active_capabilities: List[str] = field(default_factory=list)
    active_tools: List[str] = field(default_factory=list)
    loaded_tools: List[str] = field(default_factory=list)
    loaded_skills: List[str] = field(default_factory=list)
    tool_evidence: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    conclusions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    verified_conclusions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    failed_conclusions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    unresolved_conclusions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    current_phase: str = "initialize"
    max_tool_calls: int = 0
    used_tool_calls: int = 0
    max_reasoning_rounds: int = 0
    used_reasoning_rounds: int = 0
    max_reroutes: int = 0
    used_reroutes: int = 0
    verification_status: str = "pending"
    remaining_budget: Dict[str, int] = field(default_factory=dict)


@dataclass
class MathMCPProtocolError:
    error_code: str
    message: str
    recoverable: bool = True
    suggested_action: str = ""
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "message_type": "protocol_error",
            "error_code": self.error_code,
            "message": self.message,
            "recoverable": self.recoverable,
            "suggested_action": self.suggested_action,
            "details": self.details,
        }


def new_protocol_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


def canonical_action(action: str) -> str:
    text = str(action or "").strip().lower()
    aliases = {
        "call_tool": "call_tools",
        "submit_candidate": "submit_answer",
    }
    return aliases.get(text, text)


def extract_json_object(text: str) -> Any:
    return answer_extractor.extract_json_object(text)


def normalize_policy_action(data: Dict[str, Any], tool_requests: List[Dict[str, Any]]) -> str:
    action = canonical_action(str(data.get("action") or ""))
    if action in {"call_tools", "submit_step_result", "submit_answer", "request_reroute", "handoff_to_fallback", "stop"}:
        return action
    if data.get("reroute_request"):
        return "request_reroute"
    if tool_requests:
        return "call_tools"
    candidate_answer = data.get("candidate_answer")
    if candidate_answer not in (None, "", [], {}):
        return "submit_answer"
    status = str(data.get("status") or "").strip().lower()
    if status == "blocked":
        return "stop"
    if status == "complete":
        return "submit_answer"
    return "stop"


def build_action_request(
    data: Dict[str, Any],
    *,
    session_id: str = "",
    message_id: str = "",
) -> MathMCPActionRequest:
    """Wrap the model action body in a host-owned MathMCP envelope."""

    raw_tool_calls = data.get("tool_calls")
    if not isinstance(raw_tool_calls, list):
        raw_tool_calls = data.get("tool_requests")
    tool_calls: List[Dict[str, Any]] = []
    for index, item in enumerate(raw_tool_calls if isinstance(raw_tool_calls, list) else [], start=1):
        if not isinstance(item, dict):
            continue
        tool_name = str(item.get("tool_name") or item.get("name") or "").strip()
        arguments = item.get("arguments")
        tool_calls.append(
            {
                "request_id": str(item.get("request_id") or item.get("id") or f"tool_{index}"),
                "tool_name": tool_name,
                "arguments": arguments if isinstance(arguments, dict) else arguments,
            }
        )

    raw_conclusions = data.get("conclusions")
    conclusions: List[Dict[str, Any]] = []
    for index, item in enumerate(raw_conclusions if isinstance(raw_conclusions, list) else [], start=1):
        if not isinstance(item, dict):
            continue
        try:
            part_id = int(item.get("part_id") or index)
        except (TypeError, ValueError):
            part_id = index
        raw_tool_ids = item.get("tool_ids")
        raw_dependencies = item.get("depends_on")
        conclusions.append(
            {
                "conclusion_id": str(item.get("conclusion_id") or "").strip(),
                "part_id": part_id,
                "role": str(item.get("role") or "").strip().lower(),
                "conclusion_type": normalize_conclusion_type(item.get("conclusion_type")) or "logical",
                "content": str(item.get("content") or item.get("proof") or "").strip(),
                "statement": str(item.get("statement") or "").strip(),
                "proof": str(item.get("proof") or item.get("content") or "").strip(),
                "tool_ids": [str(ref).strip() for ref in raw_tool_ids if str(ref).strip()]
                if isinstance(raw_tool_ids, list)
                else [],
                "depends_on": [str(ref).strip() for ref in raw_dependencies if str(ref).strip()]
                if isinstance(raw_dependencies, list)
                else [],
            }
        )

    reroute = data.get("reroute")
    if not isinstance(reroute, dict):
        reroute = data.get("reroute_request")
    step_result = data.get("step_result")
    if not isinstance(step_result, dict):
        step_result = None
    return MathMCPActionRequest(
        session_id=str(session_id or ""),
        message_id=str(message_id or new_protocol_id("action")),
        action=canonical_action(data.get("action")),
        tool_calls=tool_calls,
        conclusions=conclusions,
        reroute=dict(reroute) if isinstance(reroute, dict) else None,
        step_result=dict(step_result) if isinstance(step_result, dict) else None,
    )


def normalize_conclusion_type(value: Any) -> str:
    text = str(value or "").strip().lower()
    aliases = {
        "number": "numeric",
        "numbers": "numeric",
        "numeric_sequence": "numeric",
        "symbolic_expression": "symbolic",
        "expression": "symbolic",
        "equation": "equation_solution",
        "equation_system": "equation_solution",
        "matrix": "matrix_computation",
        "linear_algebra": "matrix_computation",
        "calculus": "calculus_computation",
        "proof": "logical",
        "reasoning": "logical",
    }
    text = aliases.get(text, text)
    if text in CONCLUSION_TYPES_REQUIRING_EVIDENCE or text == "logical":
        return text
    return ""


def route_conclusion_type_hint(route_subfield: str) -> str:
    return normalize_conclusion_type(ROUTE_CONCLUSION_TYPE_HINTS.get(route_subfield, ""))


def infer_conclusion_type(
    conclusion: str,
    evidence: str = "",
    *,
    route_subfield: str = "",
    answer_type: str = "",
) -> str:
    explicit = normalize_conclusion_type(answer_type)
    if explicit:
        return explicit

    route_hint = route_conclusion_type_hint(route_subfield)
    if route_hint:
        return route_hint

    text = " ".join(part for part in (conclusion, evidence) if part).strip().lower()
    if not text:
        return "logical"

    if any(token in text for token in ("matrix", "determinant", "rank", "trace", "eigen", "eigenvalue", "eigenvector", "hessian")):
        return "matrix_computation"
    if any(
        token in text
        for token in (
            "limit",
            "derivative",
            "integral",
            "taylor",
            "series",
            "critical point",
            "critical points",
            "extremum",
            "minimum",
            "maximum",
            "saddle",
        )
    ):
        return "calculus_computation"
    if any(token in text for token in ("solution", "root", "roots", "equation", "solve", "no solution")):
        return "equation_solution"
    if any(token in text for token in ("\\frac", "\\sum", "\\int", "\\ln", "\\sin", "\\cos", "\\tan", "=", "<", ">")):
        return "symbolic"
    return "logical"


def evidence_token_matches_tool(token: str, tool_name: str) -> bool:
    token = str(token or "").strip().lower()
    tool_name = str(tool_name or "").strip().lower()
    if not token or not tool_name:
        return False
    if token == tool_name or token in tool_name or tool_name in token:
        return True
    token_parts = [part for part in token.split("_") if part]
    tool_parts = [part for part in tool_name.split("_") if part]
    if not token_parts or not tool_parts:
        return False
    if token_parts[-1] in tool_parts or tool_parts[-1] in token_parts:
        return True
    token_family = token_parts[-1]
    if token_family in {"integral", "derivative", "limit"}:
        return any(token_family in part for part in tool_parts)
    return False


def has_valid_tool_evidence(
    tool_ids: Iterable[str],
    tool_evidence: Dict[str, Dict[str, Any]] | List[Dict[str, Any]],
) -> bool:
    ref_set = {str(ref).strip() for ref in tool_ids if str(ref).strip()}
    if not ref_set:
        return False

    evidence_map: Dict[str, Dict[str, Any]] = {}
    if isinstance(tool_evidence, dict):
        evidence_map = {str(key): value for key, value in tool_evidence.items() if isinstance(value, dict)}
    else:
        for item in tool_evidence or []:
            if not isinstance(item, dict):
                continue
            tool_id = str(item.get("tool_id") or item.get("id") or item.get("request_id") or "").strip()
            if tool_id:
                evidence_map[tool_id] = item

    for ref in ref_set:
        evidence_record = evidence_map.get(ref)
        if not isinstance(evidence_record, dict):
            return False
        if str(evidence_record.get("status") or "").strip().lower() != "success":
            return False
    return True


def build_tool_evidence(
    *,
    request_id: str,
    conclusion_id: str = "",
    source: Dict[str, Any] | None = None,
    status: str = "success",
    result: Any = None,
    result_type: str = "",
    verified: bool = False,
    error: str | None = None,
    error_type: str = "",
    retryable: bool = False,
    tool_id: str | None = None,
) -> ToolEvidence:
    return ToolEvidence(
        tool_id=tool_id or new_protocol_id("tool"),
        request_id=request_id,
        conclusion_id=conclusion_id,
        status=status,
        source=dict(source or {}),
        result=result,
        result_type=result_type,
        verified=verified,
        error=error,
        error_type=error_type,
        retryable=retryable,
    )


def build_conclusion(
    *,
    part_id: int,
    content: str,
    conclusion_type: str = "logical",
    role: str = "inferred",
    depends_on: Iterable[str] | None = None,
    tool_ids: Iterable[str] | None = None,
    status: str = "proposed",
    verification_kind: str = "",
    conclusion_id: str | None = None,
) -> MathConclusion:
    normalized_type = normalize_conclusion_type(conclusion_type) or "logical"
    normalized_role = str(role or "").strip().lower() or ("computed" if normalized_type != "logical" else "inferred")
    normalized_verification = str(verification_kind or normalized_type or "logical").strip().lower()
    return MathConclusion(
        conclusion_id=conclusion_id or new_protocol_id("conclusion"),
        part_id=int(part_id or 1),
        role=normalized_role,
        content=str(content or "").strip(),
        depends_on=[str(item).strip() for item in depends_on or [] if str(item).strip()],
        tool_ids=[str(item).strip() for item in tool_ids or [] if str(item).strip()],
        status=str(status or "proposed").strip().lower(),
        conclusion_type=normalized_type,
        verification_kind=normalized_verification,
    )


def validate_conclusion(conclusion: Dict[str, Any], state: Dict[str, Any] | MathMCPSolveState) -> bool:
    if not isinstance(conclusion, dict):
        return False

    role = str(conclusion.get("role") or "").strip().lower()
    if role == "given":
        return True

    if isinstance(state, MathMCPSolveState):
        tool_evidence = state.tool_evidence
        conclusions = state.conclusions
    else:
        tool_evidence = state.get("tool_evidence", {}) if isinstance(state, dict) else {}
        conclusions = state.get("conclusions", {}) if isinstance(state, dict) else {}

    if role == "computed":
        tool_ids = [str(item).strip() for item in conclusion.get("tool_ids", []) if str(item).strip()]
        return not tool_ids or has_valid_tool_evidence(tool_ids, tool_evidence)

    if role == "inferred":
        dependencies = [str(item).strip() for item in conclusion.get("depends_on", []) if str(item).strip()]
        if not dependencies:
            return False
        verified_ids = set()
        if isinstance(conclusions, dict):
            for key, value in conclusions.items():
                if isinstance(value, dict) and str(value.get("status") or "").strip().lower() in {"verified", "complete"}:
                    verified_ids.add(str(key))
                    if value.get("conclusion_id"):
                        verified_ids.add(str(value.get("conclusion_id")))
                    if value.get("part_id") is not None:
                        verified_ids.add(str(value.get("part_id")))
        return all(dep in verified_ids for dep in dependencies)

    if normalize_conclusion_type(conclusion.get("conclusion_type")) == "logical":
        return True
    return False


def route_after_policy(action: str) -> str:
    action = canonical_action(action)
    if action == "call_tools":
        return "tool_executor"
    if action == "request_reroute":
        return "route"
    if action == "submit_answer":
        return "evidence_gate"
    return "repair"


def route_after_verification(
    verification_status: str,
    *,
    remaining_reasoning_rounds: int,
    remaining_reroutes: int,
) -> str:
    if verification_status == "passed":
        return "answer_compile"
    if remaining_reasoning_rounds > 0:
        return "repair"
    if remaining_reroutes > 0:
        return "route"
    return "best_effort_finalize"


def remaining_budget(state: Dict[str, Any]) -> Dict[str, int]:
    return {
        "tool_calls": max(0, int(state.get("max_tool_calls", 0)) - int(state.get("used_tool_calls", 0))),
        "reasoning_rounds": max(0, int(state.get("max_reasoning_rounds", 0)) - int(state.get("used_reasoning_rounds", 0))),
        "reroutes": max(0, int(state.get("max_reroutes", 0)) - int(state.get("used_reroutes", 0))),
    }


def consume_budget(state: Dict[str, Any], key: str, amount: int = 1) -> Dict[str, Any]:
    new_state = dict(state or {})
    amount = max(0, int(amount))
    if amount <= 0:
        return new_state
    used_key = f"used_{key}"
    max_key = f"max_{key}"
    new_state[used_key] = min(int(new_state.get(max_key, 0)), int(new_state.get(used_key, 0)) + amount)
    new_state["remaining_budget"] = remaining_budget(new_state)
    return new_state


def evidence_gate(
    *,
    route_required_evidence: List[str],
    tool_feedback: List[Dict[str, Any]] | None = None,
    policy_artifact: Dict[str, Any] | None = None,
    conclusions: List[Dict[str, Any]] | None = None,
    tool_evidence: Dict[str, Dict[str, Any]] | List[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    summary = {"executed_tools": [], "successful_tools": [], "failed_tools": []}
    for item in tool_feedback or []:
        if not isinstance(item, dict):
            continue
        tool_name = str(item.get("tool_name") or "").strip()
        if not tool_name:
            continue
        summary["executed_tools"].append(tool_name)
        if str(item.get("status") or "").strip().lower() == "success":
            summary["successful_tools"].append(tool_name)
        else:
            summary["failed_tools"].append(tool_name)
    for key in summary:
        summary[key] = list(dict.fromkeys(summary[key]))

    if conclusions is None:
        if isinstance(policy_artifact, dict) and isinstance(policy_artifact.get("conclusions"), list):
            conclusions = policy_artifact.get("conclusions")
        else:
            conclusions = []

    conclusion_checks: List[Dict[str, Any]] = []
    satisfied: List[str] = []
    missing: List[str] = []
    conclusion_level_blocked = False
    route_required_evidence = list(dict.fromkeys(route_required_evidence or []))
    tool_evidence_count = len(tool_evidence or {}) if isinstance(tool_evidence, dict) else len(tool_evidence or [])

    verified_conclusion_ids = set()
    if isinstance(policy_artifact, dict):
        verified_entries = policy_artifact.get("verified_conclusions", [])
        if isinstance(verified_entries, list):
            for item in verified_entries:
                if not isinstance(item, dict):
                    continue
                for key in ("conclusion_id", "part_id", "id"):
                    value = item.get(key)
                    if value not in (None, "", []):
                        verified_conclusion_ids.add(str(value))

    for index, item in enumerate(conclusions or [], start=1):
        if not isinstance(item, dict):
            continue
        conclusion = str(item.get("content") or "").strip()
        evidence = str(item.get("evidence") or "").strip()
        role = str(item.get("role") or "").strip().lower()
        conclusion_type = normalize_conclusion_type(item.get("conclusion_type")) or infer_conclusion_type(
            conclusion,
            evidence,
            route_subfield=str(item.get("route_subfield") or ""),
            answer_type=str(item.get("answer_type") or ""),
        )
        part_id = int(item.get("part_id") or index)
        conclusion_id = str(item.get("conclusion_id") or item.get("id") or part_id)

        if role == "given":
            conclusion_checks.append(
                {
                    "part_id": part_id,
                    "conclusion_id": conclusion_id,
                    "role": "given",
                    "conclusion_type": conclusion_type or "logical",
                    "requires_evidence": False,
                    "required": [],
                    "satisfied": [],
                    "missing": [],
                }
            )
            continue

        if role == "inferred":
            deps = [str(dep).strip() for dep in item.get("depends_on", []) if str(dep).strip()]
            dep_ok = bool(deps) and all(dep in verified_conclusion_ids for dep in deps)
            conclusion_checks.append(
                {
                    "part_id": part_id,
                    "conclusion_id": conclusion_id,
                    "role": "inferred",
                    "conclusion_type": conclusion_type or "logical",
                    "requires_evidence": False,
                    "required": [],
                    "satisfied": deps if dep_ok else [],
                    "missing": [] if dep_ok else deps,
                }
            )
            if not dep_ok:
                missing.extend(deps)
                conclusion_level_blocked = True
            continue

        if conclusion_type == "logical":
            conclusion_checks.append(
                {
                    "part_id": part_id,
                    "conclusion_id": conclusion_id,
                    "role": "logical",
                    "conclusion_type": "logical",
                    "requires_evidence": False,
                    "required": [],
                    "satisfied": [],
                    "missing": [],
                }
            )
            continue

        tool_ids = [str(ref).strip() for ref in item.get("tool_ids", []) if str(ref).strip()]
        conclusion_required = list(tool_ids or route_required_evidence)
        conclusion_satisfied: List[str] = []
        if tool_ids and has_valid_tool_evidence(tool_ids, tool_evidence or {}):
            conclusion_satisfied = list(tool_ids)
        elif route_required_evidence:
            for token in route_required_evidence:
                if any(evidence_token_matches_tool(token, tool) for tool in summary["successful_tools"] + summary["executed_tools"]):
                    conclusion_satisfied.append(token)
        conclusion_missing = [token for token in conclusion_required if token not in conclusion_satisfied]
        conclusion_checks.append(
            {
                "part_id": part_id,
                "conclusion_id": conclusion_id,
                "role": "computed",
                "conclusion_type": conclusion_type,
                "requires_evidence": True,
                "required": conclusion_required,
                "satisfied": conclusion_satisfied,
                "missing": conclusion_missing,
            }
        )
        if conclusion_satisfied:
            satisfied.extend(conclusion_satisfied)
        if conclusion_missing:
            missing.extend(conclusion_missing)
            conclusion_level_blocked = True

    if not conclusions and route_required_evidence:
        for token in route_required_evidence:
            if any(evidence_token_matches_tool(token, tool) for tool in summary["successful_tools"] + summary["executed_tools"]):
                satisfied.append(token)
        missing = [token for token in route_required_evidence if token not in satisfied]
        conclusion_level_blocked = bool(missing)

    blocked = bool(missing) or conclusion_level_blocked
    return {
        "blocked": blocked,
        "required": route_required_evidence,
        "satisfied": list(dict.fromkeys(satisfied)),
        "missing": list(dict.fromkeys(missing)),
        "conclusions": conclusion_checks,
        "summary": summary,
        "tool_evidence_count": tool_evidence_count,
    }


__all__ = [
    "PROTOCOL_VERSION",
    "MODEL_ACTIONS",
    "MODEL_ACTION_SCHEMA",
    "SYSTEM_ACTIONS",
    "CONCLUSION_TYPES_REQUIRING_EVIDENCE",
    "ROUTE_CONCLUSION_TYPE_HINTS",
    "MathMCPMessage",
    "MathMCPActionRequest",
    "ToolEvidence",
    "MathConclusion",
    "MathMCPSolveState",
    "MathMCPProtocolError",
    "new_protocol_id",
    "canonical_action",
    "extract_json_object",
    "normalize_policy_action",
    "build_action_request",
    "normalize_conclusion_type",
    "route_conclusion_type_hint",
    "infer_conclusion_type",
    "evidence_token_matches_tool",
    "has_valid_tool_evidence",
    "build_tool_evidence",
    "build_conclusion",
    "validate_conclusion",
    "route_after_policy",
    "route_after_verification",
    "remaining_budget",
    "consume_budget",
    "evidence_gate",
]
