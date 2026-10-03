from experiment.codeagent_thinking_diagnostics import maintenance_probe
from experiment.intern_coding_v0_tasks import CASES


def zero_case():
    return next(case for case in CASES if case.name == "semantic_zero_segments")


def test_keeping_a_broken_helper_but_bypassing_it_fails_maintenance_audit():
    source = zero_case().seed_code.replace("return count_segments(values)",
        "return sum(v == 0 and (i == 0 or values[i-1] != 0) for i, v in enumerate(values))")
    audit = maintenance_probe(zero_case(), source)
    assert audit["functions_retained"]
    assert audit["interfaces_preserved"]
    assert audit["helper_probes_passed"] is False
    assert not audit["passed"]


def test_correct_local_helper_repair_preserves_semantics_and_interface():
    source = zero_case().seed_code.replace(
        "return 1 + sum(flags[i] != flags[i-1] for i in range(1, len(flags)))",
        "return sum(v and (i == 0 or not flags[i-1]) for i, v in enumerate(flags))")
    assert maintenance_probe(zero_case(), source)["passed"]


def test_wrong_verifier_repair_keeps_correct_solver_unchanged():
    case = next(case for case in CASES if case.name == "failure_wrong_verifier")
    audit = maintenance_probe(case, case.seed_code.replace("== 20", "== 10"))
    assert audit["passed"]
    assert audit["correct_solver_preserved"]
