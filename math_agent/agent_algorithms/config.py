"""Thinking 求解链路的集中配置。"""

from __future__ import annotations

import os
from pathlib import Path
from dataclasses import dataclass
from dataclasses import replace


@dataclass
class AgentConfig:
    local_max_concurrency: int = 4
    intern_max_concurrency: int = 30
    item_timeout_seconds: float = 20 * 60
    api_timeout_seconds: float = 300
    item_heartbeat_seconds: float = 30.0
    item_timeout_grace_seconds: float = 10.0

    intern_api_key: str = ""
    intern_base_url: str = "https://chat.intern-ai.org.cn/api/v1/"
    intern_model: str = "Intern-S2-Preview-397B"
    intern_timeout_seconds: float = 300.0
    # Single-round mode makes one provider attempt only.
    intern_max_retries: int = 0
    intern_rate_limit_breaker: int = 3
    intern_rate_limit_base_delay: float = 2.0

    graph_recursion_limit: int = 512
    problem_timeout_seconds: float = 20 * 60

    reasoner_temperature: float = 0.2
    reasoner_first_round_max_tokens: int = 2048
    reasoner_max_tokens: int = 4096
    reasoner_thinking_mode: bool = True
    max_compute_agent_calls_per_turn: int = 3

    compute_agent_max_tokens: int = 4096
    compute_agent_temperature: float = 0.1
    compute_validator_max_tokens: int = 4096
    compute_validator_temperature: float = 0.1
    compute_max_model_revisions: int = 1
    compute_max_code_repairs: int = 2
    compute_timeout_seconds: float = 10.0
    compute_max_output_chars: int = 20000

    answer_formatter_max_tokens: int = 4096
    answer_formatter_temperature: float = 0.1
    answer_formatter_thinking_mode: bool = False
    answer_formatter_reserve_seconds: float = 240.0
    reasoning_soft_deadline_seconds: float = 18 * 60
    reasoning_deadline_safety_buffer_seconds: float = 45.0

    coverage_checker_max_tokens: int = 4096
    coverage_checker_temperature: float = 0.1
    coverage_checker_thinking_mode: bool = False

    answer_finalization_deadline_seconds: float = 18 * 60


def _load_intern_api_key() -> str:
    """Load the project key first, with the process environment as fallback.

    The local .env is the source of truth for this experiment. This prevents a
    stale key inherited by an already-open terminal from silently overriding
    the key configured for the project.
    """

    env_path = Path(__file__).resolve().parents[2] / ".env"
    if env_path.exists():
        try:
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, raw_value = line.split("=", 1)
                if key.strip() == "INTERN_API_KEY":
                    value = raw_value.strip().strip('"').strip("'")
                    if value:
                        return value
        except OSError:
            pass

    return str(os.environ.get("INTERN_API_KEY") or "").strip()


_BASE_CONFIG = AgentConfig(intern_api_key=_load_intern_api_key())


def load_agent_config() -> AgentConfig:
    """Return a copy of the single source-of-truth config."""

    return replace(_BASE_CONFIG)


DEFAULT_CONFIG = _BASE_CONFIG


__all__ = ["AgentConfig", "DEFAULT_CONFIG", "load_agent_config"]
