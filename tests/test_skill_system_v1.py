from __future__ import annotations

import json
from pathlib import Path

from math_agent.agent_ability.skill_system_v1.router import route_problem
from math_agent.agent_ability.skill_system_v1.evaluation.route_benchmark import evaluate as evaluate_routes
from math_agent.agent_ability.skill_system_v1.evaluation.skill_run_evaluator import evaluate as evaluate_ab
from math_agent.agent_ability.skill_system_v1.evaluation.skill_route_gate import evaluate as evaluate_route_gate


SKILL_ROOT = Path(__file__).resolve().parents[1] / "math_agent" / "agent_ability" / "skill_system_v1"


def _problem(idx: int) -> str:
    path = _problem_path()
    if path is None:
        raise FileNotFoundError("problems_new.jsonl")
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        row = json.loads(line)
        if int(row["idx"]) == idx:
            return row["problem"]
    raise AssertionError(idx)


def _problem_path() -> Path | None:
    candidates = [parent / "problems_new.jsonl" for parent in Path(__file__).resolve().parents]
    return next((candidate for candidate in candidates if candidate.is_file()), None)


def test_router_can_abstain_when_disabled() -> None:
    result = route_problem(_problem(0), enabled=False)
    assert result["decision"] == "NONE"
    assert result["selected_skill_ids"] == []
    assert result["subject_id"] == "NONE"
    assert result["context"] == ""


def test_catalog_has_exactly_one_skill_folder_for_each_of_18_subjects() -> None:
    catalog = json.loads((SKILL_ROOT / "catalog.json").read_text(encoding="utf-8"))
    subject_ids = [str(item["id"]) for item in catalog["subjects"]]
    folders = {
        item.name
        for item in (SKILL_ROOT / "subjects").iterdir()
        if item.is_dir()
    }
    assert len(subject_ids) == 18
    assert len(set(subject_ids)) == 18
    assert folders == set(subject_ids)
    for subject_id in subject_ids:
        skill_file = SKILL_ROOT / "subjects" / subject_id / "SKILL.md"
        assert skill_file.is_file()
        assert f"subject_id: {subject_id}" in skill_file.read_text(encoding="utf-8")


def test_route_shape_follows_v2_contract() -> None:
    schema = json.loads((SKILL_ROOT / "route_contract.schema.json").read_text(encoding="utf-8"))
    result = route_problem(_problem(0))
    assert schema["properties"]["version"]["const"] == result["version"]
    assert set(schema["required"]).issubset(result)
    assert result["subject_id"] == "discrete_mathematics"
    assert result["decision"] == "INJECT"
    assert result["skill_type"] == "METHOD"
    assert result["question_type_category"] == "complex_determined"
    assert result["selected_skill_ids"]


def test_declared_subject_id_is_a_valid_top_level_route_signal() -> None:
    result = route_problem(
        "Determine the answer using the stated finite constraints.",
        {"subject": "discrete_mathematics"},
    )
    assert result["decision"] == "INJECT"
    assert result["subject_id"] == "discrete_mathematics"


def test_unsupported_subject_returns_none_with_empty_context() -> None:
    result = route_problem(
        "A question about a subject absent from the catalog.",
        {"subject": "not_in_the_18_subjects"},
    )
    assert result["decision"] == "NONE"
    assert result["selected_skill_ids"] == []
    assert result["context"] == ""


def test_router_routes_representative_domains_through_real_problem_text() -> None:
    expected = {
        0: "method.discrete_structure",
        87: "knowledge.abstract_algebra",
        88: "knowledge.measure_integral",
        90: "method.random_processes",
        93: "knowledge.topology",
        96: "knowledge.operations_research",
        98: "knowledge.higher_algebra",
        99: "method.partial_differential_equations",
        100: "knowledge.numerical_analysis",
        105: "knowledge.statistical_inference",
        107: "knowledge.linear_regression",
    }
    for idx, skill_id in expected.items():
        result = route_problem(_problem(idx))
        assert result["decision"] == "INJECT", (idx, result)
        assert skill_id in result["selected_skill_ids"], (idx, result)


def test_router_does_not_use_answer_or_item_index() -> None:
    problem = _problem(0)
    left = route_problem(problem, {"idx": 0, "ground_truth": "20460"})
    right = route_problem(problem, {"idx": 999, "ground_truth": "a different answer", "subject": ""})
    assert left["selected_skill_ids"] == right["selected_skill_ids"]
    assert left["matched_subject"] == right["matched_subject"]


def test_generic_olympiad_problem_does_not_receive_unrelated_domain_skill() -> None:
    result = route_problem(_problem(73))
    assert result["decision"] == "NONE"


def test_skill_context_is_behavioral_and_not_an_answer_script() -> None:
    result = route_problem(_problem(0))
    context = result["context"]
    assert "20460" not in context
    assert "ground_truth" not in context
    assert "candidate answer" not in context.lower()
    assert "[problem_type_profile]" in context


def test_none_route_has_explicit_none_skill_type_and_empty_context() -> None:
    result = route_problem("Compute the requested value from the supplied data.")
    assert result["decision"] == "NONE"
    assert result["skill_type"] == "NONE"
    assert result["context"] == ""


def test_route_gate_fails_closed_when_expected_source_is_missing(tmp_path: Path) -> None:
    result = evaluate_route_gate(expected_source=tmp_path / "missing.jsonl")
    assert result["route_metrics_passed"] is True
    assert result["source_path_expected_present"] is False
    assert result["passed"] is False


def test_route_benchmark_reports_folder_and_abstention_gates() -> None:
    problem_path = _problem_path()
    assert problem_path is not None
    result = evaluate_routes(problem_path)
    assert result["catalog_integrity"]["passed"] is True
    assert result["route_contract_validity"] == 1.0
    assert result["exact_subject_routing_accuracy"] >= 0.85
    assert result["subject_recall_at_3"] >= 0.95
    assert result["none_abstention_accuracy_on_coverage_gaps"] >= 0.90
    assert result["passed"] is True


def test_ab_evaluator_does_not_count_none_gap_as_covered_precision(tmp_path: Path) -> None:
    routed_zero = route_problem(_problem(0))
    routed_gap = route_problem(_problem(62))
    baseline_path = tmp_path / "baseline.jsonl"
    routed_path = tmp_path / "routed.jsonl"
    baseline_path.write_text(
        json.dumps({"idx": 0, "correct": True}) + "\n" + json.dumps({"idx": 62, "correct": True}) + "\n",
        encoding="utf-8",
    )
    routed_path.write_text(
        json.dumps({"idx": 0, "correct": True, "skill_route": routed_zero})
        + "\n"
        + json.dumps({"idx": 62, "correct": True, "skill_route": routed_gap})
        + "\n",
        encoding="utf-8",
    )
    result = evaluate_ab(
        SKILL_ROOT / "evaluation" / "subject_coverage.json",
        baseline_path,
        routed_path,
    )
    assert result["route_precision_on_covered_manifest"] == 1.0
    assert result["none_accuracy"] == 1.0
