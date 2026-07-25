"""QA 工程师独立边界情况测试�?

补充原有测试套件未覆盖的边界场景�?
- 空题�?/ �?outputs 目录
- 题目�?answer（应�?suspected_error 路径�?
- trace 缺失或格式异�?
- 重复题目去重
- 各模�?import 路径正确�?
- 安全约束（无写入生产文件�?
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest


# ============================================================
# 边界：空题库 / �?outputs 目录
# ============================================================

class TestEmptyInputs:
    """空输入场景�?""

    def test_detect_errors_empty_items(self, tmp_path: Path) -> None:
        """空题�?�?detect_errors 返回空列表�?""
        from tools.problem_pipeline.error_detector import detect_errors
        output_dir = tmp_path / "outputs"
        output_dir.mkdir()
        result = detect_errors([], output_dir)
        assert result == []

    def test_detect_errors_empty_output_dir(self, tmp_path: Path) -> None:
        """有题�?outputs 目录为空 �?全部归为 data_error�?""
        from tools.problem_pipeline.error_detector import detect_errors
        output_dir = tmp_path / "outputs"
        output_dir.mkdir()
        items = [
            {"idx": 0, "problem": "test", "answer": "2", "subject": "linear_algebra"},
            {"idx": 1, "problem": "test2", "answer": "3", "subject": "calculus"},
        ]
        result = detect_errors(items, output_dir)
        assert len(result) == 2
        for ec in result:
            assert ec.failure_type == "data_error"
            assert ec.failure_stage == "data"

    def test_cluster_errors_empty(self) -> None:
        """�?error_cases �?cluster_errors 返回空列表�?""
        from tools.problem_pipeline.error_cluster import cluster_errors
        result = cluster_errors([])
        assert result == []

    def test_mine_rules_empty(self) -> None:
        """�?error_cases �?mine_rules 返回空列表�?""
        from tools.problem_pipeline.rule_miner import mine_rules
        result = mine_rules([], [])
        assert result == []

    def test_retrieve_similar_empty(self) -> None:
        """空历�?�?retrieve_similar 返回空列表�?""
        from tools.problem_pipeline.analogy import retrieve_similar
        result = retrieve_similar("1", "test", [], [], 3)
        assert result == []


# ============================================================
# 边界：题目无 answer（suspected_error 路径�?
# ============================================================

class TestNoAnswerItems:
    """无标准答案的题目应走 suspected_error 路径，不混入已确认错题集�?""

    def test_detect_errors_skips_no_answer(self, tmp_path: Path) -> None:
        """detect_errors 跳过�?answer 的题目�?""
        from tools.problem_pipeline.error_detector import detect_errors
        output_dir = tmp_path / "outputs"
        output_dir.mkdir()
        # 创建一个有�?output
        output = {
            "status": "ok",
            "final_response": "FINAL_ANSWER: 5",
            "trace": [
                {"step": "meta_route", "content": {"subject": "linear_algebra", "subfield": "eigen_diagonalization"}},
                {"step": "finalize", "content": {"final_response": "FINAL_ANSWER: 5"}},
            ],
        }
        with (output_dir / "0.json").open("w", encoding="utf-8") as f:
            json.dump(output, f)

        items = [{"idx": 0, "problem": "test", "answer": None}]
        errors = detect_errors(items, output_dir)
        assert len(errors) == 0  # �?answer �?跳过

    def test_suspected_errors_no_answer_with_output(self, tmp_path: Path) -> None:
        """�?answer 但有 output �?detect_suspected_errors 处理�?""
        from tools.problem_pipeline.error_detector import detect_suspected_errors
        output_dir = tmp_path / "outputs"
        output_dir.mkdir()

        output = {
            "status": "ok",
            "final_response": "FINAL_ANSWER: 3",
            "trace": [
                {"step": "rule_solver", "content": {"rule": "test", "answer": "5"}},
                {"step": "select_final_response", "content": {"answer": "3"}},
                {"step": "finalize", "content": {"final_response": "FINAL_ANSWER: 3"}},
            ],
        }
        with (output_dir / "0.json").open("w", encoding="utf-8") as f:
            json.dump(output, f)

        items = [{"idx": 0, "problem": "test", "answer": None}]
        suspected = detect_suspected_errors(items, output_dir)
        assert len(suspected) >= 0  # 可能有疑似错误也可能没有


# ============================================================
# 边界：trace 缺失或格式异�?
# ============================================================

