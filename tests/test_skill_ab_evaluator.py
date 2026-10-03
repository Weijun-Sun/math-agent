from __future__ import annotations

import hashlib
import json
from pathlib import Path

from math_agent.agent_ability.skill_system_v1.evaluation.skill_run_evaluator import (
    _answer_equivalent,
    evaluate,
)
from math_agent.agent_ability.skill_system_v1.router import route_problem


def _trace_row(final_response: str, route: dict, correct: bool) -> dict:
    return {
        "status": "success",
        "final_response": final_response,
        "correct": correct,
        "rounds": 1,
        "trace": [{"event_type": "answer_finalized"}],
        "skill_route": route,
        "macro_state": {"sufficiency": "ready"},
        "macro_metrics": {"checkpoint_count": 1},
    }


def test_answer_equivalence_accepts_wrappers_and_simple_numeric_forms() -> None:
    assert _answer_equivalent(r"<answer>\boxed{\frac{1}{2}}</answer>", "0.5")
    assert _answer_equivalent("<answer>2.0</answer>", "2")
    assert not _answer_equivalent("<answer>3</answer>", "2")


def test_strict_pair_passes_only_with_positive_covered_gain(tmp_path: Path) -> None:
    problem_path = tmp_path / "problems.jsonl"
    problem_path.write_text(
        json.dumps({"idx": 0, "problem": "Count permutations on a finite graph."})
        + "\n"
        + json.dumps({"idx": 1, "problem": "Generic requested value."})
        + "\n",
        encoding="utf-8",
    )
    routed = route_problem("Count permutations on a finite graph.")
    none = route_problem("Generic requested value.")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "subjects": [
                    {
                        "idx": 0,
                        "subject_id": "discrete_mathematics",
                        "status": "covered",
                        "accepted_skill_ids": ["domain.discrete_mathematics"],
                    },
                    {
                        "idx": 1,
                        "subject_id": "advanced_courses",
                        "status": "coverage_gap",
                        "accepted_skill_ids": [],
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    answers = tmp_path / "answers.jsonl"
    answers.write_text(
        json.dumps({"idx": 0, "answer": "2"})
        + "\n"
        + json.dumps({"idx": 1, "answer": "0.5"})
        + "\n",
        encoding="utf-8",
    )
    baseline = tmp_path / "baseline.jsonl"
    baseline.write_text(
        json.dumps({"idx": 0, **_trace_row("<answer>1</answer>", route_problem("", enabled=False), False)})
        + "\n"
        + json.dumps({"idx": 1, **_trace_row("<answer>0.5</answer>", none, True)})
        + "\n",
        encoding="utf-8",
    )
    routed_path = tmp_path / "routed.jsonl"
    routed_path.write_text(
        json.dumps({"idx": 0, **_trace_row("<answer>2</answer>", routed, True)})
        + "\n"
        + json.dumps({"idx": 1, **_trace_row("<answer>0.5</answer>", none, True)})
        + "\n",
        encoding="utf-8",
    )
    pair = tmp_path / "pair.json"
    pair.write_text(
        json.dumps(
            {
                "input_sha256": hashlib.sha256(problem_path.read_bytes()).hexdigest(),
                "same_input": True,
                "same_model": True,
                "same_budgets": True,
                "baseline": {"skill_routing_enabled": False},
                "routed": {"skill_routing_enabled": True},
            }
        ),
        encoding="utf-8",
    )
    report = evaluate(
        manifest,
        baseline,
        routed_path,
        answers_path=answers,
        problems_path=problem_path,
        pair_manifest_path=pair,
    )
    assert report["covered_routing_gain"] == 1.0
    assert report["passed_input_integrity"] is True
    assert report["release_ready"] is True


def test_strict_pair_fails_closed_without_pair_metadata(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"subjects": []}), encoding="utf-8")
    baseline = tmp_path / "baseline.jsonl"
    routed = tmp_path / "routed.jsonl"
    baseline.write_text("", encoding="utf-8")
    routed.write_text("", encoding="utf-8")
    report = evaluate(manifest, baseline, routed)
    assert report["pair_manifest"]["valid"] is False
    assert report["release_ready"] is False
