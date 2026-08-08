# OpenAI-Math 配置模块：集中定义推理轮数、采样次数、工具预算和阶段开关。
from __future__ import annotations

from dataclasses import dataclass

from .constants import (
    EXTRACTOR_MAX_TOKENS,
    POLICY_MAX_TOKENS_SINGLE,
)


@dataclass
class AgentConfig:
    policy_sample_times: int = 3
    verifier_voting_times: int = 2
    policy_temperature: float = 0.2
    verifier_temperature: float = 0.0
    max_tokens: int = 12288
    policy_max_tokens: int = POLICY_MAX_TOKENS_SINGLE
    extractor_max_tokens: int = EXTRACTOR_MAX_TOKENS
    extractor_max_attempts: int = 2
    enable_rules: bool = True
    enable_skills: bool = True
    enable_dynamic_tools: bool = True
    enable_verifier: bool = False
    enable_fallback_reason: bool = True
    enable_answer_formatter: bool = True
    enable_recover: bool = False
    fallback_max_tokens: int = 12288
    answer_formatter_max_tokens: int = 2048
    max_conversation_chars: int = 256 * 1024
    max_fallback_calls: int = 1
    verifier_accept_threshold: float = 0.5
    # Intern-S uses thinking for deep mathematical work, but its official tool
    # calling path is most reliable with thinking disabled.  These switches are
    # ignored safely by the competition's minimal three-argument client.
    intern_s_compatibility: bool = True
    intern_s_reasoning_temperature: float = 0.7
    intern_s_disable_thinking_for_tools: bool = True
    skill_prompt_budget_chars: int = 6500


OpenAIMathConfig = AgentConfig

