from experiment.codeagent_diagnostic_benchmark_v1 import (
    CASES,
    _build_cases,
    _segment_count,
    sandbox_benchmark,
    score_result,
    summarize,
)


def test_diagnostic_manifest_has_one_hundred_oracle_cases() -> None:
    assert len(CASES) == 100
    assert {case.category for case in CASES} == {
        "normal", "semantic", "repair", "persistence", "pressure"
    }
    assert len({case.case_id for case in CASES}) == 100
    assert CASES == _build_cases()


def test_semantic_oracles_are_definition_based() -> None:
    assert _segment_count((0, 0, 1, 0), 0) == 2
    assert _segment_count((1, 1, 1), 0) == 0
    assert _segment_count((0, 0, 0), 0) == 1


def test_score_separates_execution_semantics_and_unsupported_result() -> None:
    case = CASES[0]
    result = {
        "status": "validated",
        "execution_ok": True,
        "stdout": f"answer = {case.oracle + 1}",
        "attempts": [{
            "execution": {"accepted": True, "returncode": 0, "timed_out": False,
                           "stdout": f"answer = {case.oracle + 1}"},
        }],
        "code_repair_count": 0,
    }
    row = score_result(case, result)
    assert row["first_run_executable"] is True
    assert row["semantic_correct"] is False
    assert row["unsupported_result"] is True


def test_release_summary_has_explicit_gates() -> None:
    rows = [{
        "category": "normal", "passed": True, "intent_accurate": True,
        "first_run_executable": True, "semantic_correct": True,
        "exact_result_correct": True, "repair_eligible": False,
        "repair_success": False, "one_shot_repair": False,
        "regressions": 0, "unsupported_result": False, "repairs": 0,
        "elapsed_seconds": 0.1,
    }]
    summary = summarize(rows, {"success_rate": 1.0})
    assert summary["gates"]["exact_accuracy"] is True
    assert summary["release_ready"] is True


def test_sandbox_benchmark_has_independent_success_record() -> None:
    result = sandbox_benchmark(3)
    assert result["runs"] == 3
    assert result["successes"] == 3
    assert result["success_rate"] == 1.0