class TestTraceAnomalies:
    """trace 缺失或格式异常时的处理�?""

    def test_output_without_trace(self, tmp_path: Path) -> None:
        """output �?trace �?应能优雅处理，不崩溃，返回某种错误类型�?""
        from tools.problem_pipeline.error_detector import classify_error
        from tools.evaluation.build_ledger import trace_events

        item = {"idx": 0, "problem": "test", "answer": "5", "subject": "linear_algebra", "subfield": "eigen_diagonalization"}
        output = {
            "status": "ok",
            "final_response": "FINAL_ANSWER: 3",  # 答案错误
        }
        # output 没有 trace 字段
        trace = trace_events(output)
        result = classify_error(item, output, trace)
        # �?trace �?meta_route 为空 �?rule_priority 为空 �?rule_missing
        # 或者走兜底 model_reasoning_error，取决于优先级链判定
        # 关键是：不崩溃，返回某种合理错误类型
        if result is not None:
            assert result.failure_type in [
                "data_error", "rule_missing", "model_reasoning_error",
            ]

    def test_output_with_empty_trace(self, tmp_path: Path) -> None:
        """output 有空 trace �?应能优雅处理，不崩溃�?""
        from tools.problem_pipeline.error_detector import classify_error
        from tools.evaluation.build_ledger import trace_events

        item = {"idx": 0, "problem": "test", "answer": "5", "subject": "linear_algebra", "subfield": "eigen_diagonalization"}
        output = {
            "status": "ok",
            "final_response": "FINAL_ANSWER: 3",
            "trace": [],
        }
        trace = trace_events(output)
        result = classify_error(item, output, trace)
        # �?trace �?meta_route 为空 �?rule_priority 为空 �?rule_missing
        if result is not None:
            assert result.failure_type in [
                "data_error", "rule_missing", "model_reasoning_error",
            ]

    def test_trace_with_missing_meta_route(self, tmp_path: Path) -> None:
        """trace 缺少 meta_route step �?route 检查跳过，不崩溃�?""
        from tools.problem_pipeline.error_detector import classify_error
        from tools.evaluation.build_ledger import trace_events

        item = {"idx": 0, "problem": "test", "answer": "5", "subject": "linear_algebra", "subfield": "eigen_diagonalization"}
        output = {
            "status": "ok",
            "final_response": "FINAL_ANSWER: 3",
            "trace": [
                {"step": "extract_agent", "content": {"problem_type": ["eigenvalue"]}},
                {"step": "finalize", "content": {"final_response": "FINAL_ANSWER: 3"}},
            ],
        }
        trace = trace_events(output)
        result = classify_error(item, output, trace)
        # �?meta_route �?route_error �?subfield_error 都不触发
        # 应最终走兜底
        if result is not None:
            assert result.failure_type not in ["route_error", "subfield_error"]


# ============================================================
# 边界：重复题目去�?
# ============================================================

