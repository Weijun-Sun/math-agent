from experiment.stress_codeagent_benchmark import CASES, _first_witness, _row


def test_stress_cases_have_independent_expected_results_and_unique_names():
    assert len(CASES) == len({case.name for case in CASES}) == 10
    assert all(isinstance(case.oracle, int) for case in CASES)
    assert _first_witness() == int("0001010101", 2)
    assert next(case.oracle for case in CASES if case.name == "wraparound_direction") == 2
    assert next(case.oracle for case in CASES if case.name == "int_tuple_repair") == 3


def test_diagnostic_requires_both_original_count_and_invalid_verifier():
    case = CASES[0]
    base = {"status": "validated", "execution_ok": True, "attempts": []}
    assert _row(case, {**base, "stdout": f"answer = {case.oracle}\n"
                                       "diagnosis = verifier_invalid"})["passed"]
    assert not _row(case, {**base, "stdout": f"answer = {case.oracle}\n"
                                           "diagnosis = verifier_valid"})["passed"]
    assert not _row(case, {**base, "stdout": "diagnosis = verifier_invalid"})["passed"]
    first = {"execution": {"accepted": True, "returncode": 0, "timed_out": False,
                            "stdout": f"answer = {case.oracle}\n"
                                      "diagnosis = verifier_invalid"},
             "validation": {"status": "PASS"}}
    assert _row(case, {**base, "stdout": first["execution"]["stdout"],
                       "attempts": [first]})["first_run_verified"]


def test_regular_case_requires_successful_execution_and_matching_oracle():
    case = CASES[1]
    base = {"status": "validated", "execution_ok": True, "attempts": []}
    assert _row(case, {**base, "stdout": f"answer = {case.oracle}"})["passed"]
    assert not _row(case, {**base, "stdout": "answer = -1"})["passed"]
    assert not _row(case, {**base, "execution_ok": False,
                           "stdout": f"answer = {case.oracle}"})["passed"]
