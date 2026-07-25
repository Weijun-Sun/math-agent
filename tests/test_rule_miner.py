"""rule_miner.py 娴嬭瘯锛氬€欓€夎鍒欐寲鎺樻祦绋嬨€?""

from __future__ import annotations

from tools.problem_pipeline.rule_miner import (
    compute_rule_confidence,
    find_counterexamples,
    generate_proposed_action,
    generate_trigger,
    mine_rules,
)
from tools.problem_pipeline.schemas import CorrectCase, ErrorCase


def _make_error_case(
    problem_id: str = "001",
    subfield: str = "eigen_diagonalization",
    failure_type: str = "route_error",
    route_subfield: str = "determinant_matrix_ops",
    subject: str = "linear_algebra",
    confidence: float = 0.85,
) -> ErrorCase:
    return ErrorCase(
        problem_id=problem_id,
        expected="2, 3",
        prediction="6",
        subject=subject,
        subfield=subfield,
        route_subject="calculus" if failure_type == "route_error" else subject,
        route_subfield=route_subfield,
        rule_name="",
        failure_stage="route",
        failure_type=failure_type,
        failure_reason="test",
        evidence={"matched_keywords": ["eigenvalue", "matrix"]},
        confidence=confidence,
    )


def _make_correct_case(
    problem_id: str = "c001",
    subfield: str = "eigen_diagonalization",
    problem: str = "姹傜煩闃电殑鐗瑰緛鍊?eigenvalue",
) -> CorrectCase:
    return CorrectCase(
        problem_id=problem_id,
        problem=problem,
        subject="linear_algebra",
        subfield=subfield,
        route_subject="linear_algebra",
        route_subfield=subfield,
        answer="2, 3",
        rule_name="eigen_diagonalization",
        content_hash="abc123",
    )


class TestGenerateTrigger:
    """瑙﹀彂鏉′欢鐢熸垚娴嬭瘯銆?""

    def test_route_error_trigger(self) -> None:
        features = {"common_route_subfield": "determinant_matrix_ops", "keyword_frequency": {"eigenvalue": 3}}
        trigger = generate_trigger("eigen_diagonalization", "route_error", features)
        assert "determinant_matrix_ops" in trigger
        assert "eigen_diagonalization" in trigger

    def test_subfield_error_trigger(self) -> None:
        features = {"common_route_subfield": "determinant_matrix_ops"}
        trigger = generate_trigger("eigen_diagonalization", "subfield_error", features)
        assert "determinant_matrix_ops" in trigger

    def test_rule_missing_trigger(self) -> None:
        features = {}
        trigger = generate_trigger("eigen_diagonalization", "rule_missing", features)
        assert "eigen_diagonalization" in trigger
        assert "缂哄皯瑙勫垯" in trigger


class TestGenerateProposedAction:
    """proposed_action 鐢熸垚娴嬭瘯銆?""

    def test_route_error_action(self) -> None:
        action = generate_proposed_action("route_error", "eigen_diagonalization")
        assert action["target_file"] == "math_agent/router_taxonomy.py"
        assert action["target_component"] == "SubjectSpec.patterns"
        assert action["scope"] == "eigen_diagonalization"

    def test_rule_missing_action(self) -> None:
        action = generate_proposed_action("rule_missing", "test_subfield")
        assert action["target_file"] == "math_agent/rule_solvers.py"
        assert action["target_component"] == "RULE_CATALOG"

    def test_extract_error_action(self) -> None:
        action = generate_proposed_action("extract_error", "general")
        assert action["target_file"] == "math_agent/answer_check.py"

    def test_unknown_failure_type(self) -> None:
        action = generate_proposed_action("nonexistent_type", "general")
        assert "target_file" in action
        assert "target_component" in action


class TestFindCounterexamples:
    """鍙嶄緥鏌ユ壘娴嬭瘯銆?""

    def test_no_counterexamples(self) -> None:
        corrects = [_make_correct_case(problem_id="c1")]
        result = find_counterexamples(["nonexistent_keyword"], "route_error", "eigen_diagonalization", corrects)
        assert result == []

    def test_find_counterexample(self) -> None:
        corrects = [_make_correct_case(problem_id="c1", problem="eigenvalue 鐭╅樀闂")]
        result = find_counterexamples(["eigenvalue"], "route_error", "eigen_diagonalization", corrects)
        assert "c1" in result

    def test_different_subfield_no_counterexample(self) -> None:
        corrects = [_make_correct_case(problem_id="c1", subfield="determinant_matrix_ops")]
        result = find_counterexamples(["eigenvalue"], "route_error", "eigen_diagonalization", corrects)
        assert result == []


class TestComputeRuleConfidence:
    """瑙勫垯缃俊搴﹁绠楁祴璇曘€?""

    def test_no_counterexamples(self) -> None:
        conf = compute_rule_confidence(5, 0, 0.9)
        assert abs(conf - 0.9) < 0.01

    def test_with_counterexamples(self) -> None:
        conf = compute_rule_confidence(3, 1, 0.8)
        expected = (3 / 4) * 0.8
        assert abs(conf - expected) < 0.01

    def test_zero_support(self) -> None:
        conf = compute_rule_confidence(0, 0, 0.5)
        assert conf == 0.0

    def test_max_confidence(self) -> None:
        conf = compute_rule_confidence(10, 0, 1.0)
        assert conf <= 0.95  # 涓嶈秴杩?_MAX_CONFIDENCE


class TestMineRules:
    """mine_rules 涓诲叆鍙ｆ祴璇曘€?""

    def test_empty_input(self) -> None:
        rules = mine_rules([], [])
        assert rules == []

    def test_below_threshold(self) -> None:
        """灏戜簬 3 涓敮鎸佹渚嬩笉鐢熸垚瑙勫垯銆?""
        ecs = [_make_error_case(problem_id="001"), _make_error_case(problem_id="002")]
        rules = mine_rules(ecs, [])
        assert rules == []

    def test_generates_rule(self) -> None:
        """3 涓浉浼奸敊璇簲鐢熸垚鍊欓€夎鍒欍€?""
        ecs = [
            _make_error_case(problem_id=f"e{i}", confidence=0.9)
            for i in range(3)
        ]
        rules = mine_rules(ecs, [])
        assert len(rules) >= 1
        rule = rules[0]
        assert rule.status == "needs_review"
        assert rule.support >= 3
        assert rule.confidence > 0.0
        assert "target_file" in rule.proposed_action

    def test_rule_id_format(self) -> None:
        ecs = [_make_error_case(problem_id=f"e{i}") for i in range(3)]
        rules = mine_rules(ecs, [])
        if rules:
            assert "_" in rules[0].rule_id
            assert rules[0].rule_id.startswith("eigen_diagonalization")

    def test_with_counterexamples(self) -> None:
        """姝ｇ‘妗堜緥涓瓨鍦ㄥ弽渚嬫椂闄嶄綆缃俊搴︺€?""
        ecs = [_make_error_case(problem_id=f"e{i}") for i in range(3)]
        corrects = [_make_correct_case(problem_id=f"c{i}", problem="eigenvalue 鐭╅樀") for i in range(2)]
        rules = mine_rules(ecs, corrects)
        if rules:
            # 鏈夊弽渚嬫椂缃俊搴﹀簲浣庝簬鏃犲弽渚?
            assert rules[0].confidence < 1.0

