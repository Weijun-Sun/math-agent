"""为一个活动数学计划步骤执行确定性路由。

规划器描述任务，但不控制工作流边；本模块把 ``task_type`` 和 ``obligation_type``
归约为系统无需再次调用模型即可路由的小型执行类别。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


PROOF_OBLIGATION_TYPES = {
    "implication",
    "necessity",
    "sufficiency",
    "existence",
    "uniqueness",
    "bound",
    "attainability",
    "base_case",
    "inductive_step",
    "case",
    "lemma",
    "termination",
    "contradiction",
}

CALCULATION_TASK_TYPES = {"compute", "enumerate", "deterministic_batch"}
PROOF_TASK_TYPES = {"prove", "bound", "classify"}
CONSTRUCTION_TASK_TYPES = {"construct"}
FALSIFICATION_TASK_TYPES = {"counterexample"}
EXPLORATION_TASK_TYPES = {"search", "formulate", "refine"}
VERIFICATION_TASK_TYPES = {"verify"}


@dataclass(frozen=True)
class StepRoute:
    """由系统拥有的单步骤执行分类。"""

    kind: str
    reasoner: str
    task_type: str
    obligation_type: str
    source: str

    def to_dict(self) -> dict[str, str]:
        return {
            "kind": self.kind,
            "reasoner": self.reasoner,
            "task_type": self.task_type,
            "obligation_type": self.obligation_type,
            "source": self.source,
        }


def classify_step(step: Any, *, unknown_reasoner: str = "reason") -> StepRoute:
    """在不拒绝不完整规划元数据的前提下对步骤分类。

    明确的计算任务优先于外观类似证明的义务元数据；证明义务会把原本含糊的
    derive、verify 或 unknown 步骤提升为证明模式。未知元数据沿用调用方现有工作流，
    因此分类不会成为新的阻塞门禁。
    """

    task_type = _field(step, "task_type").lower() or "unknown"
    obligation_type = _field(step, "obligation_type").lower()

    if task_type in CALCULATION_TASK_TYPES:
        return StepRoute("calculation", "reason", task_type, obligation_type, "task_type")
    if task_type in PROOF_TASK_TYPES:
        return StepRoute("proof", "proof_reason", task_type, obligation_type, "task_type")
    if obligation_type in PROOF_OBLIGATION_TYPES and task_type in {
        "unknown", "derive", "verify"
    }:
        return StepRoute(
            "proof", "proof_reason", task_type, obligation_type, "obligation_type"
        )
    if task_type == "derive":
        return StepRoute("calculation", "reason", task_type, obligation_type, "task_type")
    if task_type in CONSTRUCTION_TASK_TYPES:
        return StepRoute("construction", "reason", task_type, obligation_type, "task_type")
    if task_type in FALSIFICATION_TASK_TYPES:
        return StepRoute("falsification", "reason", task_type, obligation_type, "task_type")
    if task_type in VERIFICATION_TASK_TYPES:
        return StepRoute("verification", "reason", task_type, obligation_type, "task_type")
    if task_type in EXPLORATION_TASK_TYPES:
        return StepRoute("exploration", "reason", task_type, obligation_type, "task_type")

    default_reasoner = "proof_reason" if unknown_reasoner == "proof_reason" else "reason"
    return StepRoute("unknown", default_reasoner, task_type, obligation_type, "workflow_default")


def active_step_route(
    solve_state: Mapping[str, Any] | None,
    *,
    unknown_reasoner: str = "reason",
) -> StepRoute:
    """返回序列化 SolveState 中当前步骤的路由。"""

    state = solve_state if isinstance(solve_state, Mapping) else {}
    plan = state.get("plan_state", {})
    plan = plan if isinstance(plan, Mapping) else {}
    step_id = str(state.get("current_step_id") or plan.get("current_step_id") or "").strip()
    steps = plan.get("steps", {})
    steps = steps if isinstance(steps, Mapping) else {}
    step = steps.get(step_id, {}) if step_id else {}
    return classify_step(step, unknown_reasoner=unknown_reasoner)


def _field(step: Any, name: str) -> str:
    if isinstance(step, Mapping):
        value = step.get(name)
    else:
        value = getattr(step, name, "")
    return str(value or "").strip()


__all__ = [
    "CALCULATION_TASK_TYPES",
    "PROOF_OBLIGATION_TYPES",
    "PROOF_TASK_TYPES",
    "StepRoute",
    "active_step_route",
    "classify_step",
]
