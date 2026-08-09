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
    policy_temperature: float = 0.6
    planner_temperature: float = 0.2
    max_tokens: int = 4096
    max_reasoning_rounds: int = 15
    # Transport retries are separate from mathematical reasoning rounds.
    # A timeout must not consume the budget needed to use returned evidence.
    max_model_request_failures: int = 2
    # Counts only rollback plus replacement of the unverified plan suffix.
    max_replans: int = 8
    # Emergency ceiling for graph execution. Mathematical stopping remains
    # controlled by the state-level budgets and no-progress rules.
    graph_recursion_limit: int = 200
    # Empty keeps checkpoints in process memory; a relative path enables the
    # JSONL checkpointer for local crash/restart recovery.
    checkpoint_dir: str = ""
    checkpoint_retention: int = 128
    # A crashed node may be resumed once from its last local checkpoint.
    max_checkpoint_recovery_attempts: int = 1
    # Optional cross-run memory directory. Empty keeps the store in memory.
    memory_dir: str = ""
    reason_max_tokens: int = REASON_MAX_TOKENS_SINGLE
    # The controller chooses actions; long mathematical work belongs to the
    # local helper and specialist tools.
    reason_thinking_mode: bool = False
    planner_max_tokens: int = 4096
    # A second attempt is used only for an empty or malformed planner response.
    planner_max_attempts: int = 2
    # Prefer short rolling plans, while allowing moderately complex problems
    # to express a complete executable route without a forced retry.
    planner_max_steps: int = 8
    planner_thinking_mode: bool = False
    # Coverage-first planning: the LLM Critic is outside the active path.
    # Harness admits a non-empty parseable plan and validates mathematics later.
    enable_plan_critic: bool = False
    plan_critic_max_tokens: int = 2048
    plan_critic_temperature: float = 0.0
    plan_critic_thinking_mode: bool = False
    enable_planning: bool = True
    # Early-stage ablation: use a fixed model-assisted capability set instead
    # of spending a model-independent stage on domain/tool routing.
    enable_routing: bool = False
    # Skill routing is independent from tool and workflow routing. It uses
    # deterministic metadata first and asks a narrow LLM only on ambiguity.
    enable_skill_routing: bool = True
    skill_router_use_llm: bool = True
    skill_router_max_tokens: int = 512
    skill_router_temperature: float = 0.0
    skill_router_retrieval_top_k: int = 10
    skill_router_selection_top_k: int = 1
    # Backward-compatible alias for callers that still provide the old name.
    skill_router_top_k: int = 10
    helper_max_tokens: int = 50000
    code_agent_max_tokens: int = 10000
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
    # Result admission is deterministic: nonempty and not explicitly
    # contradicted. No LLM verifier is constructed or configurable.
    enable_fallback_reason: bool = True
    enable_answer_formatter: bool = True
    enable_recover: bool = False
    fallback_max_tokens: int = 12288
    answer_formatter_max_tokens: int = 2048
    answer_formatter_thinking_mode: bool = False
    max_conversation_chars: int = 256 * 1024
    max_fallback_calls: int = 1
    # -1 disables the per-Step tool quota. Duplicate suppression, stagnation
    # detection, and total reasoning limits remain responsible for convergence.
    max_step_tool_calls: int = -1
    max_step_independent_methods: int = 1
    max_stagnant_rounds: int = 2


OpenAIMathConfig = AgentConfig

