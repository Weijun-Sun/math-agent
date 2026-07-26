"""Regression coverage for the Answer Compiler protocol."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from math_agent.agent_algorithms.drt_math.bootstrap import DRTMathEnvironment


ROOT = Path(__file__).resolve().parents[1]
RUN_DIR = ROOT / "outputs" / "math_kb_run"


def _protocol(answer: str) -> str:
    return f"[[ANSWER_BEGIN]]\n[[PART_1]]\n{answer}\n[[ANSWER_END]]"


def _load_run(idx: int) -> dict[str, Any] | None:
    path = RUN_DIR / f"{idx}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _candidate_response_text(run: dict[str, Any]) -> str:
    for event in run.get("trace", []):
        if not str(event.get("step", "")).startswith("policy_call_"):
            continue
        content = event.get("content")
        if not isinstance(content, dict):
            continue
        for key in ("response_tail", "response_preview"):
            if content.get(key):
                return str(content[key])
    return ""


def test_idx_302_descriptive_answer_survives_protocol() -> None:
    run = _load_run(302)
    if run is None:
        pytest.skip("outputs/math_kb_run/302.json not available")
    candidate = _candidate_response_text(run)
    assert candidate

    marker = "FINAL_ANSWER:"
    answer = candidate.rsplit(marker, 1)[-1].strip() if marker in candidate else candidate
    extracted = DRTMathEnvironment._extract_final_answer(_protocol(answer))

    assert extracted not in {"11/16", "0.6875"}
    assert "稳定" in extracted


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("23", "23"),
        ("1/2", "1/2"),
        ("(1,2)", "(1,2)"),
        ("42", "42"),
        ("0.6875", "0.6875"),
        ("μ=2.5时x=0不稳定，x=0.6稳定", "μ=2.5时x=0不稳定，x=0.6稳定"),
    ],
)
def test_protocol_preserves_complete_answer(answer: str, expected: str) -> None:
    assert DRTMathEnvironment._extract_final_answer(_protocol(answer)) == expected


@pytest.mark.parametrize(
    "text",
    [
        "经过计算，稳定不动点为 x=3。\nWait, let me re-verify",
        "计算得到结果为 23。\n*Final Plan:* verify everything",
        "推导完毕，最终结果为 5。\n[Conclusion] QED",
        r"The determinant evaluates to \boxed{23} as required.",
        "FINAL_ANSWER: 1/2",
    ],
)
def test_uncompiled_text_is_not_guessed(text: str) -> None:
    assert DRTMathEnvironment._extract_final_answer(text) == ""


def test_multi_part_protocol_preserves_all_parts() -> None:
    text = (
        "[[ANSWER_BEGIN]]\n"
        "[[PART_1]]\n最优解(3,3/2)\n"
        "[[PART_2]]\n最优值21\n"
        "[[ANSWER_END]]"
    )
    assert DRTMathEnvironment._extract_final_answer(text) == "1. 最优解(3,3/2)\n2. 最优值21"
