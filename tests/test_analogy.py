"""analogy.py 测试：双指纹构造 + 优先级链打分 + 去重多样性。"""

from __future__ import annotations

from tools.problem_pipeline.analogy import (
    build_error_fingerprint,
    build_problem_fingerprint,
    compute_similarity,
    retrieve_similar,
)
from tools.problem_pipeline.schemas import (
    CorrectCase,
    ErrorCase,
    ErrorFingerprint,
    ProblemFingerprint,
)


def _make_error_case(
    problem_id: str = "001",
    subfield: str = "eigen_diagonalization",
    failure_type: str = "route_error",
    route_subfield: str = "determinant_matrix_ops",
    subject: str = "linear_algebra",
    rule_name: str = "",
) -> ErrorCase:
    return ErrorCase(
        problem_id=problem_id,
        expected="2, 3",
        prediction="6",
        subject=subject,
        subfield=subfield,
        route_subject="calculus" if failure_type == "route_error" else subject,
        route_subfield=route_subfield,
        rule_name=rule_name,
        failure_stage="route" if "route" in failure_type or "subfield" in failure_type else "rule",
        failure_type=failure_type,
        failure_reason="test",
        evidence={"matched_keywords": ["eigenvalue", "matrix"]},
        confidence=0.85,
    )


def _make_correct_case(
    problem_id: str = "002",
    subfield: str = "eigen_diagonalization",
    problem: str = "求矩阵的特征值",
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


class TestBuildProblemFingerprint:
    """题目指纹构造测试。"""

    def test_basic_fingerprint(self) -> None:
        text = "求矩阵的特征值"
        pf = build_problem_fingerprint(text, "eigen_diagonalization", None)
        assert pf.subfield == "eigen_diagonalization"
        assert "eigenvalue" in pf.math_operations
        assert pf.target_format == "list_or_matrix"

    def test_with_parsed(self) -> None:
        text = "求矩阵的特征值"
        parsed = {"problem_type": ["eigenvalue"], "possible_methods": ["characteristic_polynomial"]}
        pf = build_problem_fingerprint(text, "eigen_diagonalization", parsed)
        assert "eigenvalue" in pf.math_operations

    def test_empty_text(self) -> None:
        pf = build_problem_fingerprint("", "general", None)
        assert pf.math_operations == []


class TestBuildErrorFingerprint:
    """错误指纹构造测试。"""

    def test_basic_fingerprint(self) -> None:
        ec = _make_error_case()
        ef = build_error_fingerprint(ec)
        assert ef.failure_type == "route_error"
        assert ef.failure_stage == "route"
        assert ef.route_subfield == "determinant_matrix_ops"

    def test_missing_knowledge(self) -> None:
        ec = _make_error_case(failure_type="rule_error", route_subfield="", rule_name="eigen_diagonalization")
        ef = build_error_fingerprint(ec)
        assert "eigen_diagonalization_computation" in ef.missing_knowledge
        assert "eigen_diagonalization_computation" in ef.missing_knowledge


class TestComputeSimilarity:
    """相似度打分测试。"""

    def test_l1_same_subfield_same_failure_type(self) -> None:
        qpf = ProblemFingerprint("eigen_diagonalization", ["eigenvalue"], ["matrix"], "auto", [], "hash1")
        qef = ErrorFingerprint("route", "route_error", "determinant_matrix_ops", "", "route_error", "")
        tpf = ProblemFingerprint("eigen_diagonalization", ["eigenvalue"], ["matrix"], "auto", [], "hash2")
        tef = ErrorFingerprint("route", "route_error", "determinant_matrix_ops", "", "route_error", "")
        sim = compute_similarity(qpf, qef, tpf, tef)
        assert sim == 1.0

    def test_l3_same_subfield_different_failure_type(self) -> None:
        qpf = ProblemFingerprint("eigen_diagonalization", ["eigenvalue"], [], "auto", [], "hash1")
        qef = ErrorFingerprint("route", "route_error", "", "", "route_error", "")
        tpf = ProblemFingerprint("eigen_diagonalization", ["eigenvalue"], [], "auto", [], "hash2")
        tef = ErrorFingerprint("rule", "rule_error", "", "test_rule", "rule_error", "")
        sim = compute_similarity(qpf, qef, tpf, tef)
        assert sim >= 0.7

    def test_l4_same_content_hash(self) -> None:
        qpf = ProblemFingerprint("general", [], [], "auto", [], "same_hash")
        qef = None
        tpf = ProblemFingerprint("general", [], [], "auto", [], "same_hash")
        tef = None
        sim = compute_similarity(qpf, qef, tpf, tef)
        assert sim >= 0.6

    def test_no_similarity(self) -> None:
        qpf = ProblemFingerprint("eigen_diagonalization", ["eigenvalue"], [], "auto", [], "hash1")
        qef = ErrorFingerprint("route", "route_error", "", "", "route_error", "")
        tpf = ProblemFingerprint("combinatorial_counting", ["permutation"], [], "integer", [], "hash2")
        tef = ErrorFingerprint("rule", "rule_error", "", "test", "rule_error", "")
        sim = compute_similarity(qpf, qef, tpf, tef)
        assert sim < 0.5


class TestRetrieveSimilar:
    """retrieve_similar 主入口测试。"""

    def test_empty_inputs(self) -> None:
        results = retrieve_similar("001", "test problem", [], [], top_k=5)
        assert results == []

    def test_retrieve_from_errors(self) -> None:
        ec = _make_error_case(problem_id="001")
        ec2 = _make_error_case(problem_id="002")
        results = retrieve_similar("001", "求矩阵的特征值", [ec, ec2], [], top_k=5)
        # 001 不会和自己比较，002 应该返回
        assert any(r.matched_problem_id == "002" for r in results)

    def test_retrieve_from_corrects(self) -> None:
        cc = _make_correct_case(problem_id="002")
        results = retrieve_similar("001", "求矩阵的特征值", [], [cc], top_k=5)
        assert any(r.matched_problem_id == "002" for r in results)

    def test_top_k_limit(self) -> None:
        ecs = [_make_error_case(problem_id=f"e{i}") for i in range(10)]
        results = retrieve_similar("001", "求矩阵的特征值", ecs, [], top_k=3)
        assert len(results) <= 3

    def test_sorted_by_similarity(self) -> None:
        ec1 = _make_error_case(problem_id="001", failure_type="route_error")
        ec2 = _make_error_case(problem_id="002", failure_type="route_error")
        ec3 = _make_error_case(problem_id="003", failure_type="rule_error", route_subfield="")
        ec3.rule_name = "test_rule"
        results = retrieve_similar("000", "求矩阵的特征值", [ec1, ec2, ec3], [], top_k=5)
        if len(results) >= 2:
            assert results[0].similarity >= results[1].similarity
