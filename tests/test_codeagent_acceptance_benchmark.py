from collections import Counter

from experiment.codeagent_acceptance_benchmark import (
    AcceptanceCase,
    CASES,
    THRESHOLDS,
    _build_cases,
    _persisted_row,
    sandbox_benchmark,
    score_result,
    summarize,
)


def test_persistence_intermediate_outputs_are_not_repair_regressions() -> None:
    case = AcceptanceCase(
        "persistence_test", "persistence", "", 10, mode="persistence", split="dev"
    )
    result = {
        "status": "validated",
        "stdout": "answer = 10\n",
        "execution_ok": True,
        "code": "print('answer = 10')\nassert True",
        "attempts": [
            {"execution": {"accepted": True, "returncode": 0, "stdout": "answer = 10\n"}},
            {"execution": {"accepted": True, "returncode": 0, "stdout": "answer = 0\n"}},
            {"execution": {"accepted": True, "returncode": 0, "stdout": "answer = 10\n"}},
        ],
        "code_repair_count": 2,
        "patch_history": [
            {"kind": "evolution", "local_patch": True},
            {"kind": "evolution", "local_patch": True},
        ],
    }
    row = score_result(case, result)
    assert row["regressions"] == 0


def test_repair_regression_remains_visible() -> None:
    case = AcceptanceCase(
        "repair_test", "repair", "", 10, mode="repair", split="dev"
    )
    result = {
        "status": "validated",
        "stdout": "answer = 10\n",
        "execution_ok": True,
        "code": "print('answer = 10')\nassert True",
        "attempts": [
            {"execution": {"accepted": True, "returncode": 0, "stdout": "answer = 10\n"}},
            {"execution": {"accepted": True, "returncode": 1, "stdout": "answer = 0\n"}},
            {"execution": {"accepted": True, "returncode": 0, "stdout": "answer = 10\n"}},
        ],
        "code_repair_count": 2,
        "patch_history": [
            {"kind": "repair", "local_patch": True},
            {"kind": "repair", "local_patch": True},
        ],
    }
    row = score_result(case, result)
    assert row["regressions"] == 1


def _passing_row(category: str = "normal") -> dict[str, object]:
    return {
        "category": category,
        "passed": True,
        "intent_accurate": True,
        "first_run_applicable": True,
        "first_run_executable": True,
        "semantic_correct": True,
        "exact_result_correct": True,
        "repair_eligible": False,
        "repair_success": False,
        "one_shot_repair": False,
        "regressions": 0,
        "unsupported_result": False,
        "state_preserved_units": 0,
        "state_total_units": 0,
        "repairs": 0,
        "requests": 3,
        "sandbox_runs": 1,
        "elapsed_seconds": 0.1,
    }


def test_acceptance_manifest_is_stratified_70_30() -> None:
    assert CASES == _build_cases()
    assert len(CASES) == 100
    assert Counter(case.category for case in CASES) == {
        "normal": 40,
        "semantic": 20,
        "repair": 20,
        "persistence": 10,
        "pressure": 10,
    }
    assert Counter(case.split for case in CASES) == {"dev": 70, "holdout": 30}
    for category, expected_holdout in {
        "normal": 12,
        "semantic": 6,
        "repair": 6,
        "persistence": 3,
        "pressure": 3,
    }.items():
        assert sum(
            case.category == category and case.split == "holdout" for case in CASES
        ) == expected_holdout


def test_acceptance_thresholds_match_release_contract() -> None:
    assert THRESHOLDS == {
        "intent_accuracy": (">=", 0.95),
        "first_run_executable": (">=", 0.90),
        "semantic_correctness": (">=", 0.95),
        "exact_accuracy": (">=", 0.95),
        "repair_success": (">=", 0.90),
        "one_shot_repair": (">=", 0.80),
        "regression_rate": ("<=", 0.03),
        "repeat_agreement": (">=", 0.98),
        "unsupported_result_rate": ("==", 0.0),
        "state_preservation": (">=", 0.97),
        "sandbox_success": (">=", 0.99),
        "timeout_unrecovered_rate": ("<=", 0.03),
        "minimum_category_success": (">=", 0.85),
    }


def test_summary_uses_only_real_repair_and_first_run_denominators() -> None:
    normal = _passing_row()
    repair = {
        **_passing_row("repair"),
        "first_run_applicable": False,
        "first_run_executable": False,
        "repair_eligible": True,
        "repair_success": True,
        "one_shot_repair": True,
        "repairs": 1,
    }
    persistence = {
        **_passing_row("persistence"),
        "state_preserved_units": 13,
        "state_total_units": 13,
    }
    repeats = [{"agreed": True}]
    summary = summarize(
        [normal, repair, persistence],
        repeats=repeats,
        sandbox={"success_rate": 1.0},
    )
    assert summary["metrics"]["first_run_executable"] == 1.0
    assert summary["metrics"]["repair_success"] == 1.0
    assert summary["metrics"]["one_shot_repair"] == 1.0
    assert summary["metrics"]["state_preservation"] == 1.0


def test_score_flags_validated_wrong_answer_as_unsupported() -> None:
    case = next(case for case in CASES if case.mode == "solve" and case.oracle is not None)
    result = {
        "status": "validated",
        "execution_ok": True,
        "stdout": f"answer = {case.oracle + 1}",
        "code": "assert 1 + 1 == 2\nprint('answer =', 0)",
        "attempts": [{
            "code_attempt": 0,
            "code": "print(0)",
            "execution": {
                "accepted": True,
                "returncode": 0,
                "timed_out": False,
                "stdout": f"answer = {case.oracle + 1}",
            },
            "validation": {"status": "PASS"},
        }],
        "compute_request_count": 3,
        "code_repair_count": 0,
    }
    row = score_result(case, result)
    assert row["passed"] is False
    assert row["unsupported_result"] is True
    assert row["semantic_correct"] is False


def test_holdout_persistence_redacts_diagnostics_and_values() -> None:
    row = {
        "case_id": "hidden",
        "split": "holdout",
        "category": "normal",
        "mode": "solve",
        "passed": False,
        "expected": 123,
        "actual": 456,
        "reason": "secret diagnostic",
        "attempt_diagnostics": [{"code": "secret"}],
        "status": "validated",
    }
    persisted = _persisted_row(row)
    assert persisted["case_id"] == "hidden"
    assert "expected" not in persisted
    assert "actual" not in persisted
    assert "reason" not in persisted
    assert "attempt_diagnostics" not in persisted


def test_acceptance_sandbox_probe_is_independent() -> None:
    result = sandbox_benchmark(3)
    assert result["runs"] == 3
    assert result["successes"] == 3
    assert result["success_rate"] == 1.0
