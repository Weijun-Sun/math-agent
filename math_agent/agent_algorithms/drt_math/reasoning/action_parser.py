# DRT-Math 动作解析模块：把模型输出解析成受控的 ActionRequest。
from __future__ import annotations

from math_agent.mathmcp import protocol as mathmcp_protocol


def parse_action(data, tool_requests):  # noqa: ANN001
    return mathmcp_protocol.normalize_policy_action(data, tool_requests)

