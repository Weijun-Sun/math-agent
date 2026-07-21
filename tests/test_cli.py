"""cli.py 测试：四子命令参数解析与调用。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from tools.problem_pipeline.cli import build_parser, main


class TestParser:
    """参数解析器测试。"""

    def test_collect_subcommand(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["collect", "--input", "in.jsonl", "--output", "out.jsonl"])
        assert args.command == "collect"
        assert args.input == "in.jsonl"
        assert args.output == "out.jsonl"

    def test_analyze_subcommand(self) -> None:
        parser = build_parser()
        args = parser.parse_args([
            "analyze", "--problems", "p.jsonl",
            "--outputs", "outputs/", "--errors", "e.jsonl",
        ])
        assert args.command == "analyze"
        assert args.problems == "p.jsonl"
        assert args.outputs == "outputs/"
        assert args.errors == "e.jsonl"

    def test_mine_rules_subcommand(self) -> None:
        parser = build_parser()
        args = parser.parse_args([
            "mine-rules", "--errors", "e.jsonl", "--output", "r.jsonl",
        ])
        assert args.command == "mine-rules"
        assert args.errors == "e.jsonl"
        assert args.output == "r.jsonl"

    def test_retrieve_subcommand(self) -> None:
        parser = build_parser()
        args = parser.parse_args([
            "retrieve", "--problem-id", "301", "--top-k", "5",
        ])
        assert args.command == "retrieve"
        assert args.problem_id == "301"
        assert args.top_k == 5

    def test_no_command(self) -> None:
        parser = build_parser()
        args = parser.parse_args([])
        assert not hasattr(args, "func")

    def test_retrieve_default_top_k(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["retrieve", "--problem-id", "1"])
        assert args.top_k == 5


class TestCollectCommand:
    """collect 子命令集成测试。"""

    def test_collect_runs(self, tmp_jsonl: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        output_path = tmp_path / "imported.jsonl"
        main(["collect", "--input", str(tmp_jsonl), "--output", str(output_path)])
        captured = capsys.readouterr()
        summary = json.loads(captured.out)
        assert summary["total"] == 3
        assert summary["duplicates"] == 1
        assert summary["unique"] == 2
        assert output_path.exists()


class TestAnalyzeCommand:
    """analyze 子命令集成测试。"""

    def test_analyze_runs(
        self, sample_item: dict, sample_output_correct: dict,
        tmp_path: Path, capsys: pytest.CaptureFixture[str],
    ) -> None:
        # 准备题目文件
        problems_path = tmp_path / "problems.jsonl"
        with problems_path.open("w", encoding="utf-8") as f:
            f.write(json.dumps(sample_item, ensure_ascii=False) + "\n")

        # 准备输出文件
        output_dir = tmp_path / "outputs"
        output_dir.mkdir()
        with (output_dir / "0.json").open("w", encoding="utf-8") as f:
            json.dump(sample_output_correct, f)

        errors_path = tmp_path / "error_cases.jsonl"

        main([
            "analyze",
            "--problems", str(problems_path),
            "--outputs", str(output_dir),
            "--errors", str(errors_path),
        ])

        captured = capsys.readouterr()
        summary = json.loads(captured.out)
        assert summary["total"] == 1
        assert summary["errors"] == 0  # 答案正确
        assert summary["correct"] == 1
        assert errors_path.exists()


class TestMineRulesCommand:
    """mine-rules 子命令集成测试。"""

    def test_mine_rules_runs(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str],
    ) -> None:
        # 准备错误案例文件
        errors_path = tmp_path / "error_cases.jsonl"
        error_records = [
            {
                "problem_id": f"e{i}",
                "expected": "2",
                "prediction": "5",
                "subject": "linear_algebra",
                "subfield": "eigen_diagonalization",
                "route_subject": "calculus",
                "route_subfield": "determinant_matrix_ops",
                "rule_name": "",
                "failure_stage": "route",
                "failure_type": "route_error",
                "failure_reason": "test",
                "evidence": {"matched_keywords": ["eigenvalue", "matrix"]},
                "confidence": 0.85,
            }
            for i in range(3)
        ]
        with errors_path.open("w", encoding="utf-8") as f:
            for r in error_records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

        output_path = tmp_path / "rule_candidates.jsonl"

        main(["mine-rules", "--errors", str(errors_path), "--output", str(output_path)])

        captured = capsys.readouterr()
        summary = json.loads(captured.out)
        assert summary["error_cases"] == 3
        assert summary["rule_candidates"] >= 1
        assert output_path.exists()


class TestRetrieveCommand:
    """retrieve 子命令集成测试。"""

    def test_retrieve_runs(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str],
    ) -> None:
        # 准备错误案例文件
        errors_path = tmp_path / "error_cases.jsonl"
        error_records = [
            {
                "problem_id": f"e{i}",
                "expected": "2",
                "prediction": "5",
                "subject": "linear_algebra",
                "subfield": "eigen_diagonalization",
                "route_subject": "calculus",
                "route_subfield": "determinant_matrix_ops",
                "rule_name": "",
                "failure_stage": "route",
                "failure_type": "route_error",
                "failure_reason": "test",
                "evidence": {"matched_keywords": ["eigenvalue", "matrix"]},
                "confidence": 0.85,
            }
            for i in range(3)
        ]
        with errors_path.open("w", encoding="utf-8") as f:
            for r in error_records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

        main([
            "retrieve", "--problem-id", "999",
            "--errors", str(errors_path),
            "--top-k", "3",
        ])

        captured = capsys.readouterr()
        result = json.loads(captured.out)
        assert result["query_problem_id"] == "999"
        assert "results" in result

    def test_retrieve_no_data(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str],
    ) -> None:
        """无错误案例文件时不应崩溃，且结果应为空。

        隔离默认 correct 路径：显式传入一个临时空文件，避免命中磁盘上的
        data/knowledge/correct_cases.jsonl（之前因未隔离默认路径而读到真实
        正确案例，导致 results 非空、断言失败）。
        """
        correct_path = tmp_path / "correct.jsonl"
        correct_path.write_text("")
        main([
            "retrieve", "--problem-id", "001",
            "--errors", str(tmp_path / "nonexistent.jsonl"),
            "--correct", str(correct_path),
        ])
        captured = capsys.readouterr()
        result = json.loads(captured.out)
        assert result["results"] == []
