# OpenAI-Math 启动装配模块：只创建模型代理、配置和工具调度器。
from __future__ import annotations

import inspect
import json
from typing import Any, Dict, List

from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.prompts import (
    EXTRACT_PROMPT,
    FINAL_ANSWER_FORMATTER_PROMPT,
    REASON_SYSTEM_PROMPT,
    PROOF_REASON_PROMPT,
    PROOF_VERIFIER_PROMPT,
    VERIFIER_PROMPT,
)
from math_agent.mathmcp.tool_executor import MathToolDispatcher
from math_agent.mathmcp.helper_llm import LocalGoalLLM
from math_agent.modeling import (
    INTERN_S_DEEP_REASON_SYSTEM_PROMPT,
    intern_s_extra_body,
    stage_profile,
)
from math_agent.schemas.model_response_adapter import ModelResponse, normalize_model_response
from math_agent.skills.router import SKILL_ROUTER_SYSTEM_PROMPT
from math_agent.agent_algorithms.openai_math.runtime import (
    LocalCheckpointStore,
    LocalMemoryStore,
    LocalWorkflowRuntime,
)


class OpenAIModelAgent:
    """Build one model request and normalize the native SDK response."""

    def __init__(
        self,
        client: Any,
        system_prompt: str,
        name: str = "",
        *,
        stage: str = "tool_policy",
        intern_s_compatibility: bool = True,
    ) -> None:
        self.client = client
        self.system_prompt = system_prompt
        self.name = name
        self.stage = stage
        self.intern_s_compatibility = bool(intern_s_compatibility)

    def supports_native_tools(self) -> bool:
        """Whether the injected competition client explicitly accepts tools."""

        return "tools" in self._explicit_chat_parameters()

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

        if assistant_prefix:
            messages.append({"role": "assistant", "content": assistant_prefix})

        request: Dict[str, Any] = {
            "messages": messages,
            "temperature": kwargs.get("temperature", stage_profile(self.stage).temperature),
            "max_tokens": kwargs.get("max_tokens", 12288),
        }
        for name in ("model", "n", "tools", "tool_choice", "top_p", "top_k", "min_p", "stream"):
            if name in supported and name in kwargs:
                request[name] = kwargs[name]
<<<<<<< HEAD
        self.last_request_summary = request_summary(request)
        self.request_history.append(dict(self.last_request_summary))
        if os.environ.get("OPENAI_MATH_REQUEST_LOG") == "1":
            print(
                f"[llm_request] agent={self.name or 'model'} "
                f"summary={self.last_request_summary}",
                flush=True,
=======
        if self.intern_s_compatibility:
            enable_thinking = bool(
                kwargs.get("enable_thinking", stage_profile(self.stage).enable_thinking)
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
            )
            if "extra_body" in supported:
                request["extra_body"] = {
                    **intern_s_extra_body(enable_thinking=enable_thinking),
                    **dict(kwargs.get("extra_body") or {}),
                }
            elif "enable_thinking" in supported:
                request["enable_thinking"] = enable_thinking
        raw_response = self.client.chat(**request)
        return normalize_model_response(raw_response)

    def _explicit_chat_parameters(self) -> set[str]:
<<<<<<< HEAD
        canonical = {
            "messages",
            "model",
            "n",
            "tools",
            "temperature",
            "top_p",
            "max_tokens",
            "stream",
            "thinking_mode",
        }
=======
        """Return only explicitly declared parameters, never inferred **kwargs."""

>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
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
<<<<<<< HEAD
        self.workflow_runtime = LocalWorkflowRuntime(
            checkpointer=LocalCheckpointStore(
                root=getattr(self.config, "checkpoint_dir", "") or None,
                retention=int(getattr(self.config, "checkpoint_retention", 128)),
            ),
            store=LocalMemoryStore(getattr(self.config, "memory_dir", "") or None),
        )
        self.code_agent_llm = CodeAgentLLM(
            client,
            max_tokens=int(self.config.code_agent_max_tokens),
            temperature=0.0,
            code_timeout=float(self.config.code_agent_timeout),
            thinking_mode=False,
        )
        self.helper_code_agent_llm = CodeAgentLLM(
            client,
            max_tokens=int(self.config.code_agent_max_tokens),
            temperature=0.0,
            code_timeout=float(self.config.code_agent_timeout),
            thinking_mode=False,
        )
=======
        compat = bool(self.config.intern_s_compatibility)
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
        self.helper_llm = LocalGoalLLM(
            client,
            max_tokens=int(self.config.policy_max_tokens),
            temperature=float(self.config.intern_s_reasoning_temperature),
        )
        self.openai_reason_llm = OpenAIModelAgent(
            client, REASON_SYSTEM_PROMPT, "openai_reason_llm",
            stage="tool_policy", intern_s_compatibility=compat,
        )
        self.openai_fallback_reason_llm = OpenAIModelAgent(
            client, INTERN_S_DEEP_REASON_SYSTEM_PROMPT, "openai_fallback_reason_llm",
            stage="deep_reason", intern_s_compatibility=compat,
        )
        self.openai_extract_llm = OpenAIModelAgent(
            client, EXTRACT_PROMPT, "openai_extract_llm",
            stage="extract", intern_s_compatibility=compat,
        )
        self.openai_skill_router_llm = OpenAIModelAgent(
            client, SKILL_ROUTER_SYSTEM_PROMPT, "openai_skill_router_llm"
        )
        self.openai_answer_formatter_llm = OpenAIModelAgent(
            client,
            FINAL_ANSWER_FORMATTER_PROMPT,
            "openai_answer_formatter_llm",
            stage="format",
            intern_s_compatibility=compat,
        )
        self.openai_verifier_agent = OpenAIModelAgent(
            client, VERIFIER_PROMPT, "openai_verifier_agent",
            stage="verify", intern_s_compatibility=compat,
        )
        self.openai_proof_reason_llm = OpenAIModelAgent(
            client, PROOF_REASON_PROMPT, "openai_proof_reason_llm",
            stage="tool_policy", intern_s_compatibility=compat,
        )
        self.openai_proof_verifier_agent = OpenAIModelAgent(
            client,
            PROOF_VERIFIER_PROMPT,
            "openai_proof_verifier_agent",
            stage="verify",
            intern_s_compatibility=compat,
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
