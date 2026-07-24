"""Regression tests for final-answer extraction (Bug A1).

Covers the over-degradation fixed in ``user_agent.py``:

* Free-text / descriptive answers must not be collapsed to their last numeric
  fragment (idx 302 used to become ``11/16`` from ``0.6875``).
* Reasoning fragments (``Wait...``, ``Final Plan``, ``[Conclusion]``) must not
  be promoted to the final answer when they appear as the response's last line.
* Pure numeric / structured happy paths (``\\boxed{23}``, ``FINAL_ANSWER: 1/2``,
  ``(1,2)``) must keep working unchanged.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

import user_agent

REASONING_AGENT = user_agent.ReasoningAgent
ROOT = Path(__file__).resolve().parents[1]
RUN_DIR = ROOT / "outputs" / "math_kb_run"


def _load_run(idx: int) -> dict[str, Any] | None:
    path = RUN_DIR / f"{idx}.json"
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _candidate_response_text(run: dict[str, Any]) -> str:
    """Recover the model response text recorded in a run's policy trace."""
    for event in run.get("trace", []):
        if not str(event.get("step", "")).startswith("policy_call_"):
            continue
        content = event.get("content")
        if not isinstance(content, dict):
            continue
        for key in ("response_tail", "response_preview"):
            value = content.get(key)
            if value:
                return str(value)
    return ""


class TestIdx302NotCollapsed:
    """idx 302: the logistic-map stability statement must survive extraction."""

    def test_idx_302_preserves_statement(self) -> None:
        run = _load_run(302)
        if run is None:
            pytest.skip("outputs/math_kb_run/302.json not available")
        text = _candidate_response_text(run)
        assert text, "expected a candidate response text for idx 302"

        extracted = REASONING_AGENT._extract_final_answer(text)

        # The stored degradation was "11/16" (last number 0.6875 -> Fraction).
        assert extracted != "11/16"
        # It must not be a bare trailing number either.
        assert extracted != "0.6875"
        assert not extracted.replace("/", "").replace(".", "").isdigit(), (
            f"expected a descriptive answer, got numeric {extracted!r}"
        )
        # The stability statement should be preserved verbatim.
        assert "稳定" in extracted


class TestReasoningFragmentsRejected:
    """Reasoning fragments as the last line must not become the final answer."""

    def test_wait_fragment_not_returned(self) -> None:
        text = "经过计算，稳定不动点为 x=3。\nWait, let me re-verify"
        extracted = REASONING_AGENT._extract_final_answer(text)
        assert extracted != "Wait, let me re-verify"
        assert extracted != "Wait"
        # The body's numeric answer is returned as a low-confidence guess, not
        # the fragment.
        assert extracted == "3"

    def test_final_plan_fragment_not_returned(self) -> None:
        text = "计算得到结果为 23。\n*Final Plan:* verify everything"
        extracted = REASONING_AGENT._extract_final_answer(text)
        assert extracted != "Final Plan"
        assert not extracted.lower().lstrip("*_ ").startswith("final plan")
        assert extracted == "23"

    def test_conclusion_fragment_not_returned(self) -> None:
        text = "推导完毕，最终结果为 5。\n[Conclusion] QED"
        extracted = REASONING_AGENT._extract_final_answer(text)
        assert extracted != "[Conclusion] QED"
        assert extracted != "[Conclusion]"
        assert extracted == "5"

    def test_is_reasoning_fragment_keeps_real_interval(self) -> None:
        """``[0, 1)`` is a real interval answer, not a reasoning fragment."""
        assert not REASONING_AGENT._is_reasoning_fragment("[0, 1)")
        assert not REASONING_AGENT._is_reasoning_fragment("[0,1)")

    def test_is_reasoning_fragment_detects_meta_markers(self) -> None:
        assert REASONING_AGENT._is_reasoning_fragment("Wait...")
        assert REASONING_AGENT._is_reasoning_fragment("Final Plan")
        assert REASONING_AGENT._is_reasoning_fragment("[Conclusion]")
        assert REASONING_AGENT._is_reasoning_fragment("[Result]")
        assert REASONING_AGENT._is_reasoning_fragment("*Final Plan:*")


class TestNumericHappyPath:
    """Pure numeric / structured answers must extract unchanged."""

    def test_boxed_integer(self) -> None:
        text = r"The determinant evaluates to \boxed{23} as required."
        assert REASONING_AGENT._extract_final_answer(text) == "23"

    def test_final_answer_fraction(self) -> None:
        text = "FINAL_ANSWER: 1/2"
        assert REASONING_AGENT._extract_final_answer(text) == "1/2"

    def test_final_answer_tuple(self) -> None:
        text = "FINAL_ANSWER: (1,2)"
        assert REASONING_AGENT._extract_final_answer(text) == "(1,2)"

    def test_final_answer_chinese_marker(self) -> None:
        text = "最终答案: 42"
        assert REASONING_AGENT._extract_final_answer(text) == "42"

    def test_boxed_decimal(self) -> None:
        # 0.6875 normalises to the fraction 11/16 via _parse_number, which is
        # the existing _clean_answer behaviour for a *pure* numeric fragment.
        text = r"\boxed{0.6875}"
        assert REASONING_AGENT._extract_final_answer(text) == "11/16"


class TestFreeTextWithNumber:
    """Free text that merely contains a number must not degrade to that number."""

    def test_stability_statement_preserved(self) -> None:
        text = "稳定性条件为 r 满足 |r|<1 且 r=3 时不稳定"
        extracted = REASONING_AGENT._extract_final_answer(text)
        assert extracted != "3"
        assert extracted != "1"
        assert "稳定" in extracted

    def test_descriptive_answer_with_number_preserved(self) -> None:
        text = "FINAL_ANSWER: μ=2.5时，x=0不稳定，x=0.6稳定；μ=3.2时，x=0不稳定，x=0.6875不稳定"
        extracted = REASONING_AGENT._extract_final_answer(text)
        assert extracted != "11/16"
        assert extracted != "0.6875"
        assert "稳定" in extracted
