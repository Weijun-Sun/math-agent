from scripts.test_planning_route_order import run


def test_planning_after_route_receives_capability_context() -> None:
    result = run("Count surjections with forbidden fixed values.")

    assert result["before_route"]["has_route"] is False
    assert result["after_route"]["has_route"] is True
    assert result["production_order"]["edges_present"] is True
    assert result["decision"] == "route_then_context_then_plan"
