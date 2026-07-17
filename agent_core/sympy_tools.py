"""数学工具库的旧路径兼容入口。

新代码应优先从 ``math_tools.sympy_tools`` 导入。保留这个模块，是为了避免
项目结构整理后旧代码的导入路径立刻失效。
"""

from math_tools.sympy_tools import *  # noqa: F401,F403
