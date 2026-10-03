from experiment.codeagent_graduation_benchmark import (
    GRADUATION_THRESHOLDS,
    score_rows,
)


def test_graduation_requires_all_evidence_fields() -> None:
    report = score_rows([{"status": "validated", "passed": True}])
    assert report["release_ready"] is False
    assert report["metrics"]["context_continuity"] is None
    assert report["gates"]["traceability"] is False


def test_graduation_scores_strict_trace_and_patch_metrics() -> None:
    trace = {
        "task_present": True,
        "code_present": True,
        "execution_recorded": True,
        "verification_recorded": True,
        "returned_from_validated_attempt": True,
    }
    row = {
        "status": "validated",
        "passed": True,
        "intent_accurate": True,
        "constraint_preserved": True,
        "context_continuity": True,
        "state_preserved": True,
        "state_total_units": 1,
        "state_preserved_units": 1,
        "representation_drift": False,
        "final_implementation_success": True,
        "converged": True,
        "root_cause_localized": True,
        "failure_recovered": True,
        "repair_success": True,
        "repair_eligible": True,
        "same_failure_loop": False,
        "semantic_correct": True,
        "silent_semantic_error": False,
        "false_verification": False,
        "regression": False,
        "failure_recovered": True,
        "unsupported_result": False,
        "timed_out": False,
        "traceability": trace,
        "patch_history": [{"local_patch": True, "rewrite_detected": False}],
        "dev_accuracy": 1.0,
        "hidden_accuracy": 1.0,
    }
    report = score_rows(
        [row],
        repeats=[{"agreed": True, "repeat_passed": True}],
        wrong_verifier=[{"passed": True}],
        dev_accuracy=1.0,
        hidden_accuracy=1.0,
    )
    assert report["release_ready"] is True
    assert all(report["gates"].values())
    assert report["metrics"]["patch_locality_rate"] == 1.0


def test_graduation_thresholds_include_hard_fail_closed_gates() -> None:
    assert GRADUATION_THRESHOLDS["unsupported_result_rate"] == ("==", 0.0)
    assert GRADUATION_THRESHOLDS["traceability"] == ("==", 1.0)
    assert GRADUATION_THRESHOLDS["wrong_verifier_recovery"] == (">=", 0.92)
