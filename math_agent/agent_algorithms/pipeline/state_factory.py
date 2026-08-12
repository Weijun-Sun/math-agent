"""初始图状态构造。

这里集中处理平台 metadata、运行次数限制、session/run/problem 标识。
节点不需要知道这些入口细节，只消费标准化后的图状态。
"""

from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.nodes import reason_actions as actions
from math_agent.agent_algorithms.runtime.state_schema import canonicalize_solve_state
from math_agent.agent_algorithms.state import (
    InternGraphState,
    initial_solve_state,
)


def build_initial_graph_state(
    problem: str,
    metadata: Dict[str, Any],
    config: AgentConfig,
) -> InternGraphState:
    """把平台输入整理成 LangGraph 可以直接运行的初始状态。"""

    session_id = str(metadata.get("session_id") or actions.new_id("session"))
    run_id = str(metadata.get("run_id") or actions.new_id("run"))
    problem_id = str(
        metadata.get("problem_id")
        or metadata.get("idx")
        or "problem_unknown"
    )

    runtime_limits = dict(metadata)
    runtime_limits.setdefault("max_reroutes", 1)
    runtime_limits.setdefault("max_reasoning_rounds", config.max_reasoning_rounds)
    runtime_limits.setdefault(
        "max_model_request_failures",
        config.max_model_request_failures,
    )
    runtime_limits.setdefault("max_replans", config.max_replans)
    runtime_limits["planning_requested"] = True

    solve_state = initial_solve_state(runtime_limits, session_id=session_id)
    solve_state.update(
        {
            "problem": problem,
            "run_id": run_id,
            "problem_id": problem_id,
            "original_problem": problem,
        }
    )

    return {
        "problem": problem,
        "metadata": dict(metadata),
        "session_id": session_id,
        "solve_state": canonicalize_solve_state(
            solve_state,
            problem_id=problem_id,
            run_id=run_id,
        ),
        "event_log": [
            {
                "event_id": "event_00001",
                "node": "input",
                "step": "input",
                "event_type": "problem_received",
                "content": {
                    "idx": metadata.get("idx", 0),
                    "problem": problem,
                },
            }
        ],
    }
