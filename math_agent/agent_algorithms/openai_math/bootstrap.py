# OpenAI-Math 启动装配模块：只创建模型代理、配置和工具调度器。
from __future__ import annotations

from typing import Any, Dict, List

from llm_client import InternChatClient

from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.prompts import (
    EXTRACT_PROMPT,
    FINAL_ANSWER_FORMATTER_PROMPT,
    POLICY_PROMPT,
    PROOF_REASON_PROMPT,
    PROOF_VERIFIER_PROMPT,
    VERIFIER_PROMPT,
)
from math_agent.mathmcp.tool_executor import MathToolDispatcher
from math_agent.schemas.model_response_adapter import ModelResponse, normalize_chat_completion


class OpenAIModelAgent:
    """Build one model request and normalize the native SDK response."""

    def __init__(self, client: InternChatClient, system_prompt: str, name: str = "") -> None:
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
        messages = [
            {"role": "system", "content": self.system_prompt},
            *list(conversation_messages or []),
            {"role": "user", "content": user_content},
        ]
        return normalize_chat_completion(self.client.chat(messages, **kwargs))


class OpenAIMathEnvironment:
    """Dependencies assembled once and injected into every workflow node."""

    def __init__(self, client: InternChatClient, config: AgentConfig | None = None) -> None:
        self.config = config or AgentConfig()
        self.openai_reason_llm = OpenAIModelAgent(client, POLICY_PROMPT, "openai_reason_llm")
        self.openai_extract_llm = OpenAIModelAgent(client, EXTRACT_PROMPT, "openai_extract_llm")
        self.openai_answer_formatter_llm = OpenAIModelAgent(
            client,
            FINAL_ANSWER_FORMATTER_PROMPT,
            "openai_answer_formatter_llm",
        )
        self.openai_verifier_agent = OpenAIModelAgent(client, VERIFIER_PROMPT, "openai_verifier_agent")
        self.openai_proof_reason_llm = OpenAIModelAgent(client, PROOF_REASON_PROMPT, "openai_proof_reason_llm")
        self.openai_proof_verifier_agent = OpenAIModelAgent(
            client,
            PROOF_VERIFIER_PROMPT,
            "openai_proof_verifier_agent",
        )
        self.tool_dispatcher = MathToolDispatcher()


def build_environment(
    client: InternChatClient,
    config: AgentConfig | None = None,
) -> OpenAIMathEnvironment:
    return OpenAIMathEnvironment(client=client, config=config)


__all__ = ["OpenAIModelAgent", "OpenAIMathEnvironment", "build_environment"]
