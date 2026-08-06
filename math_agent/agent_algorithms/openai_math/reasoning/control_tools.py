from __future__ import annotations

from copy import deepcopy
from collections.abc import Iterable
from typing import Any, Callable


CONTROL_TOOL_NAMES = frozenset(
    {
        "submit_answer",
        "submit_step_result",
        "request_reroute",
    }
)


def submit_answer(final_answer: str, tool_ids: list[str] | None = None) -> dict[str, Any]:
    """Build the terminal action produced by the submit-answer control tool."""

    answer = str(final_answer or "").strip()
    if not answer:
        raise ValueError("final_answer must be a non-empty string")
    evidence_ids = _clean_string_list(tool_ids)
    return {
        "action": "submit_answer",
        "tool_calls": [],
        "conclusions": [
            {
                "part_id": 1,
                "role": "computed" if evidence_ids else "logical",
                "conclusion_type": "logical",
                "content": answer,
                "proof": answer,
                "tool_ids": evidence_ids,
                "depends_on": [],
            }
        ],
        "reroute": None,
    }


def submit_step_result(
    step_id: str,
    result: str,
    status: str,
    proof_artifact: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Commit the result of exactly the currently exposed planned step."""

    current_step_id = str(step_id or "").strip()
    local_result = str(result or "").strip()
    local_status = str(status or "").strip().lower()
    if not current_step_id:
        raise ValueError("step_id must identify the currently exposed planned step")
    if not local_result:
        raise ValueError("result must be a non-empty local conclusion")
    if local_status not in {"success", "blocked"}:
        raise ValueError("status must be success or blocked")
    return {
        "action": "submit_step_result",
        "tool_calls": [],
        "conclusions": [],
        "step_result": {
            "step_id": current_step_id,
            "result": local_result,
            "status": local_status,
        },
        "proof_artifact": _normalize_proof_artifact(proof_artifact),
        "reroute": None,
    }


def request_reroute(
    capability: str,
    reason: str,
    tool_name: str = "",
) -> dict[str, Any]:
    """Build a request for the host to select a more suitable tool route."""

    requested_capability = str(capability or "").strip()
    reroute_reason = str(reason or "").strip()
    requested_tool = str(tool_name or "").strip()
    if not requested_capability and not requested_tool:
        raise ValueError("capability or tool_name must be provided")
    if not reroute_reason:
        raise ValueError("reason must be a non-empty string")
    return {
        "action": "request_reroute",
        "tool_calls": [],
        "conclusions": [],
        "reroute": {
            "capability": requested_capability,
            "reason": reroute_reason,
            "tool_name": requested_tool,
        },
    }


_CONTROL_TOOL_SCHEMAS: tuple[dict[str, Any], ...] = (
    {
        "type": "function",
        "function": {
            "name": "submit_step_result",
            "description": (
                "Trigger this only after the currently exposed current_step is solved. Commit "
                "exactly that step by copying its exact step_id. Use success only when the "
                "step has a reusable local conclusion; use blocked only when the current path "
                "or prerequisites cannot complete it and a new complete plan is needed. "
                "Forbidden: a future or completed step, a final answer, multiple steps, or "
                "the full solution path."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "step_id": {
                        "type": "string",
                        "description": "The exact step_id shown in current_step. Never use a future, completed, or guessed step ID.",
                    },
                    "result": {
                        "type": "string",
                        "description": (
                            "The complete reusable result for only the current step. For a proof-like step, "
                            "include the actual derivation, definitions, case checks, and conclusion needed "
                            "for independent review; never replace them with a summary such as 'the claim "
                            "is proved'. For a computation step, include the equations or counting argument "
                            "required by the current success criteria; a bare value is sufficient only when "
                            "it is already bound to deterministic evidence available to the verifier."
                        ),
                    },
                    "status": {
                        "type": "string",
                        "enum": ["success", "blocked"],
                        "description": "success means the current step is complete; blocked requests a new complete plan.",
                    },
                    "proof_artifact": {
                        "type": "object",
                        "description": (
                            "Optional structured proof artifact for a proof step. Copy only claims "
                            "actually established for the current step; unresolved_obligations must "
                            "list anything still open."
                        ),
                        "properties": {
                            "main_claim": {"type": "string"},
                            "assumptions": {"type": "array", "items": {"type": "string"}},
                            "supporting_claims": {"type": "array", "items": {"type": "string"}},
                            "argument_steps": {"type": "array", "items": {"type": "string"}},
                            "used_fact_ids": {"type": "array", "items": {"type": "string"}},
                            "evidence_ids": {"type": "array", "items": {"type": "string"}},
                            "case_coverage": {"type": "array", "items": {"type": "string"}},
                            "unresolved_obligations": {"type": "array", "items": {"type": "string"}},
                            "obligation_type": {"type": "string"},
                            "quantifier": {"type": "string"},
                        },
                        "additionalProperties": False,
                    },
                },
                "required": ["step_id", "result", "status"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "submit_answer",
            "description": "Submit the complete final answer after the entire problem has been solved.",
            "parameters": {
                "type": "object",
                "properties": {
                    "final_answer": {
                        "type": "string",
                        "description": "The complete answer that can be returned directly to the judge.",
                    },
                    "tool_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "IDs of tool results directly supporting the final answer.",
                    },
                },
                "required": ["final_answer"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "request_reroute",
            "description": "Ask the host to activate a more suitable registered math tool.",
            "parameters": {
                "type": "object",
                "properties": {
                    "capability": {
                        "type": "string",
                        "description": "The mathematical capability required for the next step.",
                    },
                    "reason": {
                        "type": "string",
                        "description": "Why the currently active tools cannot complete the next step.",
                    },
                    "tool_name": {
                        "type": "string",
                        "description": "Exact registered tool name when it is known.",
                    },
                },
                "required": ["capability", "reason"],
                "additionalProperties": False,
            },
        },
    },
)


def control_tool_schemas(names: Iterable[str] | None = None) -> list[dict[str, Any]]:
    """Return fresh OpenAI-compatible schemas for all host control tools."""

    selected = CONTROL_TOOL_NAMES if names is None else {
        str(name or "").strip() for name in names
    }
    return deepcopy(
        [
            schema
            for schema in _CONTROL_TOOL_SCHEMAS
            if str(schema.get("function", {}).get("name") or "") in selected
        ]
    )


def is_control_tool(name: str) -> bool:
    return str(name or "").strip() in CONTROL_TOOL_NAMES


def control_action_from_call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Validate one native control Tool Call and convert it to a host action."""

    tool_name = str(name or "").strip()
    handler = _CONTROL_TOOL_HANDLERS.get(tool_name)
    if handler is None:
        raise ValueError(f"unknown control tool: {tool_name}")
    if not isinstance(arguments, dict):
        raise ValueError("control tool arguments must be an object")
    try:
        return handler(**arguments)
    except TypeError as exc:
        raise ValueError(f"invalid arguments for {tool_name}: {exc}") from exc


def _clean_string_list(values: list[str] | None) -> list[str]:
    return list(dict.fromkeys(str(value).strip() for value in values or [] if str(value).strip()))


def _normalize_proof_artifact(value: dict[str, Any] | None) -> dict[str, Any]:
    """Keep the optional proof payload bounded and mechanically inspectable."""

    if not isinstance(value, dict):
        return {}
    result: dict[str, Any] = {}
    scalar_fields = {"main_claim", "obligation_type", "quantifier"}
    list_fields = {
        "assumptions", "supporting_claims", "argument_steps", "used_fact_ids",
        "evidence_ids", "case_coverage", "unresolved_obligations",
    }
    for key in scalar_fields:
        text = str(value.get(key) or "").strip()
        if text:
            result[key] = text
    for key in list_fields:
        raw = value.get(key, [])
        if isinstance(raw, str):
            raw = [raw]
        if isinstance(raw, list):
            values = list(dict.fromkeys(str(item).strip() for item in raw if str(item).strip()))
            if values:
                result[key] = values
    return result


_CONTROL_TOOL_HANDLERS: dict[str, Callable[..., dict[str, Any]]] = {
    "submit_answer": submit_answer,
    "submit_step_result": submit_step_result,
    "request_reroute": request_reroute,
}


__all__ = [
    "CONTROL_TOOL_NAMES",
    "control_action_from_call",
    "control_tool_schemas",
    "is_control_tool",
    "request_reroute",
    "submit_answer",
    "submit_step_result",
]
