"""SymPy 数学工具的兼容汇总入口。

这个文件故意保持很薄。真正的工具入口放在 10 个核心工具模块里，例如
``linear_algebra_tools``、``calculus_tools`` 和 ``discrete_tools``。
共享的解析、格式化和运行时辅助函数放在 ``math_tools.common`` 下面。
"""

from math_tools.advanced_math_tools import simple_residue
from math_tools.calculus_tools import elementary_calculus, inverse_integral_derivative
from math_tools.common.formatter import format_answer, normalize_result
from math_tools.common.parser import (
    _normalize_expression_for_sympify,
    extract_latex_fragments,
    latex_to_sympy,
    parse_latex_safe,
    regex_extract_and_sympify,
)
from math_tools.common.runtime import SYMPY_TIMEOUT, run_with_timeout
from math_tools.common.validator import sympy_equivalent
from math_tools.discrete_tools import combinatorics_counting, number_theory_arithmetic
from math_tools.linear_algebra_tools import linear_algebra_symbolic

__all__ = [
    "SYMPY_TIMEOUT",
    "extract_latex_fragments",
    "parse_latex_safe",
    "_normalize_expression_for_sympify",
    "regex_extract_and_sympify",
    "latex_to_sympy",
    "normalize_result",
    "format_answer",
    "run_with_timeout",
    "elementary_calculus",
    "linear_algebra_symbolic",
    "simple_residue",
    "number_theory_arithmetic",
    "inverse_integral_derivative",
    "combinatorics_counting",
    "sympy_equivalent",
]
