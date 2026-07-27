# OpenAI-Math 题意抽取节点：调用读题能力并生成结构化 ParsedProblem。
from __future__ import annotations

from dataclasses import asdict
from typing import Any, Dict

from ..state import NodeResult


def extract_problem_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    idx = state.get("idx", 0)
    parsed, diagnostics = agent._extract_problem(state["raw_problem"], idx)
    payload = asdict(parsed)
    solve_state = agent._merge_solve_state(
        state.get("solve_state", {}),
        current_phase="extract",
        parsed=payload,
        problem_spec={
            "idx": idx,
            "target": parsed.target,
            "problem_type": parsed.problem_type,
            "variables": parsed.variables,
            "conditions": parsed.conditions,
            "part_count": parsed.part_count,
            "is_multi_part": parsed.is_multi_part,
            "answer_format": parsed.answer_format,
        },
        subproblems=[asdict(part) for part in parsed.parts],
        verified_facts=agent._facts_from_parsed(parsed),
    )
    solve_state, observation = agent._commit_observation(
        solve_state,
        request_id=f"extract_{idx}",
        source={"type": "parser", "name": "extract_problem"},
        status="success",
        result={
            "problem_type": parsed.problem_type,
            "variables": parsed.variables,
            "conditions_count": len(parsed.conditions),
            "part_count": parsed.part_count,
        },
        result_type="parsed_problem",
        verified=True,
        phase="extract",
    )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "extract",
                "event_type": "problem_understood",
                "content": {
                    **payload,
                    **diagnostics,
                },
            }
        ],
    }

