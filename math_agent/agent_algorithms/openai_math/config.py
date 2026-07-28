# OpenAI-Math 配置模块：集中定义推理轮数、采样次数、工具预算和阶段开关。
from __future__ import annotations

from dataclasses import dataclass

from .constants import (
    ANSWER_REPAIR_MAX_TOKENS,
    POLICY_MAX_TOKENS_COMPLEX,
    POLICY_MAX_TOKENS_MULTI,
    POLICY_MAX_TOKENS_SINGLE,
)


@dataclass
class AgentConfig:
    policy_sample_times: int = 3
    verifier_voting_times: int = 2
    policy_temperature: float = 0.6
    verifier_temperature: float = 0.0
    max_tokens: int = 4096
    policy_max_tokens: int = POLICY_MAX_TOKENS_SINGLE
    extractor_max_tokens: int = ANSWER_REPAIR_MAX_TOKENS
    enable_rules: bool = True
    enable_dynamic_tools: bool = True
    enable_verifier: bool = True
    enable_fallback_reason: bool = True
    fallback_max_tokens: int = 4096
    answer_formatter_max_tokens: int = 2048
    max_conversation_messages: int = 12
    max_conversation_chars: int = 16000
    max_rounds: int = 2
    max_tool_rounds: int = 2
    max_tool_calls_per_round: int = 3
    max_fallback_calls: int = 1
    verifier_accept_threshold: float = 0.5


OpenAIMathConfig = AgentConfig

