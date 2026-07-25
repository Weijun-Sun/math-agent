"""项目级数学解题工具库。

该包放在项目根目录，和 ``agent_core`` 分开，方便把数学工具作为可复用、
可测试的独立能力维护，而不是混进智能体调度代码里。
"""

from math_tools import fourier_tools, sympy_tools, tool_catalog

__all__ = ["sympy_tools", "fourier_tools", "tool_catalog"]
