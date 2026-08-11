# math_tools 目录说明

这里是真正的数学计算工具库。它只负责“算得准”，不负责整道题怎么做。

## 目录结构

- `common/`：表达式解析、格式化、运行时和校验公共组件。
- `advanced_math_tools.py`：更复杂的数学能力封装。
- `calculus_tools.py`：极限、导数、积分、级数。
- `discrete_tools.py`：离散数学、组合、逻辑相关工具。
- `equation_tools.py`：方程、方程组与求解。
- `expression_tools.py`：表达式解析、化简、代入。
- `fourier_tools.py`：傅里叶相关工具。
- `linear_algebra_tools.py`：矩阵、行列式、秩、特征值等。
- `ode_numeric_tools.py`：常微分方程与数值求解。
- `probability_tools.py`：概率相关工具。
- `statistics_tools.py`：统计相关工具。
- `sympy_tools.py`：SymPy 兼容总入口。
- `tool_catalog.py`：工具目录与标签查询。
- `trig_exp_log_tools.py`：三角、指数、对数工具。
- `__init__.py`：包入口。

## 使用原则

- 这里放的是可调用函数，不放解题流程。
- 单个文件对应一个能力域，不把所有公式塞进一个大文件。
- 路由先筛工具，MathMCP 再调用，LLM 不直接接触全部工具。
