"""MCP-inspired in-process protocol for local mathematical tools.

This package deliberately has no network transport.  It provides explicit
definitions, requests, results, validation and transaction/artifact handling
for the local harness.
"""

from .errors import ToolInvariantError, ToolProtocolError
from .models import (
    LocalToolCallRequest,
    LocalToolCallResult,
    LocalToolDefinition,
    ToolArtifact,
    ToolContent,
    ToolEvent,
    ToolTransaction,
)
from .registry import LocalToolRegistry
from .runtime import LocalToolRuntime

__all__ = [
    "LocalToolCallRequest",
    "LocalToolCallResult",
    "LocalToolDefinition",
    "LocalToolRegistry",
    "LocalToolRuntime",
    "ToolArtifact",
    "ToolContent",
    "ToolEvent",
    "ToolInvariantError",
    "ToolProtocolError",
    "ToolTransaction",
]
