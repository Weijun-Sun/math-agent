"""带运行时记录的节点包装器。"""

from __future__ import annotations

from typing import Any, Callable

from math_agent.agent_algorithms.state import InternGraphState, normalize_node_result


def build_logged_node(agent: Any, node_name: str, callback: Callable[..., Any]):
    """把普通节点函数包装成 LangGraph 节点，并统一写入运行时检查点。"""

    def run(state: InternGraphState):
        runtime = getattr(agent, "workflow_runtime", None)
        if runtime is not None:
            runtime.before_node(state, node_name)
        result = normalize_node_result(callback(agent, state), state, node=node_name)
        if runtime is not None:
            result = runtime.commit_node_result(state, node_name, result)
            runtime.after_node(state, node_name, result)
        return result

    return run


__all__ = ["build_logged_node"]
