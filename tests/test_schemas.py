"""schemas.py 娴嬭瘯锛氭暟鎹粨鏋勫拰甯搁噺鏋氫妇銆?""

from __future__ import annotations

from tools.problem_pipeline.schemas import (
    ALL_ERROR_TYPES,
    CONFIRMED_ERROR_TYPES,
    COARSE_TO_FINE,
    FAILURE_STAGES,
    RULE_STATUS,
    SUSPECTED_ERROR_TYPE,
    AnalogyResult,
    Cluster,
    CorrectCase,
    ErrorCase,
    ErrorFingerprint,
    ProblemFingerprint,
    ProblemRecord,
    RuleCandidate,
    SuspectedError,
)


class TestConstants:
    """甯搁噺鏋氫妇娴嬭瘯銆?""

    def test_confirmed_error_types_count(self) -> None:
        assert len(CONFIRMED_ERROR_TYPES) == 12

    def test_all_error_types_count(self) -> None:
        assert len(ALL_ERROR_TYPES) == 13

    def test_suspected_error_type(self) -> None:
        assert SUSPECTED_ERROR_TYPE == "suspected_error"
        assert SUSPECTED_ERROR_TYPE in ALL_ERROR_TYPES

    def test_confirmed_error_types_order(self) -> None:
        """楠岃瘉浼樺厛绾ч摼椤哄簭銆?""
        assert CONFIRMED_ERROR_TYPES[0] == "runtime_error"
        assert CONFIRMED_ERROR_TYPES[1] == "data_error"
        assert CONFIRMED_ERROR_TYPES[2] == "route_error"
        assert CONFIRMED_ERROR_TYPES[3] == "subfield_error"
        assert CONFIRMED_ERROR_TYPES[4] == "rule_missing"
        assert CONFIRMED_ERROR_TYPES[5] == "rule_not_triggered"
        assert CONFIRMED_ERROR_TYPES[6] == "rule_error"
        assert CONFIRMED_ERROR_TYPES[7] == "parse_error"
        assert CONFIRMED_ERROR_TYPES[8] == "extract_error"
        assert CONFIRMED_ERROR_TYPES[9] == "format_error"
        assert CONFIRMED_ERROR_TYPES[10] == "verify_error"
        assert CONFIRMED_ERROR_TYPES[11] == "model_reasoning_error"

    def test_failure_stages(self) -> None:
        assert "data" in FAILURE_STAGES
        assert "route" in FAILURE_STAGES
        assert "rule" in FAILURE_STAGES
        assert "model" in FAILURE_STAGES
        assert "runtime" in FAILURE_STAGES

    def test_coarse_to_fine_mapping(self) -> None:
        assert "missing_output" in COARSE_TO_FINE
        assert "runtime_error" in COARSE_TO_FINE
        assert "rule_error" in COARSE_TO_FINE

    def test_rule_status(self) -> None:
        assert RULE_STATUS == "needs_review"


class TestProblemRecord:
    """ProblemRecord 娴嬭瘯銆?""

    def test_to_dict_and_from_dict(self, sample_item: dict) -> None:
        record = ProblemRecord(
            id="test:001",
            problem="娴嬭瘯棰樼洰",
            answer="42",
            subject="linear_algebra",
            subfield="eigen_diagonalization",
            difficulty="medium",
            tags=["matrix"],
            source={"name": "test"},
            content_hash="abc123",
            verification_status="verified",
        )
        d = record.to_dict()
        assert d["id"] == "test:001"
        assert d["answer"] == "42"

        restored = ProblemRecord.from_dict(d)
        assert restored.id == "test:001"
        assert restored.answer == "42"

    def test_from_dict_defaults(self) -> None:
        record = ProblemRecord.from_dict({"id": "x"})
        assert record.problem == ""
        assert record.subject == "unknown"
        assert record.subfield == "general"
        assert record.verification_status == "unverified"


