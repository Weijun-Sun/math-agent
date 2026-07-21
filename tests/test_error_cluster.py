"""error_cluster.py 测试：三级聚类 + 共同特征统计。"""

from __future__ import annotations

from tools.problem_pipeline.error_cluster import (
    cluster_errors,
    compute_common_features,
    compute_fingerprint_hash,
)
from tools.problem_pipeline.schemas import ErrorCase


def _make_error_case(
    problem_id: str = "test:001",
    subfield: str = "eigen_diagonalization",
    failure_type: str = "route_error",
    route_subfield: str = "determinant_matrix_ops",
    rule_name: str = "",
    subject: str = "linear_algebra",
    confidence: float = 0.85,
    evidence: dict | None = None,
) -> ErrorCase:
    """创建测试用 ErrorCase。"""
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
        failure_reason="test reason",
        evidence=evidence or {"matched_keywords": ["eigenvalue", "matrix"]},
        confidence=confidence,
    )


class TestComputeFingerprintHash:
    """指纹 hash 计算测试。"""

    def test_hash_length(self) -> None:
        ec = _make_error_case()
        h = compute_fingerprint_hash(ec, "矩阵 特征值")
        assert len(h) == 8

    def test_same_input_same_hash(self) -> None:
        ec = _make_error_case()
        h1 = compute_fingerprint_hash(ec, "矩阵 特征值")
        h2 = compute_fingerprint_hash(ec, "矩阵 特征值")
        assert h1 == h2

    def test_different_subfield_different_hash(self) -> None:
        ec1 = _make_error_case(subfield="eigen_diagonalization")
        ec2 = _make_error_case(subfield="determinant_matrix_ops")
        h1 = compute_fingerprint_hash(ec1, "矩阵 特征值")
        h2 = compute_fingerprint_hash(ec2, "矩阵 特征值")
        assert h1 != h2


class TestComputeCommonFeatures:
    """共同特征统计测试。"""

    def test_single_member(self) -> None:
        ec = _make_error_case()
        features = compute_common_features([ec])
        assert features["common_route_subfield"] == "determinant_matrix_ops"
        assert features["member_count"] == 1
        assert features["avg_confidence"] == 0.85

    def test_multiple_members(self) -> None:
        ec1 = _make_error_case(problem_id="001", confidence=0.8)
        ec2 = _make_error_case(problem_id="002", confidence=0.9)
        features = compute_common_features([ec1, ec2])
        assert features["member_count"] == 2
        assert abs(features["avg_confidence"] - 0.85) < 0.01

    def test_empty_list(self) -> None:
        features = compute_common_features([])
        assert features == {}


class TestClusterErrors:
    """cluster_errors 主入口测试。"""

    def test_empty_input(self) -> None:
        clusters = cluster_errors([])
        assert clusters == []

    def test_single_error_no_cluster(self) -> None:
        """单条错误不满足 member_count >= 2。"""
        ec = _make_error_case()
        clusters = cluster_errors([ec])
        assert len(clusters) == 0

    def test_two_similar_errors_cluster(self) -> None:
        """两条相似错误应聚在一起。"""
        ec1 = _make_error_case(problem_id="001")
        ec2 = _make_error_case(problem_id="002")
        clusters = cluster_errors([ec1, ec2])
        assert len(clusters) >= 1
        assert clusters[0].member_count == 2
        assert "001" in clusters[0].members
        assert "002" in clusters[0].members

    def test_different_failure_types_separate_clusters(self) -> None:
        """不同 failure_type 分到不同聚类。"""
        ec1 = _make_error_case(problem_id="001", failure_type="route_error")
        ec2 = _make_error_case(problem_id="002", failure_type="rule_error", rule_name="test_rule")
        ec3 = _make_error_case(problem_id="003", failure_type="route_error")
        ec4 = _make_error_case(problem_id="004", failure_type="rule_error", rule_name="test_rule")
        clusters = cluster_errors([ec1, ec2, ec3, ec4])
        # 应至少有 2 个聚类
        failure_types_in_clusters = {c.failure_type for c in clusters}
        assert "route_error" in failure_types_in_clusters
        assert "rule_error" in failure_types_in_clusters

    def test_clusters_sorted_by_size(self) -> None:
        """聚类按 member_count 降序排列。"""
        ecs: list[ErrorCase] = []
        # 3 个 route_error
        for i in range(3):
            ecs.append(_make_error_case(problem_id=f"r{i}", failure_type="route_error"))
        # 2 个 rule_error
        for i in range(2):
            ecs.append(_make_error_case(problem_id=f"e{i}", failure_type="rule_error", rule_name="test"))
        clusters = cluster_errors(ecs)
        if len(clusters) >= 2:
            assert clusters[0].member_count >= clusters[1].member_count
