"""LangGraph 主流水线运行器。

这个文件只负责“调度一次完整求解”：

1. 建立运行环境；
2. 构造初始图状态；
3. 调用 LangGraph 工作流；
4. 在异常时写入中文错误协议；
5. 将最终状态整理成平台需要的公开返回结构。

具体的题意抽取、路由、规划、逐步推理、检查与答案整理仍然放在各自节点中。
这样主线保持短，节点职责保持清楚。
"""

from __future__ import annotations

from typing import Any

from math_agent.agent_algorithms.bootstrap import build_environment
from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.pipeline.errors import build_graph_error_state
from math_agent.agent_algorithms.pipeline.result_normalizer import normalize_final_state
from math_agent.agent_algorithms.pipeline.state_factory import build_initial_graph_state
from math_agent.agent_algorithms.runtime import (
    LocalCheckpointStore,
    LocalMemoryStore,
    LocalWorkflowRuntime,
)
from math_agent.agent_algorithms.workflows import build_workflow


class InternSolve:
    """装配并执行一次 Intern 数学求解流程。"""

    def __init__(self, client: Any, config: AgentConfig | None = None) -> None:
        self.client = client
        self.config = config or AgentConfig()
        self.environment = build_environment(self.client, self.config)
        self.workflow = build_workflow(self.environment)

    def solve(self, problem: str, metadata: dict) -> dict:
        """执行单题主流程，并返回平台公开结构。"""

        if not isinstance(metadata, dict):
            raise TypeError("metadata 必须是平台提供的字典。")

        runtime_metadata = metadata.copy()
        graph_state = build_initial_graph_state(
            problem=problem,
            metadata=runtime_metadata,
            config=self.config,
        )
        run_id = str(graph_state["solve_state"].get("run_id") or "run_unknown")
        self._prepare_runtime(runtime_metadata)

        recovery_attempts = 0
        while True:
            try:
                final_state = self.workflow.invoke(
                    graph_state,
                    config={
                        "recursion_limit": int(
                            getattr(self.config, "graph_recursion_limit", 200)
                        ),
                        "configurable": {"thread_id": run_id},
                    },
                )
                self.environment.workflow_runtime.save_final(final_state)
                break
            except Exception as exc:  # noqa: BLE001 - 单题失败要隔离成结构化错误。
                max_recovery = max(
                    0,
                    int(getattr(self.config, "max_checkpoint_recovery_attempts", 1)),
                )
                restored_state = self._try_restore_from_checkpoint(
                    run_id=run_id,
                    exc=exc,
                    recovery_attempts=recovery_attempts,
                    max_recovery=max_recovery,
                )
                if restored_state is not None:
                    recovery_attempts += 1
                    graph_state = restored_state
                    continue

                reduced_state = (
                    self.environment.workflow_runtime.restore_latest(run_id)
                    or graph_state
                )
                reduced_state = self.environment.workflow_runtime.reduce_runtime_error(
                    reduced_state,
                    {
                        "错误码": "工作流执行错误",
                        "错误信息": f"{type(exc).__name__}: {exc}",
                    },
                )
                final_state = build_graph_error_state(exc, reduced_state)
                self.environment.workflow_runtime.save_final(
                    final_state,
                    node="workflow_error",
                )
                break

        return normalize_final_state(final_state)

    def _prepare_runtime(self, metadata: dict) -> None:
        """为本次求解准备检查点与内存存储。"""

        checkpoint_root = (
            metadata.get("checkpoint_dir")
            or getattr(self.config, "checkpoint_dir", "")
            or ""
        )
        memory_root = (
            metadata.get("memory_dir")
            or getattr(self.config, "memory_dir", "")
            or ""
        )
        self.environment.workflow_runtime = LocalWorkflowRuntime(
            checkpointer=LocalCheckpointStore(
                root=str(checkpoint_root) or None,
                retention=int(getattr(self.config, "checkpoint_retention", 128)),
            ),
            store=LocalMemoryStore(str(memory_root) or None),
        )

    def _try_restore_from_checkpoint(
        self,
        run_id: str,
        exc: Exception,
        recovery_attempts: int,
        max_recovery: int,
    ) -> dict | None:
        """尝试从最近检查点恢复；不可恢复时返回 None。"""

        snapshot = self.environment.workflow_runtime.latest(run_id)
        restored = self.environment.workflow_runtime.restore_latest(run_id)
        if (
            recovery_attempts >= max_recovery
            or snapshot is None
            or restored is None
            or not str(snapshot.current_node or "").strip()
        ):
            return None

        if snapshot.pending_writes:
            restored["resume_from_node"] = str(snapshot.current_node)
            restored["resume_node"] = "__continue__"
        else:
            restored["resume_node"] = str(snapshot.current_node)

        events = list(restored.get("event_log", []) or [])
        attempt = recovery_attempts + 1
        events.append(
            {
                "event_id": f"event_checkpoint_restore_{attempt}",
                "event_type": "checkpoint_restored",
                "node": str(snapshot.current_node),
                "step": str(snapshot.current_node),
                "run_id": run_id,
                "problem_id": snapshot.problem_id,
                "graph_version_before": snapshot.graph_version,
                "graph_version_after": snapshot.graph_version,
                "content": {
                    "attempt": attempt,
                    "source": snapshot.source,
                    "pending_write_count": len(snapshot.pending_writes),
                    "error": f"{type(exc).__name__}: {exc}",
                },
            }
        )
        restored["event_log"] = events
        return restored
