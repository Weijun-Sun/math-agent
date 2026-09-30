"""The local oracle must not confuse execution success with task success."""

from experiment.live_codeagent_benchmark import _score_attempts, _summary


def test_first_run_uses_oracle_and_sandbox_record():
    attempts = [
        {"execution": {"accepted": True, "returncode": 0, "stdout": "answer = 4"},
         "validation": {"status": "PASS"}},
        {"execution": {"accepted": True, "returncode": 0, "stdout": "answer = 5"},
         "validation": {"status": "PASS"}},
    ]
    first = _score_attempts(attempts, 5)
    assert first["first_run_actual"] == 4
    assert first["first_run_correct"] is False
    assert first["first_run_verified"] is False


def test_summary_separates_first_run_from_repaired_success():
    rows = [
        {"passed": True, "first_run_correct": False, "elapsed_seconds": 31},
        {"passed": True, "first_run_correct": True, "elapsed_seconds": 10},
        {"passed": False, "first_run_correct": False, "elapsed_seconds": 42},
    ]
    summary = _summary(rows)
    assert summary["final_success"]["rate"] == 2 / 3
    assert summary["first_run_success"]["rate"] == 1 / 3
    assert summary["first_run_verified"]["rate"] == 0
    assert summary["recovery"]["rate"] == 1 / 2
    assert summary["latency_seconds"]["median"] == 31


def test_failure_signatures_count_only_repeated_nonempty_errors():
    attempts = [
        {"execution": {}, "validation": {"failure_signature": "KeyError:missing key"}},
        {"execution": {}, "validation": {"failure_signature": "KeyError:missing key"}},
        {"execution": {}, "validation": {"failure_signature": ""}},
    ]
    assert _score_attempts(attempts, 3)["repeated_failure_pairs"] == 1
