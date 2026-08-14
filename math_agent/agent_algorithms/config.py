# Intern 配置模块：集中定义推理轮数、采样次数、工具预算和阶段开关。
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AgentConfig:
    policy_temperature: float = 0.6
    max_reasoning_rounds: int = 10
    problem_timeout_seconds: float = 20 * 60
    # 传输重试与数学推理轮次分别计数；超时不得消耗使用返回证据所需的预算。
    max_model_request_failures: int = 2
    # 图执行的紧急上限；数学停止条件仍由状态预算和无进展规则控制。
    graph_recursion_limit: int = 200
    # 空值表示检查点只保存在进程内存中；相对路径会启用 JSONL 检查点，支持本地崩溃恢复。
    checkpoint_dir: str = ""
    checkpoint_retention: int = 128
    # 节点崩溃后最多从最近的本地检查点恢复一次。
    max_checkpoint_recovery_attempts: int = 1
    # 可选的跨运行记忆目录；空值表示只保存在内存中。
    memory_dir: str = ""
    reason_max_tokens: int = 8192
    # 控制器只选择动作；较长的数学工作交给局部助手和专用工具。
    reason_thinking_mode: bool = True
    reason_streaming: bool = True
    reason_round_timeout_seconds: int = 200
    reason_summary_token_threshold: int = 4096
    reason_summary_time_threshold_seconds: int = 200
    summarizer_max_tokens: int = 8192
    summarizer_temperature: float = 0.1
    summarizer_thinking_mode: bool = False
    enable_summarizer: bool = True
    # Skill 路由通过窄职责 LLM 从紧凑的 Skill 元数据中选择。
    enable_skill_routing: bool = True
    skill_router_use_llm: bool = True
    skill_router_max_tokens: int = 512
    skill_router_temperature: float = 0.0
    skill_router_retrieval_top_k: int = 10
    skill_router_selection_top_k: int = 2
    extractor_max_tokens: int = 1024
    enable_problem_extraction: bool = True
    enable_skill_context: bool = True
    enable_reasoning: bool = True
    enable_reasoning_verification: bool = True
    lemma_verifier_max_tokens: int = 1024
    lemma_verifier_temperature: float = 0.4
    lemma_verifier_thinking_mode: bool = False
    enable_coverage_checker: bool = True
    coverage_checker_max_tokens: int = 256
    coverage_checker_temperature: float = 0.0
    coverage_checker_thinking_mode: bool = False
    enable_answer_formatter: bool = True
    enable_recover: bool = False
    answer_formatter_max_tokens: int = 4096
    answer_formatter_thinking_mode: bool = False
    max_stagnant_rounds: int = 2

__all__ = ["AgentConfig"]
