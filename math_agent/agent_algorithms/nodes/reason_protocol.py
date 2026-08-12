"""推理动作协议。

这个文件统一处理三件事：

1. 模型动作错误定义；
2. 动作合法性校验；
3. 模型输出到 ``ActionRequest`` 的解析。

它原本分散在多个小文件里，现在收成一个，便于节点侧直接引用。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, Set

from . import reason_actions as actions


ERROR_CODES: tuple[str, ...] = (
    "PROTOCOL_PARSE_ERROR",
    "INVALID_ACTION",
    "ACTION_NOT_ALLOWED",
    "RESOURCE_NOT_FOUND",
    "TOOL_NOT_FOUND",
    "TOOL_NOT_ACTIVE",
    "INVALID_ARGUMENTS",
    "TOOL_EXECUTION_FAILED",
    "TOOL_RESULT_MISSING",
    "TOOL_DUPLICATE_FAILED_REQUEST",
    "TOOL_EVIDENCE_INVALID",
    "EVIDENCE_NOT_COMMITTED",
    "MISSING_REQUIRED_EVIDENCE",
    "CONCLUSION_DEPENDENCY_FAILED",
    "CONCLUSION_VERIFICATION_FAILED",
    "BUDGET_EXHAUSTED",
    "REROUTE_REQUIRED",
    "FINALIZATION_REJECTED",
    "HARNESS_INVARIANT_VIOLATION",
)

ALLOWED_ACTIONS: Set[str] = {
    "call_tools",
    "submit_step_result",
    "submit_answer",
    "request_reroute",
    "stop",
}

_PROTOCOL_PLACEHOLDER_MARKERS = (
    "protocol repair",
    "no mathematical claim",
    "no new mathematical claim",
    "repair response submitted",
    "awaiting proper task context",
    "awaiting task context",
)


@dataclass
class ActionError:
    error_code: str
    message: str
    recoverable: bool = True
    suggested_action: str = ""
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error_code": self.error_code,
            "message": self.message,
            "recoverable": self.recoverable,
            "suggested_action": self.suggested_action,
            "details": dict(self.details),
        }


def build_error(
    error_code: str,
    message: str,
    *,
    recoverable: bool = True,
    suggested_action: str = "",
    **details: Any,
) -> ActionError:
    return ActionError(
        error_code=error_code,
        message=message,
        recoverable=recoverable,
        suggested_action=suggested_action,
        details=dict(details),
    )


def validate_action(action: str, allowed_actions: Iterable[str] | None = None):
    allowed = set(allowed_actions) if allowed_actions is not None else ALLOWED_ACTIONS
    normalized = str(action or "").strip().lower()
    if normalized not in allowed:
        return build_error(
            "INVALID_ACTION",
            f"当前阶段不允许动作“{action}”。",
            recoverable=True,
            suggested_action="选择当前允许的动作",
        )
    return None


def validate_action_request(
    request: actions.ActionRequest,
    *,
    active_tools: Iterable[str] | None = None,
    available_tools: Iterable[str] | None = None,
    remaining_tool_calls: int | None = None,
    allowed_actions: Iterable[str] | None = None,
):
    action_error = validate_action(request.action, allowed_actions)
    if action_error is not None:
        return action_error

    if request.action == "call_tools":
        if not request.tool_calls:
            return build_error(
                "INVALID_ARGUMENTS",
                "调用工具动作至少需要包含一个工具调用。",
                recoverable=True,
                suggested_action="修复动作请求",
            )
        if remaining_tool_calls is not None and remaining_tool_calls <= 0:
            return build_error(
                "BUDGET_EXHAUSTED",
                "当前步骤的工具调用预算已经耗尽。",
                recoverable=False,
                suggested_action="提交最终答案",
            )
        if remaining_tool_calls is not None and len(request.tool_calls) > remaining_tool_calls:
            return build_error(
                "BUDGET_EXHAUSTED",
                f"本轮请求了 {len(request.tool_calls)} 个工具，但只剩 {remaining_tool_calls} 次调用预算。",
                recoverable=True,
                suggested_action="减少本轮工具调用数量",
            )
        active = {str(name).strip() for name in active_tools or [] if str(name).strip()}
        available = {str(name).strip() for name in available_tools or [] if str(name).strip()}
        for call in request.tool_calls:
            tool_name = str(call.get("tool_name") or "").strip()
            if not tool_name:
                return build_error(
                    "INVALID_ARGUMENTS",
                    "工具调用缺少工具名称。",
                    recoverable=True,
                    suggested_action="修复动作请求",
                )
            if not isinstance(call.get("arguments"), dict):
                return build_error(
                    "INVALID_ARGUMENTS",
                    f"工具“{tool_name}”的调用参数必须是对象。",
                    recoverable=True,
                    suggested_action="修复动作请求",
                )
            if available_tools is not None and tool_name not in available:
                return build_error(
                    "TOOL_NOT_FOUND",
                    f"运行环境没有注册工具“{tool_name}”。",
                    recoverable=False,
                    suggested_action="进入备用求解",
                    tool_name=tool_name,
                )
            enforce_active_whitelist = available_tools is not None or bool(active)
            if enforce_active_whitelist and tool_name not in active:
                return build_error(
                    "TOOL_NOT_ACTIVE",
                    f"工具“{tool_name}”当前没有为本题启用。",
                    recoverable=True,
                    suggested_action="请求重新路由",
                    tool_name=tool_name,
                )

    if request.action == "submit_answer":
        usable_conclusions = [
            conclusion for conclusion in request.conclusions if str(conclusion.get("content") or "").strip()
        ]
        if not usable_conclusions:
            return build_error(
                "INVALID_ARGUMENTS",
                "提交最终答案时至少需要一个非空结论。",
                recoverable=True,
                suggested_action="修复动作请求",
            )

    if request.action == "submit_step_result":
        step_result = request.step_result if isinstance(request.step_result, dict) else {}
        step_id = str(step_result.get("step_id") or "").strip()
        result = str(step_result.get("result") or "").strip()
        status = str(step_result.get("status") or "").strip().lower()
        if not step_id or not result or status not in {"success", "blocked"}:
            return build_error(
                "INVALID_ARGUMENTS",
                "提交步骤结果时必须提供步骤编号、非空结果，并将状态设为成功或受阻。",
                recoverable=True,
                suggested_action="修复动作请求",
            )

    if request.action == "request_reroute" and not request.reroute:
        return build_error(
            "INVALID_ARGUMENTS",
            "请求重新路由时必须提供目标能力和原因。",
            recoverable=True,
            suggested_action="修复动作请求",
        )
    return None


def parse_action_request(
    artifact: Dict[str, Any],
    *,
    session_id: str,
    active_tools: Iterable[str],
    available_tools: Iterable[str] | None = None,
    remaining_tool_calls: int | None = None,
    allowed_actions: Iterable[str] | None = None,
    current_step_id: str = "",
):
    request = actions.build_action_request(
        artifact,
        session_id=session_id,
    )
    if not bool(artifact.get("parse_ok", False)):
        return request, build_error(
            "PROTOCOL_PARSE_ERROR",
            "模型输出无法解析为合法求解动作。",
            recoverable=True,
            suggested_action="修复动作请求",
        )
    if not bool(artifact.get("action_explicit", False)):
        return request, build_error(
            "INVALID_ACTION",
            "模型必须通过原生工具调用明确给出一个求解动作。",
            recoverable=True,
            suggested_action="修复动作请求",
        )
    error = validate_action_request(
        request,
        active_tools=active_tools,
        available_tools=available_tools,
        remaining_tool_calls=remaining_tool_calls,
        allowed_actions=allowed_actions,
    )
    if error is None:
        _bind_submit_step_result(request, current_step_id=current_step_id)
        error = _validate_control_semantics(request)
    return request, error


def _validate_control_semantics(request: Any) -> Any:
    """在协议修复元数据成为数学产物前拒绝它。"""

    if str(getattr(request, "action", "") or "") != "submit_step_result":
        return None
    step_result = getattr(request, "step_result", None)
    if not isinstance(step_result, dict):
        return None
    result = " ".join(str(step_result.get("result") or "").casefold().split())
    if any(marker in result for marker in _PROTOCOL_PLACEHOLDER_MARKERS):
        return build_error(
            "PROTOCOL_PARSE_ERROR",
            "协议修复说明不能作为数学步骤结果提交。",
            recoverable=True,
            suggested_action="重试当前步骤且不提交错误产物",
        )
    return None


def _bind_submit_step_result(request: Any, *, current_step_id: str) -> None:
    """把局部结果绑定到宿主拥有的活动步骤。"""

    if str(getattr(request, "action", "") or "") != "submit_step_result":
        return
    active_step_id = str(current_step_id or "").strip()
    step_result = getattr(request, "step_result", None)
    if not active_step_id or not isinstance(step_result, dict):
        return
    submitted_step_id = str(step_result.get("step_id") or "").strip()
    if submitted_step_id != active_step_id:
        normalized = dict(step_result)
        normalized["_original_step_id"] = submitted_step_id
        normalized["step_id"] = active_step_id
        request.step_result = normalized


__all__ = [
    "ALLOWED_ACTIONS",
    "ActionError",
    "ERROR_CODES",
    "build_error",
    "parse_action_request",
    "validate_action",
    "validate_action_request",
]
