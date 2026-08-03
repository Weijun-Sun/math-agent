# OpenAI-Math 启动装配模块：只创建模型代理、配置和工具调度器。
from __future__ import annotations

import inspect
import json
from typing import Any, Dict, List

from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.prompts import (
    EXTRACT_PROMPT,
    FINAL_ANSWER_FORMATTER_PROMPT,
    PLANNER_SYSTEM_PROMPT,
    REASON_SYSTEM_PROMPT,
    STAGED_REASON_SYSTEM_PROMPT,
    STEP_VERIFIER_PROMPT,
    PROOF_REASON_PROMPT,
    PROOF_VERIFIER_PROMPT,
    VERIFIER_PROMPT,
)
from math_agent.mathmcp.tool_executor import MathToolDispatcher
from math_agent.mathmcp.helper_llm import LocalGoalLLM
from math_agent.schemas.model_response_adapter import ModelResponse, normalize_model_response


class OpenAIModelAgent:
    """Build one model request and normalize the native SDK response."""

    def __init__(self, client: Any, system_prompt: str, name: str = "") -> None:
        self.client = client
        self.system_prompt = system_prompt
        self.name = name

    def __call__(
        self,
        user_content: str,
        *,
        conversation_messages: List[Dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> ModelResponse:
        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            *list(conversation_messages or []),
            {"role": "user", "content": user_content},
        ]
        assistant_prefix = str(kwargs.get("assistant_prefix") or "")
        if assistant_prefix:
            messages.append({"role": "assistant", "content": assistant_prefix})
        supported = self._explicit_chat_parameters()
        tools = kwargs.get("tools")
        if tools and "tools" not in supported:
            messages[-1] = {
                **messages[-1],
                "content": (
                    f"{messages[-1]['content']}\n\n"
                    "当前平台 Client 不支持原生 tools 参数。下面是本轮可用工具 Schema。"
                    "如需工具，请按系统提示输出 MathMCP call_tools JSON；否则提交 submit_answer。\n"
                    f"{json.dumps(self._compact_tool_catalog(tools), ensure_ascii=False)}"
                ),
            }

        request: Dict[str, Any] = {
            "messages": messages,
            "temperature": kwargs.get("temperature", 0.2),
            "max_tokens": kwargs.get("max_tokens", 12288),
        }
        for name in ("model", "n", "tools", "tool_choice", "top_p", "stream"):
            if name in supported and name in kwargs:
                request[name] = kwargs[name]
        raw_response = self.client.chat(**request)
        return normalize_model_response(raw_response)

    def _explicit_chat_parameters(self) -> set[str]:
        """Return only explicitly declared parameters, never inferred **kwargs."""

        try:
            return set(inspect.signature(self.client.chat).parameters)
        except (TypeError, ValueError):
            return {"messages", "temperature", "max_tokens"}

    @staticmethod
    def _compact_tool_catalog(tools: Any) -> list[Dict[str, Any]]:
        catalog: list[Dict[str, Any]] = []
        for item in tools if isinstance(tools, list) else []:
            if not isinstance(item, dict):
                continue
            function = item.get("function")
            if not isinstance(function, dict):
                continue
            catalog.append(
                {
                    "name": function.get("name", ""),
                    "description": function.get("description", ""),
                    "parameters": function.get("parameters", {}),
                }
            )
        return catalog


class OpenAIMathEnvironment:
    """Dependencies assembled once and injected into every workflow node."""

    def __init__(self, client: Any, config: AgentConfig | None = None) -> None:
        self.config = config or AgentConfig()
        self.helper_llm = LocalGoalLLM(
            client,
            max_tokens=int(self.config.helper_max_tokens),
            temperature=float(self.config.policy_temperature),
        )
        self.openai_reason_llm = OpenAIModelAgent(client, REASON_SYSTEM_PROMPT, "openai_reason_llm")
        self.openai_step_reason_llm = OpenAIModelAgent(
            client,
            STAGED_REASON_SYSTEM_PROMPT,
            "openai_step_reason_llm",
        )
        self.openai_extract_llm = OpenAIModelAgent(client, EXTRACT_PROMPT, "openai_extract_llm")
        self.openai_planner_llm = OpenAIModelAgent(
            client,
            PLANNER_SYSTEM_PROMPT,
            "openai_planner_llm",
        )
        self.openai_answer_formatter_llm = OpenAIModelAgent(
            client,
            FINAL_ANSWER_FORMATTER_PROMPT,
            "openai_answer_formatter_llm",
        )
        self.openai_verifier_agent = OpenAIModelAgent(client, VERIFIER_PROMPT, "openai_verifier_agent")
        self.openai_step_verifier_agent = OpenAIModelAgent(
            client,
            STEP_VERIFIER_PROMPT,
            "openai_step_verifier_agent",
        )
        self.openai_proof_reason_llm = OpenAIModelAgent(client, PROOF_REASON_PROMPT, "openai_proof_reason_llm")
        self.openai_proof_verifier_agent = OpenAIModelAgent(
            client,
            PROOF_VERIFIER_PROMPT,
            "openai_proof_verifier_agent",
        )
        self.tool_dispatcher = MathToolDispatcher(
            timeout=120.0,
            helper_llm=self.helper_llm,
            helper_timeout=120.0,
        )


def build_environment(
    client: Any,
    config: AgentConfig | None = None,
) -> OpenAIMathEnvironment:
    return OpenAIMathEnvironment(client=client, config=config)


__all__ = ["OpenAIModelAgent", "OpenAIMathEnvironment", "build_environment"]
