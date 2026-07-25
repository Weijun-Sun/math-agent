"""route_mismatch 淇″彿璺緞娴嬭瘯锛歞etect_route_mismatches + mine_rules 璺敱鍒嗘敮銆?

瑕嗙洊锛?
- detect_route_mismatches锛氱瓟妗堟纭絾璺敱閿?鈫?璁板綍锛泂everity 鍒嗙骇锛涚瓟妗堥敊璇笉璁板綍锛涜矾鐢变竴鑷翠笉璁板綍
- mine_rules锛歳oute_mismatches 鑱氬悎涓?router 鏀硅繘鍊欓€夎鍒欙紙failure_type=="route_mismatch"锛?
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
    """鍐欏嚭杈撳嚭鏂囦欢骞惰繑鍥炶緭鍑虹洰褰曘€?""
    output_dir = tmp_path / "outputs"
    output_dir.mkdir(exist_ok=True)
    with (output_dir / f"{idx}.json").open("w", encoding="utf-8") as f:
        json.dump(output, f)
    return output_dir


def _make_output(route_subject: str, route_subfield: str, final_response: str) -> dict[str, Any]:
    """鏋勯€犱竴鏉″甫 meta_route trace 鐨勮緭鍑恒€?""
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
    """detect_route_mismatches 鏍稿績琛屼负銆?""

    def test_correct_answer_general_expected_low_severity(self, tmp_path: Path) -> None:
        """绛旀姝ｇ‘锛宻ubject=楂樼瓑浠ｆ暟鈫抔eneral锛堟湭鐭ョ湡瀹炲ぇ绫伙級鈫?severity=low銆?""
        item = {"idx": 1, "problem": "姹傜壒寰佸€?, "answer": "3", "subject": "楂樼瓑浠ｆ暟"}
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
        """绛旀姝ｇ‘锛宻ubject=杩愮瀛︹啋operations_research锛堝凡鐭ョ湡瀹炲ぇ绫伙級鈫?severity=high銆?""
        item = {"idx": 2, "problem": "鏈€浼樺寲闂", "answer": "3", "subject": "杩愮瀛?}
        output = _make_output("general", "", "FINAL_ANSWER: 3")
        output_dir = _write_output(tmp_path, 2, output)

        mismatches = detect_route_mismatches([item], output_dir)
        assert len(mismatches) == 1
        m = mismatches[0]
        assert m.expected_subject == "operations_research"
        assert m.route_subject == "general"
        assert m.severity == "high"

    def test_wrong_answer_not_recorded(self, tmp_path: Path) -> None:
        """绛旀閿欒 鈫?涓嶈褰曚负 route mismatch锛堢敱 detect_errors 澶勭悊锛夈€?""
        item = {"idx": 3, "problem": "鏈€浼樺寲闂", "answer": "3", "subject": "杩愮瀛?}
        output = _make_output("general", "", "FINAL_ANSWER: 9")
        output_dir = _write_output(tmp_path, 3, output)

        mismatches = detect_route_mismatches([item], output_dir)
        assert mismatches == []

    def test_route_matches_expected_empty(self, tmp_path: Path) -> None:
        """router 璺敱鍒扮殑 subject 涓庢湡鏈涗竴鑷?鈫?绌哄垪琛ㄣ€?""
        item = {"idx": 4, "problem": "鏈€浼樺寲闂", "answer": "3", "subject": "杩愮瀛?}
        output = _make_output("operations_research", "", "FINAL_ANSWER: 3")
        output_dir = _write_output(tmp_path, 4, output)

        mismatches = detect_route_mismatches([item], output_dir)
        assert mismatches == []

    def test_missing_answer_skipped(self, tmp_path: Path) -> None:
        """鏃犳爣鍑嗙瓟妗堢殑棰樿璺宠繃锛堟棤娉曠‘璁?gold_match锛夈€?""
        item = {"idx": 5, "problem": "鏈€浼樺寲闂", "answer": None, "subject": "杩愮瀛?}
        output = _make_output("general", "", "FINAL_ANSWER: 3")
        output_dir = _write_output(tmp_path, 5, output)

        mismatches = detect_route_mismatches([item], output_dir)
        assert mismatches == []

    def test_missing_output_skipped(self, tmp_path: Path) -> None:
        """杈撳嚭鏂囦欢缂哄け 鈫?璺宠繃銆?""
        item = {"idx": 6, "problem": "鏈€浼樺寲闂", "answer": "3", "subject": "杩愮瀛?}
        output_dir = tmp_path / "outputs"
        output_dir.mkdir()

        mismatches = detect_route_mismatches([item], output_dir)
        assert mismatches == []

    def test_serialization_roundtrip(self, tmp_path: Path) -> None:
        """RouteMismatch 鍙?to_dict / from_dict 寰€杩斻€?""
        item = {"idx": 7, "problem": "姹傜壒寰佸€?, "answer": "3", "subject": "楂樼瓑浠ｆ暟"}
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
    """鏋勯€犱竴鏉?RouteMismatch 淇″彿銆?""
    return RouteMismatch(
        problem_id=problem_id,
        subject="楂樼瓑浠ｆ暟",
        expected_subject=expected_subject,
        route_subject=route_subject,
        route_subfield="",
        problem=f"棰橀潰 {problem_id}",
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
    """mine_rules 璺敱鍒嗘敮锛歳oute_mismatch 鈫?router 鏀硅繘鍊欓€夎鍒欍€?""

    def test_route_mismatches_produce_candidate(self) -> None:
        """3 鏉″悓 (expected_subject, route_subject) 鐨勪俊鍙?鈫?浜у嚭 1 鏉?route_mismatch 鍊欓€夈€?""
        mismatches = [
            _make_route_mismatch("p1", "operations_research", "abstract_algebra", "3"),
            _make_route_mismatch("p2", "operations_research", "abstract_algebra", "5"),
            _make_route_mismatch("p3", "operations_research", "abstract_algebra", "7"),
        ]
        # 鏃犻敊璇渚嬫椂浠嶅簲浜у嚭璺敱鍊欓€夎鍒欙紙闂幆鍏抽敭锛?
        rules = mine_rules([], [], route_mismatches=mismatches)
        route_rules = [r for r in rules if r.failure_type == "route_mismatch"]
        assert len(route_rules) >= 1
        rule = route_rules[0]
        assert set(rule.supporting_cases) == {"p1", "p2", "p3"}
        assert rule.scope == "operations_research"
        assert rule.proposed_action["target_file"] == "math_agent/router_taxonomy.py"
        assert rule.proposed_action["target_component"] == "SubjectSpec.patterns"
        assert rule.status == "needs_review"
        assert rule.support == 3

    def test_below_route_support_no_candidate(self) -> None:
        """鍗曟潯淇″彿锛堟敮鎸佸害 < _MIN_ROUTE_SUPPORT=2锛夆啋 涓嶄骇鍑哄€欓€夈€?""
        mismatches = [
            _make_route_mismatch("p1", "operations_research", "abstract_algebra"),
        ]
        rules = mine_rules([], [], route_mismatches=mismatches)
        assert all(r.failure_type != "route_mismatch" for r in rules)

    def test_none_route_mismatches_no_candidate(self) -> None:
        """route_mismatches 涓?None 鈫?鏃犺矾鐢卞€欓€夈€?""
        rules = mine_rules([], [], route_mismatches=None)
        assert all(r.failure_type != "route_mismatch" for r in rules)

    def test_route_and_error_paths_combined(self) -> None:
        """璺敱鍒嗘敮涓庨敊璇垎鏀彲鍏卞瓨锛歟rror_cases 闈炵┖鏃朵袱绫诲€欓€夐兘浜у嚭銆?""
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

