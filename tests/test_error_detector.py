"""error_detector.py 测试：12 类错误分类 + suspected_error 检测。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tools.problem_pipeline.error_detector import (
    classify_error,
    detect_errors,
    detect_suspected_errors,
    extract_correct_cases,
)
from tools.problem_pipeline.schemas import ErrorCase, SuspectedError


def _write_output(tmp_path: Path, idx: int, output: dict[str, Any]) -> Path:
    """写出输出文件并返回输出目录。"""
    output_dir = tmp_path / "outputs"
    output_dir.mkdir(exist_ok=True)
    with (output_dir / f"{idx}.json").open("w", encoding="utf-8") as f:
        json.dump(output, f)
    return output_dir


class TestRuntimeError:
    """runtime_error 检测。"""

    def test_runtime_error_detected(self, sample_item: dict, sample_output_runtime_error: dict, tmp_path: Path) -> None:
        output_dir = _write_output(tmp_path, 0, sample_output_runtime_error)
        output = json.loads((output_dir / "0.json").read_text(encoding="utf-8"))
        from tools.evaluation.build_ledger import trace_events
        trace = trace_events(output)
        result = classify_error(sample_item, output, trace)
        assert result is not None
        assert result.failure_type == "runtime_error"
        assert result.failure_stage == "runtime"
        assert result.confidence > 0.9


class TestDataError:
    """data_error 检测。"""

    def test_missing_output(self, sample_item: dict, tmp_path: Path) -> None:
        output_dir = tmp_path / "outputs"
        output_dir.mkdir()
        # 不创建 0.json → output is None
        from tools.evaluation.eval_sample import load_output
        output = load_output(output_dir, 0)
        from tools.evaluation.build_ledger import trace_events
        trace = trace_events(output)
        result = classify_error(sample_item, output, trace)
        assert result is not None
        assert result.failure_type == "data_error"
        assert result.failure_stage == "data"

    def test_empty_problem(self, tmp_path: Path, sample_output_correct: dict) -> None:
        item = {"idx": 0, "problem": "", "answer": "2", "subject": "linear_algebra"}
        output_dir = _write_output(tmp_path, 0, sample_output_correct)
        output = json.loads((output_dir / "0.json").read_text(encoding="utf-8"))
        from tools.evaluation.build_ledger import trace_events
        trace = trace_events(output)
        result = classify_error(item, output, trace)
        assert result is not None
        assert result.failure_type == "data_error"


class TestRouteError:
    """route_error 检测。"""

    def test_subject_mismatch(self, sample_item: dict, sample_output_wrong_route: dict, tmp_path: Path) -> None:
        output_dir = _write_output(tmp_path, 0, sample_output_wrong_route)
        output = json.loads((output_dir / "0.json").read_text(encoding="utf-8"))
        from tools.evaluation.build_ledger import trace_events
        trace = trace_events(output)
        result = classify_error(sample_item, output, trace)
        assert result is not None
        assert result.failure_type == "route_error"
        assert result.failure_stage == "route"
        assert "calculus" in result.evidence.get("route_subject", "")


class TestRuleError:
    """rule_error 检测。"""

    def test_rule_wrong_answer(self, sample_item: dict, sample_output_rule_error: dict, tmp_path: Path) -> None:
        output_dir = _write_output(tmp_path, 0, sample_output_rule_error)
        output = json.loads((output_dir / "0.json").read_text(encoding="utf-8"))
        from tools.evaluation.build_ledger import trace_events
        trace = trace_events(output)
        result = classify_error(sample_item, output, trace)
        assert result is not None
        assert result.failure_type == "rule_error"
        assert result.failure_stage == "rule"
        assert result.rule_name == "eigen_diagonalization"


class TestParseError:
    """parse_error 检测。"""

    def test_unknown_problem_type(self, sample_item: dict, sample_output_parse_error: dict, tmp_path: Path) -> None:
        output_dir = _write_output(tmp_path, 0, sample_output_parse_error)
        output = json.loads((output_dir / "0.json").read_text(encoding="utf-8"))
        from tools.evaluation.build_ledger import trace_events
        trace = trace_events(output)
        result = classify_error(sample_item, output, trace)
        assert result is not None
        assert result.failure_type == "parse_error"
        assert result.failure_stage == "model"


class TestCorrectCase:
    """正确答案不产生 ErrorCase。"""

    def test_correct_answer_no_error(self, sample_item: dict, sample_output_correct: dict, tmp_path: Path) -> None:
        output_dir = _write_output(tmp_path, 0, sample_output_correct)
        output = json.loads((output_dir / "0.json").read_text(encoding="utf-8"))
        from tools.evaluation.build_ledger import trace_events
        trace = trace_events(output)
        result = classify_error(sample_item, output, trace)
        assert result is None


class TestDetectErrors:
    """detect_errors 主入口测试。"""

    def test_detect_errors_with_correct_output(
        self, sample_item: dict, sample_output_correct: dict, tmp_path: Path,
    ) -> None:
        output_dir = _write_output(tmp_path, 0, sample_output_correct)
        items = [sample_item]
        errors = detect_errors(items, output_dir)
        assert len(errors) == 0  # 答案正确，无错误

    def test_detect_errors_with_wrong_route(
        self, sample_item: dict, sample_output_wrong_route: dict, tmp_path: Path,
    ) -> None:
        output_dir = _write_output(tmp_path, 0, sample_output_wrong_route)
        items = [sample_item]
        errors = detect_errors(items, output_dir)
        assert len(errors) == 1
        assert errors[0].failure_type == "route_error"

    def test_skip_no_answer_items(self, tmp_path: Path, sample_output_correct: dict) -> None:
        output_dir = _write_output(tmp_path, 0, sample_output_correct)
        items = [{"idx": 0, "problem": "test", "answer": None}]
        errors = detect_errors(items, output_dir)
        assert len(errors) == 0


class TestExtractCorrectCases:
    """extract_correct_cases 测试。"""

    def test_extract_correct(self, sample_item: dict, sample_output_correct: dict, tmp_path: Path) -> None:
        output_dir = _write_output(tmp_path, 0, sample_output_correct)
        items = [sample_item]
        correct = extract_correct_cases(items, output_dir)
        assert len(correct) == 1
        assert correct[0].problem_id == "0"
        assert correct[0].rule_name == "eigen_diagonalization"


class TestSuspectedErrors:
    """detect_suspected_errors 测试。"""

    def test_no_answer_no_output(self, tmp_path: Path) -> None:
        output_dir = tmp_path / "outputs"
        output_dir.mkdir()
        items = [{"idx": 0, "problem": "test", "answer": None}]
        suspected = detect_suspected_errors(items, output_dir)
        assert len(suspected) == 0  # 输出缺失不归为疑似错误

    def test_with_answer_skipped(self, sample_item: dict, sample_output_correct: dict, tmp_path: Path) -> None:
        output_dir = _write_output(tmp_path, 0, sample_output_correct)
        items = [sample_item]
        suspected = detect_suspected_errors(items, output_dir)
        assert len(suspected) == 0  # 有标准答案的题不检测

    def test_dual_solver_mismatch(self, tmp_path: Path) -> None:
        """规则和LLM答案不一致 → 疑似错误。"""
        output = {
            "status": "ok",
            "final_response": "FINAL_ANSWER: 3",
            "trace": [
                {"step": "rule_solver", "content": {"rule": "test", "answer": "5"}},
                {"step": "select_final_response", "content": {"answer": "3"}},
                {"step": "finalize", "content": {"final_response": "FINAL_ANSWER: 3"}},
            ],
        }
        output_dir = _write_output(tmp_path, 0, output)
        items = [{"idx": 0, "problem": "test", "answer": None}]
        suspected = detect_suspected_errors(items, output_dir)
        assert len(suspected) == 1
        assert "dual_solver_mismatch" in suspected[0].detection_methods
        assert suspected[0].confidence > 0.4
