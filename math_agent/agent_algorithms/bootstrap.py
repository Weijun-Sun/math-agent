"""Intern 求解环境装配。

这个文件只做一件事：把平台注入的 ``client`` 包装成各阶段节点可直接使用的
Intern 求解环境。它不实现 LangGraph 拓扑，不写节点业务，也不做题目特判。

包含三块紧密相关的小能力：

- ``InternModelAgent``：统一一次 ``client.chat(...)`` 请求；
- ``InternEnvironment``：装配模型入口、辅助工具 Agent、工具分发器和运行时；
- ``build_environment``：给 pipeline 使用的唯一构建入口。
"""

from __future__ import annotations

import inspect
import os
from typing import Any, Dict, List

from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.nodes.extract import EXTRACT_PROMPT
from math_agent.agent_algorithms.nodes.final_answer_formatter import (
    FINAL_ANSWER_FORMATTER_PROMPT,
)
from math_agent.agent_algorithms.nodes.plan_step_planner import STEP_PLANNER_SYSTEM_PROMPT
from math_agent.agent_algorithms.nodes.proof_reason import PROOF_REASON_PROMPT
from math_agent.agent_algorithms.nodes.reason import (
    REASON_SYSTEM_PROMPT,
    STAGED_REASON_SYSTEM_PROMPT,
)
from math_agent.agent_algorithms.runtime import (
    LocalCheckpointStore,
    LocalMemoryStore,
    LocalWorkflowRuntime,
)
from math_agent.agent_algorithms.schemas.model_response_adapter import (
    ModelResponse,
    normalize_model_response,
)
from math_agent.agent_algorithms.tool_agents.code_agent import CodeAgentLLM
from math_agent.agent_algorithms.tool_agents.dispatcher import ModelToolDispatcher
from math_agent.agent_algorithms.tool_agents.local_goal import LocalGoalLLM
from math_agent.request_contract import request_summary


class InternModelAgent:
    """构建一次规范模型请求，并统一其原生响应。"""

    def __init__(self, client: Any, system_prompt: str, name: str = "") -> None:
        self.client = client
        self.system_prompt = system_prompt
        self.name = name
        self.last_request_summary: dict[str, Any] = {}
        self.request_history: list[dict[str, Any]] = []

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
            raise TypeError("当前平台 client.chat() 不支持原生 tools 参数。")

        request: Dict[str, Any] = {
            "messages": messages,
            "temperature": kwargs.get("temperature", 0.2),
            "max_tokens": kwargs.get("max_tokens", 12288),
        }
        for name in (
            "model",
            "n",
            "tools",
            "top_p",
            "stream",
            "thinking_mode",
        ):
            if name in supported and name in kwargs:
                request[name] = kwargs[name]

        self.last_request_summary = request_summary(request)
        self.request_history.append(dict(self.last_request_summary))
        if os.environ.get("INTERN_REQUEST_LOG") == "1":
            print(
                f"[llm_request] agent={self.name or 'model'} "
                f"summary={self.last_request_summary}",
                flush=True,
            )
        return normalize_model_response(self.client.chat(**request))

    def _explicit_chat_parameters(self) -> set[str]:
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
        try:
            parameters = inspect.signature(self.client.chat).parameters
        except (TypeError, ValueError):
            return canonical
        if any(
            parameter.kind is inspect.Parameter.VAR_KEYWORD
            for parameter in parameters.values()
        ):
            return canonical
        return set(parameters)


class InternEnvironment:
    """一次性装配并注入各工作流节点的依赖。"""

    def __init__(self, client: Any, config: AgentConfig | None = None) -> None:
        self.config = config or AgentConfig()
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
        self.helper_llm = LocalGoalLLM(
            client,
            max_tokens=int(self.config.helper_max_tokens),
            temperature=float(self.config.policy_temperature),
            code_agent_llm=self.helper_code_agent_llm,
        )
        self.intern_reason_llm = InternModelAgent(
            client, REASON_SYSTEM_PROMPT, "intern_reason_llm"
        )
        self.intern_step_reason_llm = InternModelAgent(
            client, STAGED_REASON_SYSTEM_PROMPT, "intern_step_reason_llm"
        )
        self.intern_extract_llm = InternModelAgent(
            client, EXTRACT_PROMPT, "intern_extract_llm"
        )
        self.intern_planner_llm = InternModelAgent(
            client, STEP_PLANNER_SYSTEM_PROMPT, "intern_planner_llm"
        )
        self.intern_answer_formatter_llm = InternModelAgent(
            client, FINAL_ANSWER_FORMATTER_PROMPT, "intern_answer_formatter_llm"
        )
        self.intern_proof_reason_llm = InternModelAgent(
            client, PROOF_REASON_PROMPT, "intern_proof_reason_llm"
        )
        self.tool_dispatcher = ModelToolDispatcher(
            helper_llm=self.helper_llm,
            code_agent_llm=self.code_agent_llm,
        )

    def reset_step_tool_contexts(self) -> None:
        """步骤提交后重置全部私有工具 Agent 对话。"""

        self.code_agent_llm.reset_context()
        self.helper_llm.reset_context()


def build_environment(
    client: Any,
    config: AgentConfig | None = None,
) -> InternEnvironment:
    """构建一次求解使用的依赖环境。"""

    return InternEnvironment(client=client, config=config)


__all__ = ["InternEnvironment", "InternModelAgent", "build_environment"]
