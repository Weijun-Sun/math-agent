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
    local_max_concurrency: int = 4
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
    intern_timeout_retries: int = 3
    intern_rate_limit_breaker: int = 2
    intern_rate_limit_base_delay: float = 3.0

    graph_recursion_limit: int = 512
    problem_timeout_seconds: float = 20 * 60
    max_total_requests_per_problem: int = 100
    request_finalize_threshold_per_problem: int = 95

    reasoner_temperature: float = 0.1
    proof_economy_enabled: bool = False
    strict_action_deadline: bool = False
    fast_first_solve: bool = False
    control_feedback_in_messages: bool = False
    compute_single_fast: bool = False
    compute_bounded_contract: bool = False
    ensemble_enabled: bool = True
    ensemble_lanes: int = 4
    ensemble_reasoner_temperature: float = 0.7
    ensemble_reasoner_max_tokens: int = 4096
    ensemble_lane_seconds: float = 900.0
    ensemble_review_seconds: float = 240.0
    ensemble_review_max_tokens: int = 5000
    reasoner_compact_tool_call: bool = False
    coverage_certificate_audit: bool = False
    # The same Reasoner starts by clarifying the problem in one bounded turn.
    reasoner_first_round_max_tokens: int = 5000
    reasoner_max_tokens: int = 5000
    # A required native call needs enough room for four self-contained fields,
    # but must not become another full mathematical derivation.
    reasoner_forced_tool_max_tokens: int = 2048
    reasoner_thinking_mode: bool = True
    # Bound each provider request made by the Reasoner. This is not the
    # CodeAgent lifecycle budget: a native tool call still owns its separate
    # 300-second task window below.
    reasoner_request_timeout_seconds: float = 300
    # Summarize older solving turns; preserve the original
    # system, problem and latest raw turn.
    history_compression_enabled: bool = True
    history_compression_threshold_tokens: int = 14000
    history_compression_max_tokens: int = 4096
    history_compression_temperature: float = 0.0
    history_compression_thinking_mode: bool = False
    history_compression_timeout_seconds: float = 240.0
    # Local runs use the compute tool unless explicitly disabled.
    enable_compute_tool: bool = True
    # Skills stay opt-in while the core reasoning loop is evaluated.  This
    # keeps process-control and CodeAgent measurements independent of routing.
    skill_routing_enabled: bool = False
    # Optional method-only hints are retrieved locally and appended to one
    # formal Reasoner request. They never become persistent conversation turns.
    math_heuristics_enabled: bool = True
    math_heuristics_max_hints: int = 1
    # Coverage is a bounded control action.  It must never consume the whole
    # remaining item budget while waiting for a provider response.
    coverage_checker_timeout_seconds: float = 120.0
    # Keep one CodeAgent execution per Reasoner turn. A later Reasoner turn
    # may request another independent computation.
    max_compute_agent_calls_per_turn: int = 1
    # Reasoner never retries inside one request. Empty responses are counted
    # across external workflow rounds instead.
    reasoner_empty_response_retries: int = 0
    reasoner_empty_stop_retry_delay_seconds: float = 3.0
    reasoner_empty_stop_max_attempts: int = 3
    # Production routing trusts native function calls. Text-shaped tool-call
    # recovery is kept only as an explicit compatibility experiment because
    # broad prose recovery can turn a truncated derivation into a tool task.
    reasoner_allow_prose_tool_recovery: bool = False
    # Recover explicit compute commitments that did not produce a native call.
    # Ordinary Reasoner turns still use auto; each recovery uses an external
    # workflow turn rather than another request inside the Reasoner node.
    reasoner_force_compute_on_explicit_bottleneck: bool = True
    reasoner_force_compute_on_explicit_action: bool = True
    reasoner_tool_route_recovery_attempts: int = 1
    # Normal progress is time-driven, but one pathological item must not spend
    # the batch-wide provider budget forever. This is an outer-round circuit
    # breaker, not an inner Reasoner retry loop.
    reasoner_max_external_rounds: int = 20
    # A repeated assistant turn receives one state-level correction. Repeating
    # again enters best-effort formatting instead of issuing more requests.
    reasoner_stagnation_recovery_attempts: int = 1
    # Initial coding turn is deliberately short. Its assistant response is
    # retained, then a focused user turn asks CodeAgent to emit code directly.
    compute_agent_first_round_max_tokens: int = 256
    compute_agent_max_tokens: int = 6656
    compute_execution_strategy: str = "adaptive"
    # One ceiling for API waits, execution, repair and verification combined.
    compute_task_budget_seconds: float = 300.0
    # Provider waits use the same ceiling as the complete compute lifecycle.
    # The lifecycle deadline still limits every request to its remaining time.
    compute_request_timeout_seconds: float = 300.0
    compute_recovery_request_timeout_seconds: float = 300.0
    compute_modeling_max_tokens: int = 4096
    compute_coding_max_tokens: int = 4096
    compute_repair_max_tokens: int = 4096
    compute_revision_max_tokens: int = 4096
    # Deterministic finite computations benefit from stable generation across
    # repeats; the CodeAgent still receives Sandbox feedback for correction.
    compute_agent_temperature: float = 0.0
    compute_verify_max_tokens: int = 4096
    compute_max_model_revisions: int = 2
    # One execution repair is allowed. A second execution failure is returned
    # to the Reasoner instead of starting another CodeAgent repair turn.
    compute_max_code_repairs: int = 1
    compute_max_total_requests: int = 3
    compute_max_same_failures: int = 2
    # The persistent solver retains its complete conversation; at this bound
    # it returns UNRESOLVED rather than silently resetting the workspace.
    compute_session_max_chars: int = 50000
    # A finite DP/search may need more than a trivial arithmetic timeout; the
    # per-item deadline remains the outer bound.
    compute_timeout_seconds: float = 30.0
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
    # The checker is auxiliary. Two consecutive unavailable responses should
    # not trap the complete solve in an auxiliary-request loop.
    coverage_unavailable_max_attempts: int = 2

    # Macro checkpoints are compact control records, not another proof turn.
    # They run after first-pass modeling, truncated turns, and insufficient
    # coverage checks so the next Reasoner request retains its global target.
    macro_controller_max_tokens: int = 2048
    macro_controller_temperature: float = 0.0
    macro_controller_thinking_mode: bool = False
    macro_controller_timeout_seconds: float = 200
    macro_controller_max_attempts: int = 1
    macro_controller_enabled: bool = True
    # State extraction is a bounded Fast request, not another reasoning turn.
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
