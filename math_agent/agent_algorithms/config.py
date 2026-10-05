"""Thinking 求解链路的集中配置。"""

from __future__ import annotations

import os
from pathlib import Path
from dataclasses import dataclass
from dataclasses import replace


@dataclass
class AgentConfig:
    # Reliability is the production default. Parallelism may be raised by an
    # explicit runner argument; provider traffic remains bounded separately.
    local_max_concurrency: int = 6
    intern_max_concurrency: int = 30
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
    intern_max_retries: int = 3
    intern_timeout_retries: int = 0
    intern_rate_limit_breaker: int = 2
    intern_rate_limit_base_delay: float = 3.0

    graph_recursion_limit: int = 512
    problem_timeout_seconds: float = 20 * 60

    reasoner_temperature: float = 0.1
    # The first turn only establishes a compact model. A smaller output budget
    # prevents it from expanding into a full solve that pollutes later turns.
    reasoner_first_round_max_tokens: int = 2048
    reasoner_max_tokens: int = 4096
    reasoner_thinking_mode: bool = True
    # Bound each provider request made by the Reasoner. This is not the
    # CodeAgent lifecycle budget: a native tool call still owns its separate
    # 300-second task window below.
    reasoner_request_timeout_seconds: float = 300
    # Local runs use the compute tool unless explicitly disabled.
    enable_compute_tool: bool = True
    # Skills stay opt-in while the core reasoning loop is evaluated.  This
    # keeps process-control and CodeAgent measurements independent of routing.
    skill_routing_enabled: bool = False
    # Coverage is a bounded control action.  It must never consume the whole
    # remaining item budget while waiting for a provider response.
    coverage_checker_timeout_seconds: float = 120.0
    # None allows unlimited calls within the reasoning deadline. Explicit
    # integer quotas remain available for experiments; zero disables calls.
    max_compute_agent_calls_per_turn: int | None = None
    reasoner_empty_response_retries: int = 1
    # Production routing trusts native function calls. Text-shaped tool-call
    # recovery is kept only as an explicit compatibility experiment because
    # broad prose recovery can turn a truncated derivation into a tool task.
    reasoner_allow_prose_tool_recovery: bool = False
    # If macro state and the last Reasoner turn both identify a concrete finite
    # computation, require the native tool on the next interaction. Ordinary
    # turns remain ``auto``; this is only an action-changing stagnation escape.
    reasoner_force_compute_on_explicit_bottleneck: bool = True
    # If the previous Reasoner response explicitly commits to running a
    # computation but emits no native call, require the tool on the next turn.
    # This recovers provider text/tool routing drift without inventing a task
    # from the original problem.
    reasoner_force_compute_on_explicit_action: bool = True
    # One short same-context recovery is enough to correct a provider response
    # that ignored a required native tool route; further attempts would waste
    # the Reasoner's budget without adding a new computation.
    reasoner_tool_route_recovery_attempts: int = 1

    compute_agent_max_tokens: int = 4096
    compute_execution_strategy: str = "adaptive"
    # One ceiling for API waits, execution, repair and verification combined.
    compute_task_budget_seconds: float = 300.0
    # Intern-S2 Thinking can legitimately need more than two minutes to emit
    # the first executable action. Keep one request long enough to finish while
    # reserving about 90 seconds of the 300-second lifecycle for execution,
    # verification, and a bounded follow-up.
    compute_request_timeout_seconds: float = 210.0
    # Once an action-first response violates the protocol, the correction is a
    # short coding instruction rather than another full deliberation window.
    compute_recovery_request_timeout_seconds: float = 60.0
    compute_modeling_max_tokens: int = 4096
    compute_coding_max_tokens: int = 4096
    compute_repair_max_tokens: int = 4096
    compute_revision_max_tokens: int = 4096
    # Deterministic finite computations benefit from stable generation across
    # repeats; the CodeAgent still receives Sandbox feedback for correction.
    compute_agent_temperature: float = 0.0
    compute_verify_max_tokens: int = 4096
    compute_max_model_revisions: int = 2
    # Keep one extra bounded repair turn for a program that has already
    # identified the right task but needs to recover from a bad smoke check or
    # a transient syntax patch. The request cap remains finite and prevents an
    # unbounded repair loop.
    compute_max_code_repairs: int = 6
    compute_max_total_requests: int = 13
    compute_max_same_failures: int = 2
    # The persistent solver retains its complete conversation; at this bound
    # it returns UNRESOLVED rather than silently resetting the workspace.
    compute_session_max_chars: int = 50000
    # A finite DP/search may need more than a trivial arithmetic timeout; the
    # per-item deadline remains the outer bound.
    compute_timeout_seconds: float = 60.0
    compute_max_output_chars: int = 20000
    # Empty means the interpreter running the host process.  Set
    # CODEAGENT_SANDBOX_PYTHON when deployment uses a dedicated prepared venv.
    compute_sandbox_python: str = ""
    # The host validates the Reasoner tool payload before starting CodeAgent.
    # Invalid payloads are returned to the same Reasoner conversation so it can
    # repair the request without spending a coding/execution attempt.
    compute_request_gate_enabled: bool = True
    compute_request_repair_max_attempts: int = 3

    answer_formatter_max_tokens: int = 4096
    answer_formatter_temperature: float = 0.1
    answer_formatter_thinking_mode: bool = False
    answer_formatter_reserve_seconds: float = 240.0
    reasoning_soft_deadline_seconds: float = 18 * 60
    reasoning_deadline_safety_buffer_seconds: float = 45.0

    coverage_checker_max_tokens: int = 2048
    coverage_checker_temperature: float = 0.1
    # Coverage is a bounded audit after a stopped Reasoner turn; keep it fast.
    coverage_checker_thinking_mode: bool = False

    # Macro checkpoints are compact control records, not another proof turn.
    # They run after first-pass modeling, truncated turns, and insufficient
    # coverage checks so the next Reasoner request retains its global target.
    macro_controller_max_tokens: int = 2048
    macro_controller_temperature: float = 0.0
    macro_controller_thinking_mode: bool = False
    macro_controller_timeout_seconds: float = 200
    macro_controller_max_attempts: int = 1
    macro_controller_enabled: bool = True
    # The controller uses a bounded Fast request to extract compact state.
    macro_controller_backend: str = "llm"
    # A controller checkpoint must never wait behind an active Reasoner
    # request.  On timeout or unavailable capacity it commits a local,
    # conservative checkpoint and immediately returns control to Reasoner.
    macro_controller_fallback_enabled: bool = True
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

    config = replace(_BASE_CONFIG)
    raw_skill_toggle = os.environ.get("INTERN_SKILL_ROUTING")
    if raw_skill_toggle is not None:
        config.skill_routing_enabled = raw_skill_toggle.strip().lower() in {
            "1", "true", "yes", "on", "enabled"
        }
    sandbox_python = os.environ.get("CODEAGENT_SANDBOX_PYTHON")
    if sandbox_python and sandbox_python.strip():
        config.compute_sandbox_python = sandbox_python.strip()
    return config


DEFAULT_CONFIG = _BASE_CONFIG


__all__ = ["AgentConfig", "DEFAULT_CONFIG", "load_agent_config"]
