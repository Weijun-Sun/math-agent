# OpenAI-Math 常量模块：保存 token 预算、证据类型和路由提示映射。
from __future__ import annotations

REASON_MAX_TOKENS_SINGLE = 16000
REASON_MAX_TOKENS_MULTI = 1536
REASON_MAX_TOKENS_COMPLEX = 2048
ANSWER_REPAIR_MAX_TOKENS = 512
EXTRACTOR_MAX_TOKENS = 1024

CONCLUSION_TYPES_REQUIRING_EVIDENCE = {
    "numeric",
    "symbolic",
    "equation_solution",
    "matrix_computation",
    "calculus_computation",
}

ROUTE_CONCLUSION_TYPE_HINTS = {
    "derivatives_extrema": "calculus_computation",
    "limits_continuity": "calculus_computation",
    "integrals_methods": "calculus_computation",
    "series_convergence": "calculus_computation",
    "linear_system_elimination": "equation_solution",
    "determinant_matrix_ops": "matrix_computation",
    "eigen_diagonalization": "matrix_computation",
    "quadratic_forms_definiteness": "matrix_computation",
    "linear_algebra_symbolic": "matrix_computation",
    "simple_residue": "symbolic",
    "complex_integral_residue": "symbolic",
    "divisibility_congruence": "numeric",
    "crt_inverse_order": "numeric",
    "combinatorial_counting": "numeric",
}


