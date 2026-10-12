"""Production Thinking-mode compute_agent and its sandbox adapter."""

from .compute_solver import (
    MaintenanceError,
    PersistentComputeSolver,
    SYSTEM_PROMPT,
    apply_edits,
    parse_action,
    validate_patch_contract,
)
from .compute_workflow import COMPUTE_AGENT_TOOL, ComputeAgentTool, ComputeWorkflow
from .sandbox import CodeSandbox, SandboxResult

__all__ = [
    "CodeSandbox",
    "ComputeAgentTool",
    "ComputeWorkflow",
    "MaintenanceError",
    "PersistentComputeSolver",
    "SYSTEM_PROMPT",
    "COMPUTE_AGENT_TOOL",
    "SandboxResult",
    "apply_edits",
    "parse_action",
    "validate_patch_contract",
]
