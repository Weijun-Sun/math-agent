"""Construct model agents and tool dispatchers for OpenAI-Math."""

from __future__ import annotations

import inspect
import os
from typing import Any, Dict, List

from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.planning.step_planner import (
    STEP_PLANNER_SYSTEM_PROMPT,
)
from math_agent.agent_algorithms.openai_math.prompts import (
    EXTRACT_PROMPT,
    FINAL_ANSWER_FORMATTER_PROMPT,
    PROOF_REASON_PROMPT,
    REASON_SYSTEM_PROMPT,
    STAGED_REASON_SYSTEM_PROMPT,
)
from math_agent.mathmcp.code_agent import CodeAgentLLM
from math_agent.mathmcp.helper_llm import LocalGoalLLM
from math_agent.mathmcp.tool_executor import MathToolDispatcher
from math_agent.request_contract import request_summary
from math_agent.schemas.model_response_adapter import ModelResponse, normalize_model_response
from math_agent.skills.router import SKILL_ROUTER_SYSTEM_PROMPT
from math_agent.agent_algorithms.openai_math.runtime import (
    LocalCheckpointStore,
    LocalMemoryStore,
    LocalWorkflowRuntime,
)


class OpenAIModelAgent:
    """Build one canonical model request and normalize its native response."""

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
            raise TypeError("the configured chat client must support native tools")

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
        if os.environ.get("OPENAI_MATH_REQUEST_LOG") == "1":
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


class OpenAIMathEnvironment:
    """Dependencies assembled once and injected into every workflow node."""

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
        self.openai_reason_llm = OpenAIModelAgent(
            client, REASON_SYSTEM_PROMPT, "openai_reason_llm"
        )
        self.openai_step_reason_llm = OpenAIModelAgent(
            client, STAGED_REASON_SYSTEM_PROMPT, "openai_step_reason_llm"
        )
        self.openai_extract_llm = OpenAIModelAgent(
            client, EXTRACT_PROMPT, "openai_extract_llm"
        )
        self.openai_planner_llm = OpenAIModelAgent(
            client, STEP_PLANNER_SYSTEM_PROMPT, "openai_planner_llm"
        )
        self.openai_skill_router_llm = OpenAIModelAgent(
            client, SKILL_ROUTER_SYSTEM_PROMPT, "openai_skill_router_llm"
        )
        self.openai_answer_formatter_llm = OpenAIModelAgent(
            client, FINAL_ANSWER_FORMATTER_PROMPT, "openai_answer_formatter_llm"
        )
        self.openai_proof_reason_llm = OpenAIModelAgent(
            client, PROOF_REASON_PROMPT, "openai_proof_reason_llm"
        )
        self.tool_dispatcher = MathToolDispatcher(
            timeout=120.0,
            helper_llm=self.helper_llm,
            helper_timeout=120.0,
            code_agent_llm=self.code_agent_llm,
            code_agent_timeout=float(self.config.code_agent_timeout),
        )

    def reset_step_tool_contexts(self) -> None:
        """Reset all private tool-agent dialogues after one step is submitted."""

        self.code_agent_llm.reset_context()
        self.helper_llm.reset_context()


def build_environment(
    client: Any,
    config: AgentConfig | None = None,
) -> OpenAIMathEnvironment:
    return OpenAIMathEnvironment(client=client, config=config)


__all__ = ["OpenAIModelAgent", "OpenAIMathEnvironment", "build_environment"]