class TestErrorCase:
    """ErrorCase 娴嬭瘯銆?""

    def test_roundtrip(self, sample_error_case: dict) -> None:
        ec = ErrorCase.from_dict(sample_error_case)
        assert ec.problem_id == "test:001"
        assert ec.failure_type == "route_error"
        assert ec.confidence == 0.86

        d = ec.to_dict()
        assert d["failure_type"] == "route_error"
        assert d["evidence"]["route_subject"] == "calculus"


class TestCorrectCase:
    """CorrectCase 娴嬭瘯銆?""

    def test_roundtrip(self, sample_correct_case: dict) -> None:
        cc = CorrectCase.from_dict(sample_correct_case)
        assert cc.problem_id == "test:002"
        assert cc.rule_name == "linear_algebra_symbolic"

        d = cc.to_dict()
        assert d["subject"] == "linear_algebra"


class TestSuspectedError:
    """SuspectedError 娴嬭瘯銆?""

    def test_roundtrip(self) -> None:
        se = SuspectedError(
            problem_id="test:003",
            confidence=0.67,
            detection_methods=["dual_solver_mismatch"],
            evidence={"rule_answer": "5", "llm_answer": "3"},
        )
        d = se.to_dict()
        assert d["confidence"] == 0.67
        assert d["detection_methods"] == ["dual_solver_mismatch"]

        restored = SuspectedError.from_dict(d)
        assert restored.confidence == 0.67


class TestRuleCandidate:
    """RuleCandidate 娴嬭瘯銆?""

    def test_roundtrip(self) -> None:
        rc = RuleCandidate(
            rule_id="eigen_route_001",
            scope="eigen_diagonalization",
            failure_type="subfield_error",
            trigger="棰樼洰鍚煩闃靛拰鐗瑰緛鍊兼椂浼樺厛璺敱鍒?eigen_diagonalization",
            proposed_action={"target_file": "math_agent/router_taxonomy.py", "target_component": "SubfieldSpec.patterns"},
            supporting_cases=["101", "117", "209"],
            counterexamples=["305"],
            support=3,
            confidence=0.88,
            status="needs_review",
        )
        d = rc.to_dict()
        assert d["rule_id"] == "eigen_route_001"
        assert d["status"] == "needs_review"

        restored = RuleCandidate.from_dict(d)
        assert restored.support == 3
        assert restored.confidence == 0.88


class TestFingerprints:
    """ProblemFingerprint / ErrorFingerprint 娴嬭瘯銆?""

    def test_problem_fingerprint_roundtrip(self) -> None:
        pf = ProblemFingerprint(
            subfield="eigen_diagonalization",
            math_operations=["eigenvalue", "matrix"],
            expression_structure=["matrix"],
            target_format="list_or_matrix",
            key_constraints=["square_matrix"],
            content_hash="abc123",
        )
        d = pf.to_dict()
        restored = ProblemFingerprint.from_dict(d)
        assert restored.subfield == "eigen_diagonalization"
        assert "eigenvalue" in restored.math_operations

    def test_error_fingerprint_roundtrip(self) -> None:
        ef = ErrorFingerprint(
            failure_stage="route",
            failure_type="subfield_error",
            route_subfield="determinant_matrix_ops",
            rule_name="",
            error_signature="subfield_error",
            missing_knowledge="determinant_matrix_ops_to_eigen_diagonalization_routing",
        )
        d = ef.to_dict()
        restored = ErrorFingerprint.from_dict(d)
        assert restored.failure_type == "subfield_error"


class TestClusterAndAnalogyResult:
    """Cluster / AnalogyResult 娴嬭瘯銆?""

    def test_cluster_roundtrip(self) -> None:
        c = Cluster(
            cluster_id="eigen_route_abc12345",
            subfield="eigen_diagonalization",
            failure_type="route_error",
            members=["101", "117", "209"],
            member_count=3,
            common_features={"common_route_subfield": "determinant_matrix_ops"},
            fingerprint_hash="abc12345",
        )
        d = c.to_dict()
        restored = Cluster.from_dict(d)
        assert restored.member_count == 3

    def test_analogy_result_roundtrip(self) -> None:
        ar = AnalogyResult(
            query_problem_id="301",
            matched_problem_id="101",
            similarity=0.85,
            shared_pattern=["eigenvalue", "matrix"],
            historical_fix="鍘嗗彶閿欒: 瀛愰鍩熻矾鐢遍敊璇?,
            case_type="failure",
        )
        d = ar.to_dict()
        restored = AnalogyResult.from_dict(d)
        assert restored.similarity == 0.85
        assert restored.case_type == "failure"

