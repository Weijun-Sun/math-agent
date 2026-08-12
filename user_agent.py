"""竞赛平台的官方推理代理入口。"""

from __future__ import annotations

from math_agent.agent_algorithms.pipeline import InternSolve


class ReasoningAgent:
    """平台使用的唯一官方求解类。"""

    def __init__(self, client, *args, **kwargs):
        if not callable(getattr(client, "chat", None)):
            raise TypeError("ReasoningAgent 需要平台官方的 client.chat() 方法。")
        self.client = client
        self._pipeline = InternSolve(client)

    def solve(self, problem: str, metadata: dict) -> dict:
        idx = metadata.get("idx") if isinstance(metadata, dict) else None
        try:
            return self._pipeline.solve(problem, metadata)
        except Exception as exc:  # noqa: BLE001 - 平台要求单题异常结构化返回。
            return {
                "idx": idx,
                "status": "error",
                "final_response": "",
                "error": {
                    "type": type(exc).__name__,
                    "message": str(exc),
                },
                "trace": [],
            }


__all__ = ["ReasoningAgent"]
