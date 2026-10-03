from __future__ import annotations

import sys

from main import parse_args
from math_agent.agent_algorithms.config import AgentConfig


def test_code_tool_cli_defaults_to_config_and_accepts_both_modes(monkeypatch):
    assert AgentConfig().enable_compute_tool is True
    for flags, expected in [((), None), (("--code-tool",), True), (("--no-code-tool",), False)]:
        monkeypatch.setattr(sys, "argv", ["main.py", *flags])
        assert parse_args().code_tool is expected


def test_only_idx_accepts_string_problem_ids(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        ["main.py", "--only_idx", "AIME2025-I-13"],
    )

    assert parse_args().only_idx == ["AIME2025-I-13"]