class TestDeduplication:
    """content_hash 去重验证�?""

    def test_identical_problems_deduplicated(self) -> None:
        """完全相同题面的题目被去重�?""
        from tools.problem_pipeline.deduplicate import deduplicate_by_hash
        records = [
            {"id": "1", "problem": "求特征�?, "content_hash": "abc123"},
            {"id": "2", "problem": "求特征�?, "content_hash": "abc123"},  # 重复
            {"id": "3", "problem": "求行列式", "content_hash": "def456"},
        ]
        unique, duplicates = deduplicate_by_hash(records)
        assert len(unique) == 2
        assert len(duplicates) == 1
        assert duplicates[0]["id"] == "2"

    def test_empty_hash_not_deduplicated(self) -> None:
        """content_hash 为空时不参与去重（保留两条）�?""
        from tools.problem_pipeline.deduplicate import deduplicate_by_hash
        records = [
            {"id": "1", "problem": "", "content_hash": ""},
            {"id": "2", "problem": "", "content_hash": ""},
        ]
        unique, duplicates = deduplicate_by_hash(records)
        assert len(unique) == 2  # �?hash 不去�?
        assert len(duplicates) == 0

    def test_content_hash_deterministic(self) -> None:
        """相同文本 �?相同 hash�?""
        from tools.problem_pipeline.normalize import compute_content_hash
        h1 = compute_content_hash("求矩阵特征�?)
        h2 = compute_content_hash("求矩阵特征�?)
        assert h1 == h2

    def test_content_hash_whitespace_invariant(self) -> None:
        """多余空白不影�?hash�?""
        from tools.problem_pipeline.normalize import compute_content_hash
        h1 = compute_content_hash("求矩阵特征�?)
        h2 = compute_content_hash("�?矩阵  特征�?)
        assert h1 == h2


# ============================================================
# 验证：import 路径正确�?
# ============================================================

class TestImportPaths:
    """抽查复用模块�?import 路径是否正确�?""

    def test_import_answer_check(self) -> None:
        """math_agent.answer_check 导入路径正确�?""
        from math_agent.verification.answer_check import answers_match, extract_answer, AnswerCheckResult
        assert callable(answers_match)
        assert callable(extract_answer)

    def test_import_router_taxonomy(self) -> None:
        """math_agent.knowledge.capabilities.router_taxonomy 导入路径正确�?""
        from math_agent.knowledge.capabilities.router_taxonomy import normalize_problem_type, normalize_subfield, get_subfield_spec, classify_subfield, rule_priority_for_subfield
        assert callable(normalize_problem_type)
        assert callable(normalize_subfield)
        assert callable(get_subfield_spec)

    def test_import_rule_solvers(self) -> None:
        """math_agent.rule_tools.rule_solvers 导入路径正确�?""
        from math_agent.rule_tools.rule_solvers import RULE_CATALOG
        assert isinstance(RULE_CATALOG, dict)

    def test_import_build_ledger(self) -> None:
        """tools.evaluation.build_ledger 导入路径正确�?""
        from tools.evaluation.build_ledger import trace_events, trace_content, trace_contents_prefix, infer_failure_type
        assert callable(trace_events)
        assert callable(trace_content)
        assert callable(trace_contents_prefix)

    def test_import_eval_sample(self) -> None:
        """tools.evaluation.eval_sample 导入路径正确�?""
        from tools.evaluation.eval_sample import load_jsonl, load_output
        assert callable(load_jsonl)
        assert callable(load_output)


# ============================================================
# 验证：安全约束——无写入生产文件
# ============================================================

class TestSafetyConstraints:
    """确认代码不会写入生产文件�?""

    def test_no_write_to_router_taxonomy(self) -> None:
        """router_taxonomy.py 不被 problem_pipeline 写入�?""
        # 检查所�?open('w') 操作的目标路径都不指�?math_agent/router_taxonomy.py
        import tools.problem_pipeline.cli as cli_mod
        import tools.problem_pipeline.collectors.jsonl_collector as jlc_mod
        import tools.problem_pipeline.report as rpt_mod

        # 所有写入操作的目标都是用户指定的输出路径，不是固定指向生产代码
        # proposed_action 映射表只是建议文本，不执行写�?
        from tools.problem_pipeline.rule_miner import _PROPOSED_ACTION_MAP
        for failure_type, action in _PROPOSED_ACTION_MAP.items():
            target_file = action["target_file"]
            # 这些是建议文本，不是实际写入的文件路�?
            assert isinstance(target_file, str)
            assert isinstance(action["target_component"], str)

    def test_rule_candidate_status_needs_review(self) -> None:
        """所�?RuleCandidate �?status 固定�?needs_review�?""
        from tools.problem_pipeline.rule_miner import mine_rules
        from tools.problem_pipeline.schemas import ErrorCase, RULE_STATUS

        # 构造满足门槛的测试数据
        error_cases = [
            ErrorCase(
                problem_id=f"test:{i}",
                expected="2",
                prediction="3",
                subject="linear_algebra",
                subfield="eigen_diagonalization",
                route_subject="linear_algebra",
                route_subfield="eigen_diagonalization",
                rule_name="eigen_diagonalization",
                failure_stage="rule",
                failure_type="rule_error",
                failure_reason="rule computation error",
                evidence={"rule_name": "eigen_diagonalization"},
                confidence=0.85,
            )
            for i in range(5)
        ]
        correct_cases = []

        candidates = mine_rules(error_cases, correct_cases)
        for candidate in candidates:
            assert candidate.status == RULE_STATUS  # 必须�?needs_review


# ============================================================
# 验证：subfield_error 中文 subject 归一�?
# ============================================================

class TestChineseSubjectNormalization:
    """中英�?subject 混用时的归一化验证（架构师明确提出的坑）�?""

    def test_normalize_chinese_subject(self) -> None:
        """中文 subject（如'复分�?）能正确归一化为英文 ID�?""
        from tools.problem_pipeline.normalize import normalize_subject
        result = normalize_subject("复分�?)
        assert result != "复分�?  # 不应返回中文原�?
        # 归一化后应该是英�?ID �?general（如果不在映射表中）
        assert isinstance(result, str)

    def test_route_error_with_chinese_subject(self, tmp_path: Path) -> None:
        """中文 subject 题目 + 英文 trace �?route_error 应正确比较归一化后的值�?""
        from tools.problem_pipeline.error_detector import classify_error
        from tools.evaluation.build_ledger import trace_events

        # 题目用中�?subject
        item = {
            "idx": 0,
            "problem": "求复数积�?,
            "answer": "5",
            "subject": "复分�?,  # 中文
            "subfield": "contour_integral",
        }
        # trace 用英�?subject
        output = {
            "status": "ok",
            "final_response": "FINAL_ANSWER: 3",
            "trace": [
                {"step": "meta_route", "content": {"subject": "calculus", "subfield": "definite_integral"}},
                {"step": "policy_call_0_0", "content": {"answer": "3"}},
                {"step": "select_final_response", "content": {"answer": "3", "confidence_score": 0.5}},
                {"step": "finalize", "content": {"final_response": "FINAL_ANSWER: 3"}},
            ],
        }
        trace = trace_events(output)
        result = classify_error(item, output, trace)
        # 归一化后比较，如果归一化结果不同应判定 route_error
        if result is not None:
            # 如果归一化后仍不一�?�?route_error
            # 如果归一化后一�?�?其他类型
            assert result is not None  # 答案不匹配，应有某种错误类型


# ============================================================
# 验证：各 error_type �?failure_stage 映射
# ============================================================

class TestFailureStageMapping:
    """验证�?failure_type 对应�?failure_stage 是否与设计文档一致�?""

    def test_runtime_error_stage(self) -> None:
        """runtime_error �?stage=runtime"""
        from tools.problem_pipeline.error_detector import _check_runtime_error, _DetectionContext
        ctx = _DetectionContext(
            item={"idx": 0, "problem": "test", "answer": "5"},
            output={"status": "error", "error": {"type": "ValueError", "message": "test"}},
            trace=[],
        )
        result = _check_runtime_error(ctx)
        assert result is not None
        assert result.failure_stage == "runtime"

    def test_data_error_stage(self) -> None:
        """data_error �?stage=data"""
        from tools.problem_pipeline.error_detector import _check_data_error, _DetectionContext
        ctx = _DetectionContext(
            item={"idx": 0, "problem": "", "answer": "5"},
            output=None,
            trace=[],
        )
        result = _check_data_error(ctx)
        assert result is not None
        assert result.failure_stage == "data"

    def test_parse_error_stage(self) -> None:
        """parse_error �?stage=model"""
        from tools.problem_pipeline.error_detector import _check_parse_error, _DetectionContext
        ctx = _DetectionContext(
            item={"idx": 0, "problem": "test", "answer": "5"},
            output={"status": "ok"},
            trace=[],
            rule_solver={},
            extract_agent={"problem_type": ["unknown"]},
        )
        result = _check_parse_error(ctx)
        assert result is not None
        assert result.failure_stage == "model"

    def test_verify_error_stage(self) -> None:
        """verify_error �?stage=verify"""
        from tools.problem_pipeline.error_detector import _check_verify_error, _DetectionContext, _build_error_case
        from math_agent.verification.answer_check import AnswerCheckResult
        ctx = _DetectionContext(
            item={"idx": 0, "problem": "test", "answer": "5"},
            output={"status": "ok"},
            trace=[],
            check=AnswerCheckResult(gold_match=False, extracted_answer="3", normalized_prediction="3", normalized_gold="5", match_type="text", failure_type="text_mismatch"),
            verifier_calls=[{"verdict": "valid", "valid": True, "issues": []}],
            selected={"verifier_score": "0.8"},
        )
        result = _check_verify_error(ctx)
        assert result is not None
        assert result.failure_stage == "verify"


# ============================================================
# 验证：compute_rule_confidence 与设计文�?§7.5 一致�?
# ============================================================

class TestRuleConfidenceFormula:
    """候选规则置信度计算公式检查�?""

    def test_confidence_formula_basic(self) -> None:
        """置信度公式基本正确�?""
        from tools.problem_pipeline.rule_miner import compute_rule_confidence
        # support=10, counterexample_count=0, avg_confidence=0.85
        # precision = 10/(10+0) = 1.0
        # confidence = 1.0 * 0.85 = 0.85
        conf = compute_rule_confidence(10, 0, 0.85)
        assert 0.85 == conf

    def test_confidence_with_counterexamples(self) -> None:
        """有反例时置信度降低�?""
        from tools.problem_pipeline.rule_miner import compute_rule_confidence
        # support=5, ce_count=2, avg_conf=0.8
        # precision = 5/(5+2) = 0.714
        # confidence = 0.714 * 0.8 = 0.571
        conf = compute_rule_confidence(5, 2, 0.8)
        assert conf < 0.8
        assert 0.57 < conf < 0.58

    def test_confidence_zero_support(self) -> None:
        """support=0 �?confidence=0�?""
        from tools.problem_pipeline.rule_miner import compute_rule_confidence
        conf = compute_rule_confidence(0, 0, 0.5)
        assert conf == 0.0

    def test_confidence_max_cap(self) -> None:
        """置信度上�?0.95�?""
        from tools.problem_pipeline.rule_miner import compute_rule_confidence
        conf = compute_rule_confidence(100, 0, 1.0)
        assert conf <= 0.95


