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
    max_tokens: int = 4096
    max_reasoning_rounds: int = 15
    # Transport retries are separate from mathematical reasoning rounds.
    # A timeout must not consume the budget needed to use returned evidence.
    max_model_request_failures: int = 2
    max_replans: int = 10
    # Emergency ceiling for graph execution. Mathematical stopping remains
    # controlled by the state-level budgets and no-progress rules.
    graph_recursion_limit: int = 200
    reason_max_tokens: int = REASON_MAX_TOKENS_SINGLE
    # The controller chooses actions; long mathematical work belongs to the
    # local helper and specialist tools.
    reason_thinking_mode: bool = False
    planner_max_tokens: int = 4096
    # One initial plan plus one local repair/recheck. Open-ended planner
    # debates are handled as a new route request, never as more repair turns.
    planner_max_attempts: int = 2
    # Prefer short rolling plans, while allowing moderately complex problems
    # to express a complete executable route without a forced retry.
    planner_max_steps: int = 8
    planner_thinking_mode: bool = False
    enable_plan_critic: bool = True
    plan_critic_max_tokens: int = 2048
    plan_critic_temperature: float = 0.0
    plan_critic_thinking_mode: bool = False
    enable_planning: bool = True
    # Early-stage ablation: use a fixed model-assisted capability set instead
    # of spending a model-independent stage on domain/tool routing.
    enable_routing: bool = False
    helper_max_tokens: int = 50000
    code_agent_max_tokens: int = 2048
    code_agent_timeout: float = 30.0
    extractor_max_tokens: int = EXTRACTOR_MAX_TOKENS
    extractor_max_attempts: int = 2
    enable_rules: bool = True
    enable_dynamic_tools: bool = True
    # Keep deterministic mathematical tools disabled for the current ablation
    # stage. Re-enable explicitly when comparing tool-augmented runs.
    enable_math_tools: bool = False
    helper_only: bool = False
    code_helper_only: bool = False
    enable_verifier: bool = False
    enable_step_verifier: bool = True
    enable_adversarial_verifier: bool = True
    enable_verification_arbitrator: bool = True
    enable_final_verifier: bool = True
    step_verifier_temperature: float = 0.0
    step_verifier_max_tokens: int = 2048
    step_verifier_thinking_mode: bool = False
    # Reviewers use marker-only fast responses; 1024 tokens is ample and
    # prevents a verifier from spending its budget on long-form reasoning.
    positive_reviewer_max_tokens: int = 1024
    adversarial_checker_max_tokens: int = 1024
    verification_arbitrator_max_tokens: int = 1024
    final_verifier_max_tokens: int = 2048
    final_verifier_thinking_mode: bool = False
    enable_fallback_reason: bool = True
    enable_answer_formatter: bool = True
    enable_recover: bool = False
    fallback_max_tokens: int = 12288
    answer_formatter_max_tokens: int = 2048
    answer_formatter_thinking_mode: bool = False
    max_conversation_chars: int = 256 * 1024
    max_fallback_calls: int = 1
    verifier_accept_threshold: float = 0.5
    # Local convergence guards. Infrastructure failures do not consume these
    # mathematical budgets; they are applied only to active-step work.
    max_step_tool_calls: int = 2
    max_step_independent_methods: int = 1
    max_step_conflict_arbitrations: int = 1
    max_final_conflict_arbitrations: int = 1
    max_stagnant_rounds: int = 2


OpenAIMathConfig = AgentConfig

