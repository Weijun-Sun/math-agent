"""Thinking 求解链路的集中配置。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AgentConfig:
    max_reasoning_rounds: int = 10
    graph_recursion_limit: int = 64
    problem_timeout_seconds: float = 20 * 60
    soft_deadline_seconds: float = 18 * 60

    policy_temperature: float = 0.6
    reason_max_tokens: int = 6144
    reason_thinking_mode: bool = True

    thought_compressor_temperature: float = 0.0

    summarizer_max_tokens: int = 8192
    summarizer_temperature: float = 0.1
    summarizer_thinking_mode: bool = False

    lemma_verifier_max_tokens: int = 1024
    lemma_verifier_temperature: float = 0.4
    lemma_verifier_thinking_mode: bool = False

    coverage_checker_max_tokens: int = 256
    coverage_checker_temperature: float = 0.0
    coverage_checker_thinking_mode: bool = False

    answer_formatter_max_tokens: int = 4096
    answer_formatter_thinking_mode: bool = False


__all__ = ["AgentConfig"]
