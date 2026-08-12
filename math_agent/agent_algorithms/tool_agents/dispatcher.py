"""Intern 使用的两个模型辅助工具的边界。"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass
from typing import Any

from .code_agent import CodeAgentLLM, solve_code_agent_tool_schema
from .local_goal import (
    LocalGoalLLM,
    SOLVE_LOCAL_GOAL_PARAMETER_DESCRIPTIONS,
    SOLVE_LOCAL_GOAL_TOOL_DESCRIPTION,
)


JsonDict = dict[str, Any]


@dataclass
class ToolExecutionResult:
    request_id: str
    tool_name: str
    status: str
    result: Any = None
    error: str = ""
    result_type: str = ""
    evidence: str = ""
    retryable: bool = False
    error_type: str = ""
    error_code: str = ""
    message: str = ""
    cached: bool = False
    cache_key: str = ""

    def to_dict(self) -> JsonDict:
        return asdict(self)


def _solve_local_goal_tool_schema() -> JsonDict:
    return {
        "type": "function",
        "function": {
            "name": "solve_local_goal",
            "description": SOLVE_LOCAL_GOAL_TOOL_DESCRIPTION,
            "parameters": {
                "type": "object",
                "properties": {
                    "local_goal": {
                        "type": "string",
                        "description": SOLVE_LOCAL_GOAL_PARAMETER_DESCRIPTIONS["local_goal"],
                    },
                    "context": {
                        "type": "string",
                        "description": SOLVE_LOCAL_GOAL_PARAMETER_DESCRIPTIONS["context"],
                    },
                    "expected_output": {
                        "type": "string",
                        "description": SOLVE_LOCAL_GOAL_PARAMETER_DESCRIPTIONS["expected_output"],
                    },
                },
                "required": ["local_goal", "context", "expected_output"],
                "additionalProperties": False,
            },
        },
    }


class ModelToolDispatcher:
    """仅暴露并执行算法的两个模型辅助工具。"""

    def __init__(
        self,
        *,
        helper_llm: LocalGoalLLM,
        code_agent_llm: CodeAgentLLM,
    ) -> None:
        self._handlers = {
            "solve_local_goal": helper_llm.solve_local_goal,
            "solve_code_agent": code_agent_llm.solve_code_agent,
        }
        self._schemas = {
            "solve_local_goal": _solve_local_goal_tool_schema(),
            "solve_code_agent": solve_code_agent_tool_schema(),
        }

    def available_tool_names(self) -> list[str]:
        return sorted(self._handlers)

    def has_available_tool(self, tool_name: str) -> bool:
        return str(tool_name or "").strip() in self._handlers

    def native_tools_for_names(self, tool_names: list[str]) -> list[JsonDict]:
        selected: list[JsonDict] = []
        seen: set[str] = set()
        for raw_name in tool_names:
            name = str(raw_name or "").strip()
            if not name or name in seen or name not in self._schemas:
                continue
            seen.add(name)
            selected.append(deepcopy(self._schemas[name]))
        return selected

    def execute_many(
        self,
        requests: list[JsonDict],
        *,
        active_tools: list[str] | set[str] | tuple[str, ...] | None = None,
    ) -> list[JsonDict]:
        return [
            self._execute(
                request,
                generated_id=f"tool_{index}",
                active_tools=active_tools,
            ).to_dict()
            for index, request in enumerate(requests, start=1)
        ]

    def _execute(
        self,
        request: JsonDict,
        *,
        generated_id: str,
        active_tools: list[str] | set[str] | tuple[str, ...] | None,
    ) -> ToolExecutionResult:
        request_id = str(
            request.get("id") or request.get("request_id") or generated_id
        ).strip()
        tool_name = str(
            request.get("tool_name") or request.get("name") or ""
        ).strip()
        arguments = request.get("arguments")

        if tool_name not in self._handlers:
            return self._failure(
                request_id,
                tool_name,
                error_type="tool_not_allowed",
                error_code="TOOL_NOT_FOUND",
                message="请求的工具不在当前算法的工具白名单中。",
            )
        if active_tools is not None and tool_name not in set(active_tools):
            return self._failure(
                request_id,
                tool_name,
                error_type="tool_not_active",
                error_code="TOOL_NOT_ACTIVE",
                message="请求的工具没有在当前步骤启用。",
            )
        if not isinstance(arguments, dict):
            return self._failure(
                request_id,
                tool_name,
                error_type="arguments_must_be_object",
                error_code="INVALID_ARGUMENTS",
                message="工具参数必须是 JSON 对象。",
            )

        validation_error = self._validate_arguments(tool_name, arguments)
        if validation_error:
            return self._failure(
                request_id,
                tool_name,
                error_type="invalid_arguments",
                error_code="INVALID_ARGUMENTS",
                message=validation_error,
            )

        try:
            if tool_name == "solve_code_agent":
                result = self._handlers[tool_name](
                    **arguments,
                    request_id=request_id,
                )
            else:
                result = self._handlers[tool_name](**arguments)
        except Exception as exc:
            return self._failure(
                request_id,
                tool_name,
                error_type="tool_execution_failed",
                error_code="TOOL_EXECUTION_FAILED",
                message=f"模型辅助工具执行失败：{type(exc).__name__}: {exc}",
                retryable=True,
            )

        if result is None:
            return self._failure(
                request_id,
                tool_name,
                error_type="tool_result_missing",
                error_code="TOOL_RESULT_MISSING",
                message="模型辅助工具没有返回结果。",
                retryable=True,
            )
        return ToolExecutionResult(
            request_id=request_id,
            tool_name=tool_name,
            status="llm_returned",
            result=result,
            result_type="json_serializable",
            evidence=f"executed:{tool_name}",
        )

    def _validate_arguments(self, tool_name: str, arguments: JsonDict) -> str:
        parameters = self._schemas[tool_name]["function"]["parameters"]
        properties = parameters["properties"]
        missing = [
            name
            for name in parameters.get("required", [])
            if name not in arguments
        ]
        if missing:
            return "工具参数缺少必填字段：" + "、".join(missing)
        extras = sorted(set(arguments).difference(properties))
        if extras:
            return "工具参数包含未知字段：" + "、".join(extras)
        non_strings = [
            name
            for name, value in arguments.items()
            if properties.get(name, {}).get("type") == "string"
            and not isinstance(value, str)
        ]
        if non_strings:
            return "以下工具参数必须是字符串：" + "、".join(non_strings)
        empty = [
            name
            for name in parameters.get("required", [])
            if not str(arguments.get(name) or "").strip()
        ]
        if empty:
            return "以下工具参数不能为空：" + "、".join(empty)
        return ""

    @staticmethod
    def _failure(
        request_id: str,
        tool_name: str,
        *,
        error_type: str,
        error_code: str,
        message: str,
        retryable: bool = False,
    ) -> ToolExecutionResult:
        return ToolExecutionResult(
            request_id=request_id,
            tool_name=tool_name,
            status="failed",
            error=message,
            result_type="error",
            retryable=retryable,
            error_type=error_type,
            error_code=error_code,
            message=message,
        )


__all__ = ["ModelToolDispatcher", "ToolExecutionResult"]
