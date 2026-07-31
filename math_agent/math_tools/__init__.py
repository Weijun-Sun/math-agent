"""Math tools organized by the competition subject taxonomy.

The package stays separate from agent orchestration so mathematical functions
remain reusable, schema-driven, and independently testable.
"""

from . import sympy_tools, tool_catalog
from .mathematical_analysis import fourier_tools

__all__ = ["sympy_tools", "fourier_tools", "tool_catalog"]
