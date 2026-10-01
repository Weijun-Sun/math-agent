"""Thinking 求解链路的集中配置。"""

from __future__ import annotations

import os
from pathlib import Path
from dataclasses import dataclass
from dataclasses import replace


@dataclass
class AgentConfig:
    local_max_concurrency: int = 4
    # Keep local batch traffic below the provider's transient connection and
    # rate-limit threshold. The official platform injects its own client.
    intern_max_concurrency: int = 2
    item_timeout_seconds: float = 20 * 60
    api_timeout_seconds: float = 300
    item_heartbeat_seconds: float = 30.0
    item_timeout_grace_seconds: float = 10.0

    intern_api_key: str = ""
    intern_base_url: str = "https://chat.intern-ai.org.cn/api/v1/"
    intern_model: str = "intern-s2"
    intern_timeout_seconds: float = 300.0
    # One retry covers transient timeout/transport failures without multiplying
    # the request budget. Rate limits still use the shared cooldown controller.
    # Timeouts have already consumed the request deadline and are not retried
    # by default. Transport and rate-limit failures retain a bounded retry.
    intern_max_retries: int = 2
    intern_timeout_retries: int = 0
    intern_rate_limit_breaker: int = 3
    intern_rate_limit_base_delay: float = 2.0

    graph_recursion_limit: int = 512
    problem_timeout_seconds: float = 20 * 60

    reasoner_temperature: float = 0.1
    reasoner_first_round_max_tokens: int = 2048
    reasoner_max_tokens: int = 4096
    reasoner_thinking_mode: bool = True
    # The first post-modeling turn is a routing decision as well as a proof
    # turn.  Keeping hidden deliberation off for that one request gives the
    # model room to emit a native tool call before the visible budget is
    # exhausted; later turns use the normal reasoning mode.
    reasoner_tool_first_thinking_mode: bool = False
    # Local runs use the compute tool unless explicitly disabled.
    enable_compute_tool: bool = True
    # One new computation per Reasoner turn is enough.  A repeated request is
    # replayed from the obligation cache instead of consuming another run.
    max_compute_agent_calls_per_turn: int = 1
    reasoner_empty_response_retries: int = 1

    compute_agent_max_tokens: int = 4096
    compute_modeling_max_tokens: int = 2048
    compute_coding_max_tokens: int = 4096
    compute_repair_max_tokens: int = 3072
    compute_revision_max_tokens: int = 2048
    # Deterministic finite computations benefit from stable generation across
    # repeats; the CodeAgent still receives Sandbox feedback for correction.
    compute_agent_temperature: float = 0.0
    compute_verify_max_tokens: int = 768
    compute_max_model_revisions: int = 2
    compute_max_code_repairs: int = 4
    compute_max_total_requests: int = 11
    # Keep one compute task's staged conversation bounded.  The current
    # modeling result, latest code, and active execution feedback are enough
    # for a repair; replaying every earlier code version only inflates input
    # tokens and makes later requests more likely to hit provider limits.
    compute_session_max_chars: int = 30000
    # A finite DP/search may need more than a trivial arithmetic timeout; the
    # per-item deadline remains the outer bound.
    compute_timeout_seconds: float = 60.0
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

    # Macro checkpoints are compact control records, not another proof turn.
    # They run after first-pass modeling, truncated turns, and insufficient
    # coverage checks so the next Reasoner request retains its global target.
    macro_controller_max_tokens: int = 1280
    macro_controller_temperature: float = 0.0
    macro_controller_thinking_mode: bool = False
    macro_controller_timeout_seconds: float = 8.0
    macro_controller_max_attempts: int = 1
    macro_controller_enabled: bool = True
    macro_history_limit: int = 8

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
