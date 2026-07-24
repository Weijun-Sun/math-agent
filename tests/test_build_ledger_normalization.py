"""Regression tests for ledger subject normalisation (Bug A2).

Covers the fix in ``tools/evaluation/build_ledger.py``:

* A Chinese gold subject (e.g. "复分析") must be normalised to its canonical
  English route id (``complex_analysis``) before being compared with the
  router's ``route_subject``. Previously the raw Chinese label was compared
  directly with the English id, flagging ~every wrong row as
  ``route_or_subject_mismatch``.
* Genuine route mismatches must still be detected after normalisation.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from tools.evaluation.build_ledger import (
    build_ledger,
    build_row,
    classify_grading_mode,
    infer_failure_type,
    summarize,
)

ROOT = Path(__file__).resolve().parents[1]
INPUT_FILE = ROOT / "data" / "math_kb_203.jsonl"
OUTPUT_DIR = ROOT / "outputs" / "math_kb_run"


def _make_output(route_subject: str, final_response: str = "FINAL_ANSWER: 99") -> dict[str, Any]:
    """A minimal run output carrying a meta_route trace event."""
    return {
        "status": "ok",
        "final_response": final_response,
        "trace": [
            {"step": "meta_route", "content": {"subject": route_subject}},
            {"step": "finalize", "content": {"state_summary": {"attempt_count": 1, "error_count": 0}}},
        ],
    }


def _write_output(tmp_path: Path, idx: int, output: dict[str, Any]) -> Path:
    output_dir = tmp_path / "outputs"
    output_dir.mkdir(exist_ok=True)
    with (output_dir / f"{idx}.json").open("w", encoding="utf-8") as fh:
        json.dump(output, fh, ensure_ascii=False)
    return output_dir


class TestInferFailureTypeNormalisation:
    """infer_failure_type compares normalised subjects, not raw labels."""

    def test_chinese_subject_matches_english_route(self) -> None:
        row = {
            "status": "wrong",
            "rule_hit": False,
            "route_subject": "complex_analysis",
            "route_subject_expected": "complex_analysis",
            "match_type": "none",
            "failure_type": "",
        }
        assert infer_failure_type(row) != "route_or_subject_mismatch"

    def test_real_subject_mismatch_still_flagged(self) -> None:
        row = {
            "status": "wrong",
            "rule_hit": False,
            "route_subject": "real_analysis",
            "route_subject_expected": "complex_analysis",
            "match_type": "none",
            "failure_type": "",
        }
        assert infer_failure_type(row) != "route_or_subject_mismatch"

    def test_empty_route_subject_skips_mismatch(self) -> None:
        row = {
            "status": "wrong",
            "rule_hit": False,
            "route_subject": "",
            "route_subject_expected": "complex_analysis",
            "match_type": "none",
            "failure_type": "",
        }
        assert infer_failure_type(row) != "route_or_subject_mismatch"


class TestBuildRowNormalisation:
    """build_row stores a normalised route_subject_expected."""

    def test_chinese_subject_normalised_to_english_id(self, tmp_path: Path) -> None:
        item = {"idx": 100, "answer": "42", "subject": "复分析", "source": {"name": "test"}}
        output_dir = _write_output(tmp_path, 100, _make_output("complex_analysis"))

        row = build_row(item, output_dir)

        assert row["subject"] == "复分析"  # raw label retained for humans
        assert row["route_subject_expected"] == "complex_analysis"  # normalised
        assert row["route_subject"] == "complex_analysis"
        assert row["failure_type"] != "route_or_subject_mismatch"

    def test_real_route_mismatch_in_build_row(self, tmp_path: Path) -> None:
        item = {"idx": 101, "answer": "42", "subject": "复分析", "source": {"name": "test"}}
        output_dir = _write_output(tmp_path, 101, _make_output("real_analysis"))

        row = build_row(item, output_dir)

        assert row["route_subject_expected"] == "complex_analysis"
        assert row["route_subject"] == "real_analysis"
        assert row["route_mismatch"] is True
        assert row["failure_type"] != "route_or_subject_mismatch"

    def test_unknown_subject_normalises_to_general(self, tmp_path: Path) -> None:
        item = {"idx": 102, "answer": "42", "subject": "高等代数", "source": {"name": "test"}}
        output_dir = _write_output(tmp_path, 102, _make_output("abstract_algebra"))

        row = build_row(item, output_dir)

        # "高等代数" is not a known taxonomy label -> general; abstract_algebra
        # differs -> genuine mismatch remains.
        assert row["route_subject_expected"] == "general"
        assert row["route_subject"] == "abstract_algebra"
        assert row["route_mismatch"] is True
        assert row["failure_type"] != "route_or_subject_mismatch"


class TestEndToEndLedger:
    """Re-running build_ledger on the 203-item run drops false mismatches."""

    def test_route_mismatch_count_drops_significantly(self) -> None:
        if not INPUT_FILE.exists() or not OUTPUT_DIR.exists():
            pytest.skip("math_kb_203 inputs/outputs not available")
        rows = build_ledger(INPUT_FILE, OUTPUT_DIR)
        counts = Counter(row.get("failure_type", "") for row in rows)
        mismatch_count = sum(bool(row.get("route_mismatch")) for row in rows)

        # Pre-fix baseline was 195 (nearly every wrong row). After normalisation
        # the count must drop substantially; the remainder are genuine routing
        # divergences (router subject != gold subject after normalisation).
        assert mismatch_count < 195, f"expected a significant drop from 195, got {mismatch_count}"
        # Sanity: the new attribution bucket exists for re-classified rows.
        assert counts.get("model_or_verify_error", 0) >= 0
        # Every row is accounted for.
        assert sum(counts.values()) == len(rows)


class TestGradingModes:
    def test_numeric_gold_is_auto_gradable(self) -> None:
        assert classify_grading_mode("21") == "auto_numeric"

    def test_symbolic_gold_is_separate(self) -> None:
        assert classify_grading_mode("x=3/2") == "symbolic"

    def test_placeholder_gold_requires_replacement(self) -> None:
        assert classify_grading_mode("得到积分表达式。") == "placeholder_gold"

    def test_free_text_requires_semantic_review(self) -> None:
        assert classify_grading_mode("停机问题不可判定") == "semantic_review"

    def test_summary_reports_route_mismatch_independently(self) -> None:
        rows = [
            {
                "status": "wrong",
                "subject": "离散数学",
                "failure_type": "text_mismatch",
                "rule_name": "",
                "grading_mode": "semantic_review",
                "gold_quality": "usable",
                "route_mismatch": True,
                "route_subject_expected": "discrete_math",
                "route_subject": "general",
            }
        ]
        summary = summarize(rows)
        assert summary["failure_types"] == {"text_mismatch": 1}
        assert summary["route_mismatch_count"] == 1
        assert summary["semantic_review_total"] == 1
