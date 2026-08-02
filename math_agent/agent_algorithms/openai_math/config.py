# OpenAI-Math 配置模块：集中定义推理轮数、采样次数、工具预算和阶段开关。
from __future__ import annotations

from dataclasses import dataclass

from .constants import (
    EXTRACTOR_MAX_TOKENS,
    REASON_MAX_TOKENS_SINGLE,
)


@dataclass
class AgentConfig:
    policy_sample_times: int = 3
    verifier_voting_times: int = 2
    policy_temperature: float = 0.6
    verifier_temperature: float = 0.0
    planner_temperature: float = 0.2
    max_tokens: int = 12288
    max_reasoning_rounds: int = 10
    max_replans: int = 3
    reason_max_tokens: int = REASON_MAX_TOKENS_SINGLE
    planner_max_tokens: int = 4096
    helper_max_tokens: int = 16000
    extractor_max_tokens: int = EXTRACTOR_MAX_TOKENS
    extractor_max_attempts: int = 2
    enable_rules: bool = True
    enable_dynamic_tools: bool = True
    helper_only: bool = False
    enable_verifier: bool = False
    enable_step_verifier: bool = True
    step_verifier_temperature: float = 0.0
    step_verifier_max_tokens: int = 2048
    enable_fallback_reason: bool = True
    enable_answer_formatter: bool = True
    enable_recover: bool = False
    fallback_max_tokens: int = 12288
    answer_formatter_max_tokens: int = 2048
    max_conversation_chars: int = 256 * 1024
    max_fallback_calls: int = 1
    verifier_accept_threshold: float = 0.5


OpenAIMathConfig = AgentConfig

