from __future__ import annotations

from copy import deepcopy
from collections.abc import Iterable
from typing import Any, Callable


CONTROL_TOOL_NAMES = frozenset(
    {
        "submit_answer",
        "submit_step_result",
    }
)


def submit_answer(final_answer: str, tool_ids: list[str] | None = None) -> dict[str, Any]:
    """构建提交答案控制工具生成的终止动作。"""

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
    """精确提交当前已暴露规划步骤的结果。"""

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
) -> dict[str, Any]:
    """构建请求，让宿主选择更合适的 Skill 路由。"""

    requested_capability = str(capability or "").strip()
    reroute_reason = str(reason or "").strip()
    if not requested_capability:
        raise ValueError("capability must be a non-empty string")
    if not reroute_reason:
        raise ValueError("reason must be a non-empty string")
    return {
        "action": "request_reroute",
        "tool_calls": [],
        "conclusions": [],
        "reroute": {
            "capability": requested_capability,
            "reason": reroute_reason,
        },
    }


_CONTROL_TOOL_SCHEMAS: tuple[dict[str, Any], ...] = (
    {
        "type": "function",
        "function": {
            "name": "submit_step_result",
            "description": (
                "只提交当前活动步骤，提交后停止处理该步骤。必须提供准确的 step_id、非空 result 和 status。"
                "仅当步骤成功标准已经满足时使用 success；只有当前前提或方法无法完成步骤时才使用 blocked。"
                "若这是计划中的最后一步，result 应包含该步骤要求的完整数学解答；系统稍后会整理并提交最终答案。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "step_id": {
                        "type": "string",
                        "description": "必填。原样复制当前活动步骤的准确 step_id。",
                    },
                    "result": {
                        "type": "string",
                        "description": (
                            "必填。给出当前活动步骤要求的完整结果，包括成功标准所需的证明或计算。"
                            "最后一步可以包含完整解答，但不要在这里进行最终答案格式整理。"
                        ),
                    },
                    "status": {
                        "type": "string",
                        "enum": ["success", "blocked"],
                        "description": "必填。success 表示完成当前步骤；blocked 表示报告一个准确的局部阻塞点。",
                    },
                    "proof_artifact": {
                        "type": "object",
                        "description": (
                            "可选的证明结构。只能包含已建立的命题，并列出所有尚未完成的义务。"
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
            "description": "整道题已经完成后，提交完整最终答案。",
            "parameters": {
                "type": "object",
                "properties": {
                    "final_answer": {
                        "type": "string",
                        "description": "可以直接返回给评测方的完整答案。",
                    },
                    "tool_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "直接支持最终答案的工具结果编号。",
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
            "description": "请求系统选择更合适的数学 Skill 路由。",
            "parameters": {
                "type": "object",
                "properties": {
                    "capability": {
                        "type": "string",
                        "description": "下一步所需的数学能力。",
                    },
                    "reason": {
                        "type": "string",
                        "description": "说明当前数学能力路由为何不合适。",
                    },
                },
                "required": ["capability", "reason"],
                "additionalProperties": False,
            },
        },
    },
)


def control_tool_schemas(names: Iterable[str] | None = None) -> list[dict[str, Any]]:
    """为全部宿主控制工具返回原生 tools schema。"""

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


# 对外暴露的 schema 使用清晰的中文描述；历史 schema 保留在文件内仅供旧数据读取，
# 不再直接发送给主控模型。
def control_tool_schemas(names: Iterable[str] | None = None) -> list[dict[str, Any]]:
    selected = CONTROL_TOOL_NAMES if names is None else {
        str(name or "").strip() for name in names
    }
    schemas = {
        "submit_step_result": {
            "type": "function",
            "function": {
                "name": "submit_step_result",
                "description": (
                    "当前步骤已经完成或明确受阻时调用。只能提交当前 step_id 的一个局部结论；"
                    "success 表示满足成功标准，blocked 表示存在具体缺口。不得提交猜想、后续步骤或整题答案。"
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "step_id": {"type": "string", "description": "必填，必须与当前暴露的步骤 ID 完全一致。"},
                        "result": {"type": "string", "description": "必填，给出完整局部结论、推导/计算依据或缺口说明。"},
                        "status": {
                            "type": "string",
                            "enum": ["success", "blocked"],
                            "description": "必填，success=达到成功标准；blocked=有明确未解决缺口。",
                        },
                        "proof_artifact": {
                            "type": "object",
                            "description": "可选，记录主张、假设、论证步骤、证据和未完成义务。",
                            "additionalProperties": False,
                        },
                    },
                    "required": ["step_id", "result", "status"],
                    "additionalProperties": False,
                },
            },
        },
        "submit_answer": {
            "type": "function",
            "function": {
                "name": "submit_answer",
                "description": (
                    "仅在全部步骤完成、最终校验通过且没有未解决义务时调用。"
                    "final_answer 必须是给评测方的完整数学答案。"
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "final_answer": {
                            "type": "string",
                            "description": "必填，完整且可独立检查的最终数学答案，不要写状态或工具请求。",
                        },
                        "tool_ids": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "可选，只填写直接支撑答案且已经验证的工具结果 ID。",
                        },
                    },
                    "required": ["final_answer"],
                    "additionalProperties": False,
                },
            },
        },
    }
    return deepcopy([schemas[name] for name in selected if name in schemas])


def is_control_tool(name: str) -> bool:
    return str(name or "").strip() in CONTROL_TOOL_NAMES


def control_action_from_call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """校验一个原生控制工具调用并将其转换为宿主动作。"""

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
    """使可选证明载荷保持有界且可机械检查。"""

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
