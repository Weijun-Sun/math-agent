from experiment.codeagent_thinking_acceptance import evaluate


def report(passed=10, complete=True):
    return {"completed": 10, "planned": 10, "passed": passed, "semantic_correct": passed,
        "unsupported_results": 0, "crashes": 0, "total_tokens": 100, "total_seconds": 100,
        "complete": complete, "cases": [{"seconds": 10, "prefix_continuity": True}] * 10}


def audits():
    return {name: {"maintenance_integrity": {"count": 6, "total": 6},
                   "seeded_failure_recovery": {"count": 6, "total": 6}}
            for name in ("main", "repeat", "robust")}


def test_independent_acceptance_gates_require_nine_of_ten_main_and_eight_of_ten_repeat():
    result = evaluate(report(), report(9), report(8), report(8), {"passed": 100, "completed": 100},
                      same_main_manifest=True, same_runtime=True, diagnostics=audits())
    assert result["status"] == "PASS"


def test_incomplete_or_unsupported_runs_cannot_be_compensated_by_other_scores():
    bad = report()
    bad["unsupported_results"] = 1
    result = evaluate(report(), bad, report(), report(), {"passed": 100, "completed": 100},
                      same_main_manifest=True, same_runtime=True, diagnostics=audits())
    assert result["status"] == "NOT_ACCEPTED"
    result = evaluate(report(), report(complete=False), report(), report(), {"passed": 100, "completed": 100},
                      same_main_manifest=True, same_runtime=True, diagnostics=audits())
    assert result["status"] == "NOT_ACCEPTED"


def test_bypassing_broken_helpers_cannot_be_hidden_by_high_final_accuracy():
    diagnostics = audits()
    diagnostics["main"]["maintenance_integrity"]["count"] = 5
    result = evaluate(report(), report(), report(), report(), {"passed": 100, "completed": 100},
                      same_main_manifest=True, same_runtime=True, diagnostics=diagnostics)
    assert result["gates"]["main_maintenance_integrity"]["status"] == "FAIL"
    assert result["status"] == "NOT_ACCEPTED"
