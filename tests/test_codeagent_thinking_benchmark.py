import pytest

from experiment.codeagent_persistent_fault_stress import trial
from experiment.codeagent_thinking_benchmark import MAIN_NAMES, ROBUST_NAMES, SETTINGS, maintenance_review
from experiment.intern_coding_v0_tasks import CASES


def test_current_300_second_suite_covers_ten_tasks_and_frozen_thinking_settings():
    assert len(MAIN_NAMES) == len(set(MAIN_NAMES)) == 10
    assert len(ROBUST_NAMES) == len(set(ROBUST_NAMES)) == 10
    assert not set(MAIN_NAMES) & set(ROBUST_NAMES)
    assert set(MAIN_NAMES + ROBUST_NAMES) <= {case.name for case in CASES}
    assert SETTINGS["task_budget_seconds"] == 300
    assert SETTINGS["max_output_tokens"] == 4096
    assert SETTINGS["thinking_mode"] and not SETTINGS["main_reasoner"]


def test_deleted_helpers_are_not_recorded_as_preserved():
    case = next(case for case in CASES if case.name == "semantic_zero_segments")
    assert not maintenance_review(case, "def solve(values): return 0")["functions_retained"]
    assert maintenance_review(case, case.seed_code)["functions_retained"]


@pytest.mark.parametrize("index", range(10))
def test_engineering_faults_distinguish_recovery_from_safe_rejection(index):
    row = trial(index)
    assert row["passed"] and not row["crashed"] and not row["unsupported_result"]
    assert row["expected_outcome"] == (
        "safe_rejection" if index in {2, 3, 7} else "recovery"
    )
