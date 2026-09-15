from __future__ import annotations

from math_agent.agent_algorithms.agents.thinking.coverage_check import (
    _parse_coverage_result,
)


def test_coverage_parser_accepts_only_current_report_protocol() -> None:
    current = """
<coverage_report>
<missing_obligation>NONE</missing_obligation>
<reason>题目要求已经全部覆盖。</reason>
<strategy>NONE</strategy>
<strategy_history>NONE</strategy_history>
<next_action>NONE</next_action>
<coverage_status>sufficient</coverage_status>
</coverage_report>
"""
    parsed = _parse_coverage_result(current)

    assert parsed is not None
    assert parsed["coverage_status"] == "sufficient"


def test_coverage_parser_rejects_removed_compact_protocol() -> None:
    legacy = """
<coverage>insufficient</coverage>
<reason>还缺少最后一步。</reason>
"""

    assert _parse_coverage_result(legacy) is None


def test_coverage_parser_rejects_removed_field_aliases() -> None:
    legacy = """
<coverage_report>
<missing>还缺少最后一步。</missing>
<reason>尚未完成。</reason>
<strategy><statement>完成推导。</statement></strategy>
<strategy_history>NONE</strategy_history>
<next_action>
<statement>计算最后一项。</statement>
<done_when>得到精确值。</done_when>
<why>该值决定答案。</why>
</next_action>
<status>insufficient</status>
</coverage_report>
"""

    assert _parse_coverage_result(legacy) is None
