from __future__ import annotations

"""Math agent package.

This package keeps a thin compatibility surface for legacy imports while the
real implementations live in the new subpackages.
"""

from importlib import import_module
from types import ModuleType

_LEGACY_MODULES: dict[str, str] = {
    "answer_check": "math_agent.verification.answer_check",
    "answer_compiler": "math_agent.answering.compiler",
    "answer_extractor": "math_agent.answering.answer_extractor",
    "math_types": "math_agent.schemas",
    "mathmcp_protocol": "math_agent.mathmcp.protocol",
    "router_taxonomy": "math_agent.knowledge.capabilities.router_taxonomy",
    "rule_solvers": "math_agent.rule_tools.rule_solvers",
    "tool_dispatcher": "math_agent.mathmcp.tool_dispatcher",
}

__all__ = sorted(_LEGACY_MODULES)


def __getattr__(name: str) -> ModuleType:
    target = _LEGACY_MODULES.get(name)
    if target is None:
        raise AttributeError(f"module 'math_agent' has no attribute '{name}'")
    module = import_module(target)
    globals()[name] = module
    return module


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
