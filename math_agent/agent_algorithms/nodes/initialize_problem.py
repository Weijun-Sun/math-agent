"""根据已抽取题意初始化根目标、义务和求解图。"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any, Dict

from math_agent.agent_algorithms.schemas import RootGoalSpec
from math_agent.agent_algorithms.solve_graph import SolveGraphManager

from ..state import NodeResult, merge_solve_state, parsed_problem_from_graph_state


PROOF_ANSWER_TYPES = {"证明", "构造", "反例"}


def initialize_problem_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """把题意字段转换成后续求解链需要的确定性初始状态。"""

    del agent
    parsed = parsed_problem_from_graph_state(state)
    targets = [item.strip() for item in parsed.target.splitlines() if item.strip()]
    if not targets:
        raise ValueError("题意抽取结果没有可初始化的 target。")

    root_obligations = [
        {
            "obligation_id": f"root_{index}",
            "goal": target,
            "status": "open",
            "required": True,
            "closure_fact_ids": [],
        }
        for index, target in enumerate(targets, start=1)
    ]
    proof_obligations = (
        [
            {"id": f"goal_{index}", "goal": target, "status": "open"}
            for index, target in enumerate(targets, start=1)
        ]
        if parsed.answer_type in PROOF_ANSWER_TYPES
        else []
    )
    root_goal_spec = RootGoalSpec(
        target_predicate="prove" if proof_obligations else "value",
        relation="equals",
        value="?",
        answer_type=parsed.answer_type,
        required_obligations=[
            {"obligation_id": item["obligation_id"], "goal": item["goal"], "required": True}
            for item in root_obligations
        ],
    )

    solve_state = state.get("solve_state", {})
    graph = SolveGraphManager(
        solve_state.get("solution_graph", {}),
        problem=str(state.get("problem") or parsed.problem),
        problem_id=str(state.get("metadata", {}).get("idx") or ""),
    ).record_root_obligations(root_obligations)

    parsed_payload = dict(solve_state.get("parsed", {}) or {})
    parsed_payload["root_goal_spec"] = asdict(root_goal_spec)
    initialized = merge_solve_state(
        solve_state,
        current_phase="problem_initialized",
        parsed=parsed_payload,
        proof_obligations=proof_obligations,
        unresolved_obligations=list(proof_obligations),
        root_obligations=root_obligations,
        root_goal_spec=asdict(root_goal_spec),
        root_goal_status="NO_CANDIDATE",
        solution_graph=graph,
    )
    return {
        "solve_state": initialized,
        "trace": [
            {
                "step": "initialize_problem",
                "event_type": "problem_initialized",
                "content": {
                    "root_obligation_count": len(root_obligations),
                    "proof_obligation_count": len(proof_obligations),
                },
            }
        ],
    }


__all__ = ["initialize_problem_node"]
