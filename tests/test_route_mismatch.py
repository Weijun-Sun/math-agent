"""route_mismatch 信号路径测试：detect_route_mismatches + mine_rules 路由分支。

覆盖：
- detect_route_mismatches：答案正确但路由错 → 记录；severity 分级；答案错误不记录；路由一致不记录
- mine_rules：route_mismatches 聚合为 router 改进候选规则（failure_type=="route_mismatch"）
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tools.problem_pipeline.error_detector import detect_route_mismatches
from tools.problem_pipeline.rule_miner import mine_rules
from tools.problem_pipeline.schemas import RouteMismatch


def _write_output(tmp_path: Path, idx: int, output: dict[str, Any]) -> Path:
    """写出输出文件并返回输出目录。"""
    output_dir = tmp_path / "outputs"
    output_dir.mkdir(exist_ok=True)
    with (output_dir / f"{idx}.json").open("w", encoding="utf-8") as f:
        json.dump(output, f)
    return output_dir


def _make_output(route_subject: str, route_subfield: str, final_response: str) -> dict[str, Any]:
    """构造一条带 meta_route trace 的输出。"""
    return {
        "status": "ok",
        "final_response": final_response,
        "trace": [
            {
                "step": "meta_route",
                "content": {
                    "subject": route_subject,
                    "subfield": route_subfield,
                },
            },
            {
                "step": "finalize",
                "content": {"final_response": final_response},
            },
        ],
    }


class TestDetectRouteMismatches:
    """detect_route_mismatches 核心行为。"""

    def test_correct_answer_general_expected_low_severity(self, tmp_path: Path) -> None:
        """答案正确，subject=高等代数→general（未知真实大类）→ severity=low。"""
        item = {"idx": 1, "problem": "求特征值", "answer": "3", "subject": "高等代数"}
        output = _make_output("abstract_algebra", "", "FINAL_ANSWER: 3")
        output_dir = _write_output(tmp_path, 1, output)

        mismatches = detect_route_mismatches([item], output_dir)
        assert len(mismatches) == 1
        m = mismatches[0]
        assert m.problem_id == "1"
        assert m.expected_subject == "general"
        assert m.route_subject == "abstract_algebra"
        assert m.severity == "low"
        assert m.failure_type == "route_mismatch"

    def test_correct_answer_known_subject_high_severity(self, tmp_path: Path) -> None:
        """答案正确，subject=运筹学→operations_research（已知真实大类）→ severity=high。"""
        item = {"idx": 2, "problem": "最优化问题", "answer": "3", "subject": "运筹学"}
        output = _make_output("general", "", "FINAL_ANSWER: 3")
        output_dir = _write_output(tmp_path, 2, output)

        mismatches = detect_route_mismatches([item], output_dir)
        assert len(mismatches) == 1
        m = mismatches[0]
        assert m.expected_subject == "operations_research"
        assert m.route_subject == "general"
        assert m.severity == "high"

    def test_wrong_answer_not_recorded(self, tmp_path: Path) -> None:
        """答案错误 → 不记录为 route mismatch（由 detect_errors 处理）。"""
        item = {"idx": 3, "problem": "最优化问题", "answer": "3", "subject": "运筹学"}
        output = _make_output("general", "", "FINAL_ANSWER: 9")
        output_dir = _write_output(tmp_path, 3, output)

        mismatches = detect_route_mismatches([item], output_dir)
        assert mismatches == []

    def test_route_matches_expected_empty(self, tmp_path: Path) -> None:
        """router 路由到的 subject 与期望一致 → 空列表。"""
        item = {"idx": 4, "problem": "最优化问题", "answer": "3", "subject": "运筹学"}
        output = _make_output("operations_research", "", "FINAL_ANSWER: 3")
        output_dir = _write_output(tmp_path, 4, output)

        mismatches = detect_route_mismatches([item], output_dir)
        assert mismatches == []

    def test_missing_answer_skipped(self, tmp_path: Path) -> None:
        """无标准答案的题被跳过（无法确认 gold_match）。"""
        item = {"idx": 5, "problem": "最优化问题", "answer": None, "subject": "运筹学"}
        output = _make_output("general", "", "FINAL_ANSWER: 3")
        output_dir = _write_output(tmp_path, 5, output)

        mismatches = detect_route_mismatches([item], output_dir)
        assert mismatches == []

    def test_missing_output_skipped(self, tmp_path: Path) -> None:
        """输出文件缺失 → 跳过。"""
        item = {"idx": 6, "problem": "最优化问题", "answer": "3", "subject": "运筹学"}
        output_dir = tmp_path / "outputs"
        output_dir.mkdir()

        mismatches = detect_route_mismatches([item], output_dir)
        assert mismatches == []

    def test_serialization_roundtrip(self, tmp_path: Path) -> None:
        """RouteMismatch 可 to_dict / from_dict 往返。"""
        item = {"idx": 7, "problem": "求特征值", "answer": "3", "subject": "高等代数"}
        output = _make_output("abstract_algebra", "", "FINAL_ANSWER: 3")
        output_dir = _write_output(tmp_path, 7, output)

        mismatches = detect_route_mismatches([item], output_dir)
        assert len(mismatches) == 1
        restored = RouteMismatch.from_dict(mismatches[0].to_dict())
        assert restored.problem_id == mismatches[0].problem_id
        assert restored.route_subject == mismatches[0].route_subject
        assert restored.severity == mismatches[0].severity
        assert restored.failure_type == "route_mismatch"


def _make_route_mismatch(
    problem_id: str,
    expected_subject: str,
    route_subject: str,
    expected: str = "3",
) -> RouteMismatch:
    """构造一条 RouteMismatch 信号。"""
    return RouteMismatch(
        problem_id=problem_id,
        subject="高等代数",
        expected_subject=expected_subject,
        route_subject=route_subject,
        route_subfield="",
        problem=f"题面 {problem_id}",
        expected=expected,
        prediction=expected,
        severity="high" if expected_subject != "general" else "low",
        failure_type="route_mismatch",
        evidence={
            "trace_steps": ["meta_route"],
            "route_subject": route_subject,
            "expected_subject": expected_subject,
        },
        confidence=0.85,
    )


class TestMineRouteRules:
    """mine_rules 路由分支：route_mismatch → router 改进候选规则。"""

    def test_route_mismatches_produce_candidate(self) -> None:
        """3 条同 (expected_subject, route_subject) 的信号 → 产出 1 条 route_mismatch 候选。"""
        mismatches = [
            _make_route_mismatch("p1", "operations_research", "abstract_algebra", "3"),
            _make_route_mismatch("p2", "operations_research", "abstract_algebra", "5"),
            _make_route_mismatch("p3", "operations_research", "abstract_algebra", "7"),
        ]
        # 无错误案例时仍应产出路由候选规则（闭环关键）
        rules = mine_rules([], [], route_mismatches=mismatches)
        route_rules = [r for r in rules if r.failure_type == "route_mismatch"]
        assert len(route_rules) >= 1
        rule = route_rules[0]
        assert set(rule.supporting_cases) == {"p1", "p2", "p3"}
        assert rule.scope == "operations_research"
        assert rule.proposed_action["target_file"] == "agent_core/router_taxonomy.py"
        assert rule.proposed_action["target_component"] == "SubjectSpec.patterns"
        assert rule.status == "needs_review"
        assert rule.support == 3

    def test_below_route_support_no_candidate(self) -> None:
        """单条信号（支持度 < _MIN_ROUTE_SUPPORT=2）→ 不产出候选。"""
        mismatches = [
            _make_route_mismatch("p1", "operations_research", "abstract_algebra"),
        ]
        rules = mine_rules([], [], route_mismatches=mismatches)
        assert all(r.failure_type != "route_mismatch" for r in rules)

    def test_none_route_mismatches_no_candidate(self) -> None:
        """route_mismatches 为 None → 无路由候选。"""
        rules = mine_rules([], [], route_mismatches=None)
        assert all(r.failure_type != "route_mismatch" for r in rules)

    def test_route_and_error_paths_combined(self) -> None:
        """路由分支与错误分支可共存：error_cases 非空时两类候选都产出。"""
        from tools.problem_pipeline.schemas import ErrorCase

        error_cases = [
            ErrorCase(
                problem_id=f"e{i}", expected="2", prediction="6",
                subject="linear_algebra", subfield="eigen_diagonalization",
                route_subject="calculus", route_subfield="derivatives_extrema",
                rule_name="", failure_stage="route", failure_type="route_error",
                failure_reason="test", evidence={}, confidence=0.85,
            )
            for i in range(3)
        ]
        mismatches = [
            _make_route_mismatch(f"p{i}", "operations_research", "abstract_algebra", str(i))
            for i in range(3)
        ]
        rules = mine_rules(error_cases, [], route_mismatches=mismatches)
        types = {r.failure_type for r in rules}
        assert "route_error" in types
        assert "route_mismatch" in types
