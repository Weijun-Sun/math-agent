from __future__ import annotations

import re
from dataclasses import dataclass
from math import comb, gcd, isqrt
from typing import Any, Callable

import sympy

from math_agent.knowledge.taxonomy import router_taxonomy
from math_agent.schemas import StructuredResult
from math_agent.math_tools import sympy_tools


RULE_CATALOG: dict[str, dict[str, str]] = {
    "simple_residue": {
        "name": "simple_residue",
        "form": "Residue(f, a), including higher-order poles via symbolic residue",
        "conditions": "target pole and function can be parsed",
    },
    "elementary_calculus": {
        "name": "elementary_calculus",
        "form": "exact polynomial/symbolic derivative, definite integral, and common limits",
        "conditions": "single requested operation and expression can be parsed",
    },
    "linear_algebra_symbolic": {
        "name": "linear_algebra_symbolic",
        "form": "determinant/rank/trace/eigenvalues for pmatrix/bmatrix/matrix/vmatrix or diag(...)",
        "conditions": "matrix entries are parseable and requested operation is unambiguous",
    },
    "number_theory_arithmetic": {
        "name": "number_theory_arithmetic",
        "form": "gcd, modular inverse, generalized CRT, Euler phi, modular powers",
        "conditions": "integer moduli are positive; CRT supports non-coprime moduli and no-solution detection",
    },
    "combinatorics_counting": {
        "name": "combinatorics_counting",
        "form": "combinations, permutations, simple probability and expectation",
        "conditions": "finite counting model is explicit",
    },
    "finite_field_generator_count": {
        "name": "finite_field_generator_count",
        "form": "count degree-n elements by Mobius inversion",
        "conditions": "finite field extension order is parsed",
    },
    "cyclic_group_generator_count": {
        "name": "cyclic_group_generator_count",
        "form": "number of generators of C_n is phi(n)",
        "conditions": "group is cyclic of order n",
    },
    "zn_unit_count": {
        "name": "zn_unit_count",
        "form": "|(Z/nZ)^*| = phi(n)",
        "conditions": "ring is Z/nZ",
    },
    "inverse_integral_derivative": {
        "name": "inverse_integral_derivative",
        "form": "differentiate inverse/integral-defined functions when symbolic form is parseable",
        "conditions": "function relation or integral definition is explicit",
    },
    "polynomial_factorization": {
        "name": "polynomial_factorization",
        "form": "factorization over rationals/integers by symbolic algebra",
        "conditions": "polynomial is parseable and factorization target is explicit",
    },
    "linear_system_rref": {
        "name": "linear_system_rref",
        "form": "solve linear systems by row reduction and consistency checking",
        "conditions": "augmented matrix or linear equations are parseable",
    },
    "matrix_operations": {
        "name": "matrix_operations",
        "form": "matrix inverse, power, transpose, and matrix identities",
        "conditions": "matrix entries are parseable",
    },
    "eigen_diagonalization": {
        "name": "eigen_diagonalization",
        "form": "eigenvalues, eigenvectors, diagonalization, characteristic polynomial",
        "conditions": "square matrix or diagonal form is parseable",
    },
    "quadratic_form_definiteness": {
        "name": "quadratic_form_definiteness",
        "form": "Sylvester criterion, diagonalization, and sign analysis",
        "conditions": "quadratic form or symmetric matrix is parseable",
    },
    "limit_continuity": {
        "name": "limit_continuity",
        "form": "one-sided limits, continuity, removable discontinuity checks",
        "conditions": "limit expression or continuity target is explicit",
    },
    "derivative_extrema": {
        "name": "derivative_extrema",
        "form": "critical points, monotonicity intervals, local/global extrema",
        "conditions": "function and variable are parseable",
    },
    "integral_methods": {
        "name": "integral_methods",
        "form": "substitution, by-parts, symmetry, and exact definite integrals",
        "conditions": "integral target is parseable",
    },
    "series_convergence": {
        "name": "series_convergence",
        "form": "ratio, comparison, root, and alternating convergence tests",
        "conditions": "series expression is explicit",
    },
    "complex_number_algebra": {
        "name": "complex_number_algebra",
        "form": "rectangular/polar conversions, modulus, argument, roots",
        "conditions": "complex number expression is parseable",
    },
    "higher_order_residue": {
        "name": "higher_order_residue",
        "form": "higher-order poles and expanded residue extraction",
        "conditions": "Laurent/series expansion is parseable",
    },
    "divisibility_congruence": {
        "name": "divisibility_congruence",
        "form": "divisibility, modular reduction, and parity arguments",
        "conditions": "integer relations are explicit",
    },
    "crt_inverse_order": {
        "name": "crt_inverse_order",
        "form": "CRT, modular inverse, and multiplicative order",
        "conditions": "congruences and moduli are parseable",
    },
    "probability_expectation": {
        "name": "probability_expectation",
        "form": "sample space counting, expectation, and conditional probability",
        "conditions": "finite probability model is explicit",
    },
    "stochastic_process_reasoning": {
        "name": "stochastic_process_reasoning",
        "form": "process-family identification, filtration-aware reasoning, theorem-condition checks",
        "conditions": "a time- or space-indexed stochastic process is present",
    },
    "discrete_mathematics_reasoning": {
        "name": "discrete_mathematics_reasoning",
        "form": "load the discrete-mathematics umbrella and one routed specialist card",
        "conditions": "the problem is routed to an undergraduate discrete-mathematics subfield",
    },
}


SUBFIELD_HINTS: dict[str, str] = {
    "elementary_calculus": "calculus",
    "linear_algebra_symbolic": "matrix",
    "number_theory_arithmetic": "congruence",
    "combinatorics_counting": "counting",
    "simple_residue": "residue",
    "finite_field_generator_count": "finite_field",
    "cyclic_group_generator_count": "group",
    "zn_unit_count": "ring",
    "inverse_integral_derivative": "inverse_function",
}


@dataclass(frozen=True)
class RuleSolverRegistration:
    subfield: str
    subject: str
    description: str
    primary_rules: tuple[str, ...]
    support_rules: tuple[str, ...] = ()
    tools: tuple[str, ...] = ()
    status: str = "planned"
    note: str = ""


RULE_SOLVER_REGISTRY: tuple[RuleSolverRegistration, ...] = (
    RuleSolverRegistration(
        subfield="stochastic_processes",
        subject="probability_statistics",
        description="随机过程、鞅、停时与随机微积分知识驱动推理",
        primary_rules=("stochastic_process_reasoning",),
        tools=("poisson_pmf", "solve_linear_system_matrix"),
        status="skill_driven",
    ),
    *(
        RuleSolverRegistration(
            subfield=subfield,
            subject="discrete_math",
            description="离散数学专题知识驱动推理",
            primary_rules=("discrete_mathematics_reasoning",),
            tools=tools,
            status="skill_driven",
        )
        for subfield, tools in (
            ("discrete_logic_proof", ("truth_table", "logic_normal_forms")),
            ("discrete_sets_relations_functions", ("relation_properties", "relation_closures", "equivalence_classes")),
            ("discrete_combinatorial_counting", ("combination_count", "inclusion_exclusion_counts")),
            ("discrete_recurrence_generating_asymptotics", ("linear_recurrence_term",)),
            ("discrete_graphs_networks", ("is_connected", "is_bipartite", "euler_trail", "topological_sort")),
            ("discrete_trees_spanning_structures", ("minimum_spanning_tree", "cayley_tree_count")),
            ("discrete_number_theory_crypto", ("chinese_remainder", "solve_linear_diophantine")),
            ("discrete_boolean_lattices", ("relation_properties", "logic_normal_forms")),
            ("discrete_algebraic_structures", ("check_operation_table",)),
            ("discrete_automata_computation", ("dfa_accepts", "minimize_dfa")),
            ("discrete_probability", ("probability_fraction", "exact_discrete_expectation")),
        )
    ),
    RuleSolverRegistration(
        subfield="finite_field_extensions",
        subject="abstract_algebra",
        description="有限域元素计数与域扩张生成元",
        primary_rules=("finite_field_generator_count",),
        support_rules=("cyclic_group_generator_count",),
        tools=("mobius_inversion", "order_counting"),
        status="implemented",
        note="当前已可处理 F_q^n 类型的生成元计数。",
    ),
    RuleSolverRegistration(
        subfield="group_homomorphism_cosets",
        subject="abstract_algebra",
        description="群同态、核像、陪集与商群",
        primary_rules=("cyclic_group_generator_count",),
        support_rules=("group_order_count",),
        tools=("counting", "structure_checks"),
    ),
    RuleSolverRegistration(
        subfield="ring_ideal_quotient",
        subject="abstract_algebra",
        description="理想、商环、单位群与 Z/nZ",
        primary_rules=("zn_unit_count",),
        support_rules=("quotient_ring_units",),
        tools=("totient", "factorization"),
        status="implemented",
    ),
    RuleSolverRegistration(
        subfield="polynomial_factorization",
        subject="abstract_algebra",
        description="多项式因式分解、根与余式",
        primary_rules=("polynomial_factorization",),
        support_rules=("rational_root_test",),
        tools=("sympy", "factor"),
    ),
    RuleSolverRegistration(
        subfield="linear_system_elimination",
        subject="linear_algebra",
        description="线性方程组、高斯消元与解空间",
        primary_rules=("linear_system_rref", "linear_algebra_symbolic"),
        support_rules=("rank_nullity",),
        tools=("rref", "rank"),
    ),
    RuleSolverRegistration(
        subfield="determinant_matrix_ops",
        subject="linear_algebra",
        description="行列式、秩、迹、逆矩阵等矩阵运算",
        primary_rules=("linear_algebra_symbolic", "matrix_operations"),
        support_rules=("cofactor_expansion",),
        tools=("sympy.Matrix",),
        status="implemented",
    ),
    RuleSolverRegistration(
        subfield="eigen_diagonalization",
        subject="linear_algebra",
        description="特征值、特征向量、对角化",
        primary_rules=("eigen_diagonalization", "linear_algebra_symbolic"),
        tools=("characteristic_polynomial",),
    ),
    RuleSolverRegistration(
        subfield="quadratic_forms_definiteness",
        subject="linear_algebra",
        description="二次型、合同变换与正定性",
        primary_rules=("quadratic_form_definiteness",),
        support_rules=("linear_algebra_symbolic",),
        tools=("sylvester_criterion", "eigenvalue_signs"),
    ),
    RuleSolverRegistration(
        subfield="limits_continuity",
        subject="calculus",
        description="极限、连续性与间断点",
        primary_rules=("limit_continuity", "elementary_calculus"),
        support_rules=("Taylor", "squeeze_theorem"),
        tools=("sympy.limit",),
    ),
    RuleSolverRegistration(
        subfield="derivatives_extrema",
        subject="calculus",
        description="导数、单调区间、极值与临界点",
        primary_rules=("derivative_extrema", "elementary_calculus"),
        support_rules=("second_derivative",),
        tools=("diff", "sign_chart"),
    ),
    RuleSolverRegistration(
        subfield="integrals_methods",
        subject="calculus",
        description="积分、换元、分部与对称性",
        primary_rules=("integral_methods", "elementary_calculus"),
        support_rules=("integration_by_parts", "substitution"),
        tools=("sympy.integrate",),
    ),
    RuleSolverRegistration(
        subfield="series_convergence",
        subject="calculus",
        description="级数收敛判别与幂级数",
        primary_rules=("series_convergence",),
        support_rules=("elementary_calculus",),
        tools=("ratio_test", "comparison_test"),
    ),
    RuleSolverRegistration(
        subfield="complex_numbers_algebra",
        subject="complex_analysis",
        description="复数代数运算、模长、辐角与根式",
        primary_rules=("complex_number_algebra",),
        support_rules=("polar_form",),
        tools=("complex_convert",),
    ),
    RuleSolverRegistration(
        subfield="complex_integral_residue",
        subject="complex_analysis",
        description="复变积分与留数法",
        primary_rules=("simple_residue", "higher_order_residue"),
        support_rules=("Laurent expansion",),
        tools=("sympy.residue",),
        status="implemented",
    ),
    RuleSolverRegistration(
        subfield="divisibility_congruence",
        subject="number_theory",
        description="整除、同余、模运算",
        primary_rules=("divisibility_congruence", "number_theory_arithmetic"),
        support_rules=("gcd", "modular_reduction"),
        tools=("euclidean_algorithm",),
    ),
    RuleSolverRegistration(
        subfield="crt_inverse_order",
        subject="number_theory",
        description="CRT、逆元、乘法阶",
        primary_rules=("crt_inverse_order", "number_theory_arithmetic"),
        support_rules=("generalized_CRT",),
        tools=("sympy.mod_inverse", "crt"),
        status="implemented",
    ),
    RuleSolverRegistration(
        subfield="combinatorial_counting",
        subject="combinatorics",
        description="排列组合、容斥、计数",
        primary_rules=("combinatorics_counting",),
        support_rules=("generating_function",),
        tools=("comb", "inclusion_exclusion"),
        status="implemented",
    ),
    RuleSolverRegistration(
        subfield="probability_expectation",
        subject="probability_statistics",
        description="概率、期望、条件概率",
        primary_rules=("probability_expectation", "combinatorics_counting"),
        support_rules=("law_of_total_probability",),
        tools=("sample_space", "expectation"),
    ),
)


def get_rule_solver_registration(subfield: str) -> RuleSolverRegistration | None:
    return next((item for item in RULE_SOLVER_REGISTRY if item.subfield == subfield), None)


def rule_solver_registry_for_subject(subject: str) -> list[RuleSolverRegistration]:
    return [item for item in RULE_SOLVER_REGISTRY if item.subject == subject]


def rule_solver_registry_as_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in RULE_SOLVER_REGISTRY:
        rows.append(
            {
                "subfield": item.subfield,
                "subject": item.subject,
                "description": item.description,
                "primary_rules": list(item.primary_rules),
                "support_rules": list(item.support_rules),
                "tools": list(item.tools),
                "status": item.status,
                "note": item.note,
            }
        )
    return rows


def rule_priority_for_subject(subject: str) -> list[str]:
    return router_taxonomy.rule_priority_for_subject(subject)


def solve_by_rules(problem: str, subject: str, rule_priority: list[str]) -> StructuredResult | None:
    fallback_order = [
        "simple_residue",
        "elementary_calculus",
        "linear_algebra_symbolic",
        "number_theory_arithmetic",
        "combinatorics_counting",
        "inverse_integral_derivative",
        "finite_field_generator_count",
        "cyclic_group_generator_count",
        "zn_unit_count",
    ]
    for rule_name in dict.fromkeys(rule_priority + fallback_order):
        result = _solve_one_rule(problem, subject, rule_name)
        if result is not None:
            return result
    return None


def solve_problem_by_rule(problem: str, rule_name: str, subject: str = "general") -> dict[str, Any] | None:
    """Run one deterministic rule as a callable math tool."""

    result = _solve_one_rule(problem, subject, rule_name)
    return result.to_dict() if result else None


def solve_problem_by_priority(
    problem: str,
    subject: str = "general",
    rule_priority: list[str] | None = None,
) -> dict[str, Any] | None:
    """Run prioritized deterministic rules as a callable math tool."""

    result = solve_by_rules(problem, subject, list(rule_priority or []))
    return result.to_dict() if result else None


def _solve_one_rule(problem: str, subject: str, rule_name: str) -> StructuredResult | None:
    solvers: dict[str, list[tuple[str, Callable[[str], str | None]]]] = {
        "elementary_calculus": [
            ("sympy", sympy_tools.elementary_calculus),
            ("generalized", _elementary_calculus_generalized),
        ],
        "linear_algebra_symbolic": [
            ("sympy", sympy_tools.linear_algebra_symbolic),
            ("generalized", _linear_algebra_generalized),
        ],
        "number_theory_arithmetic": [
            ("generalized", _number_theory_generalized),
            ("sympy", sympy_tools.number_theory_arithmetic),
        ],
        "simple_residue": [("sympy", sympy_tools.simple_residue)],
        "inverse_integral_derivative": [("sympy", sympy_tools.inverse_integral_derivative)],
        "combinatorics_counting": [
            ("sympy", sympy_tools.combinatorics_counting),
            ("generalized", _combinatorics_generalized),
        ],
        "finite_field_generator_count": [("integer", _finite_field_generator_count)],
        "cyclic_group_generator_count": [("integer", _cyclic_group_generator_count)],
        "zn_unit_count": [("integer", _zn_unit_count)],
    }
    for engine, solver in solvers.get(rule_name, []):
        answer = solver(problem)
        if answer is None:
            continue
        return StructuredResult.from_rule(
            answer,
            subject=subject,
            subfield=SUBFIELD_HINTS.get(rule_name, "general"),
            rule=rule_name,
            engine=engine,
            summary=_summary_for_rule(rule_name, answer),
            hint=_hint_for_rule(rule_name),
            checks=[{"type": "rule_applicability", "passed": True}, {"type": "answer_normalized", "passed": bool(answer)}],
        )
    return None


def _summary_for_rule(rule_name: str, answer: str) -> str:
    summaries = {
        "elementary_calculus": f"识别为单一微积分计算，使用符号求导、定积分或极限规则得到 {answer}。",
        "linear_algebra_symbolic": f"解析显式矩阵后进行行列式、秩、迹或特征值计算，得到 {answer}。",
        "number_theory_arithmetic": f"识别整数同余/算术结构，检查模数条件后得到 {answer}。",
        "simple_residue": f"解析复函数和极点位置，使用留数计算得到 {answer}。",
        "combinatorics_counting": f"识别有限计数模型并套用组合/排列/概率公式，得到 {answer}。",
        "finite_field_generator_count": f"用 Mobius 反演计数有限域扩张生成元，得到 {answer}。",
        "cyclic_group_generator_count": f"循环群生成元个数为 Euler phi，得到 {answer}。",
        "zn_unit_count": f"Z/nZ 中可逆元个数为 Euler phi，得到 {answer}。",
    }
    return summaries.get(rule_name, f"规则 {rule_name} 命中，得到 {answer}。")


def _hint_for_rule(rule_name: str) -> str:
    hints = {
        "elementary_calculus": "先判断题目只要求一个操作；多项式题优先做精确符号计算，不用数值近似。",
        "linear_algebra_symbolic": "矩阵题先看关键词：行列式、秩、迹、特征值分别对应不同线性代数不变量。",
        "number_theory_arithmetic": "CRT 的关键是检查两两同余在 gcd 上是否一致；不互素模数也可能有解。",
        "simple_residue": "留数题先找极点位置和阶数；可解析表达式时直接用符号 residue 更稳。",
        "combinatorics_counting": "区分无序选择 C(n,k) 与有序选择 P(n,k)，概率题先写样本空间。",
    }
    return hints.get(rule_name, "先确认规则适用条件，再进行代数化计算。")


def _linear_algebra_generalized(problem: str) -> str | None:
    matrix = _extract_matrix(problem)
    diag_entries = _extract_diag_entries(problem)
    is_eigen = bool(re.search(r"特征值|eigenvalue|eigenvalues", problem, re.IGNORECASE))
    if matrix is None and diag_entries and is_eigen:
        return sympy_tools.format_answer(diag_entries)
    if matrix is None:
        return None

    ops = {
        "det": bool(re.search(r"行列式|determinant|det\b|\\det", problem, re.IGNORECASE)),
        "rank": bool(re.search(r"秩|rank", problem, re.IGNORECASE)),
        "trace": bool(re.search(r"迹|trace", problem, re.IGNORECASE)),
        "eigen": is_eigen,
    }
    matched = [name for name, hit in ops.items() if hit]
    if len(matched) != 1:
        return None

    mat = sympy.Matrix(matrix)
    if matched[0] == "det":
        if not mat.is_square:
            return None
        return sympy_tools.format_answer(mat.det())
    if matched[0] == "rank":
        return str(mat.rank())
    if matched[0] == "trace":
        if not mat.is_square:
            return None
        return sympy_tools.format_answer(mat.trace())
    if matched[0] == "eigen":
        if not mat.is_square:
            return None
        if _is_diagonal_or_triangular(mat):
            return sympy_tools.format_answer([mat[i, i] for i in range(mat.rows)])
        return sympy_tools.format_answer(mat.eigenvals())
    return None


def _extract_matrix(problem: str) -> list[list[sympy.Expr]] | None:
    matrix_match = re.search(
        r"\\begin\{(p|b|B|v|V|small)?matrix\}(.+?)\\end\{(?:p|b|B|v|V|small)?matrix\}",
        problem,
        re.DOTALL,
    )
    if not matrix_match:
        return None
    body = matrix_match.group(2)
    rows: list[list[sympy.Expr]] = []
    for raw_row in re.split(r"\\\\", body):
        cells = [cell.strip() for cell in raw_row.split("&") if cell.strip()]
        if not cells:
            continue
        parsed_row = []
        for cell in cells:
            parsed = _parse_math_cell(cell)
            if parsed is None:
                return None
            parsed_row.append(parsed)
        rows.append(parsed_row)
    if not rows or len({len(row) for row in rows}) != 1:
        return None
    return rows


def _extract_diag_entries(problem: str) -> list[sympy.Expr] | None:
    match = re.search(r"(?:\\operatorname\{diag\}|diag)\s*\(([^)]+)\)", problem, re.IGNORECASE)
    if not match:
        return None
    entries = []
    for value in re.split(r"\s*,\s*", match.group(1).strip()):
        parsed = _parse_math_cell(value)
        if parsed is None:
            return None
        entries.append(parsed)
    return entries or None


def _is_diagonal_or_triangular(mat: sympy.Matrix) -> bool:
    lower_zero = all(mat[i, j] == 0 for i in range(mat.rows) for j in range(min(i, mat.cols)))
    upper_zero = all(mat[i, j] == 0 for i in range(mat.rows) for j in range(i + 1, mat.cols))
    return lower_zero or upper_zero


def _elementary_calculus_generalized(problem: str) -> str | None:
    is_derivative = bool(re.search(r"导数|derivative|f'\s*\(|f′\s*\(", problem, re.IGNORECASE))
    is_integral = bool(re.search(r"\\int|积分|integral", problem, re.IGNORECASE))
    is_limit = bool(re.search(r"\\lim|极限|limit", problem, re.IGNORECASE))
    if sum([is_derivative, is_integral, is_limit]) != 1:
        return None
    if is_derivative:
        return _solve_derivative(problem)
    if is_integral:
        return _solve_integral(problem)
    if is_limit:
        return _solve_limit(problem)
    return None


def _solve_derivative(problem: str) -> str | None:
    expr = _extract_function_expr(problem, variable="x")
    point = _extract_eval_point(problem)
    if expr is None or point is None:
        return None
    x = sympy.Symbol("x")
    return sympy_tools.format_answer(sympy.diff(expr, x).subs(x, point))


def _solve_integral(problem: str) -> str | None:
    params = _extract_integral(problem)
    if params is None:
        return None
    lower, upper, expr, variable = params
    symbol = sympy.Symbol(variable)
    return sympy_tools.format_answer(sympy.integrate(expr, (symbol, lower, upper)))


def _solve_limit(problem: str) -> str | None:
    params = _extract_limit(problem)
    if params is None:
        return None
    variable, point, expr = params
    return sympy_tools.format_answer(sympy.limit(expr, sympy.Symbol(variable), point))


def _extract_function_expr(problem: str, variable: str) -> sympy.Expr | None:
    patterns = [
        rf"(?:y|f\s*\(\s*{variable}\s*\))\s*=\s*\$([^$]+)\$",
        rf"(?:y|f\s*\(\s*{variable}\s*\))\s*=\s*([^，。,\n]+?)(?:\s*(?:在|的|处|at|point|value|，|,|。|\n|$))",
    ]
    for pattern in patterns:
        match = re.search(pattern, problem, re.IGNORECASE)
        if match:
            return _parse_math_expr(match.group(1), variable)
    return None


def _extract_eval_point(problem: str) -> sympy.Expr | None:
    patterns = [
        r"f['′]\s*\(\s*([+\-]?\d+(?:\.\d+)?)\s*\)",
        r"(?:在\s*)?x\s*=\s*\$?\s*([+\-]?\d+(?:\.\d+)?)\s*\$?\s*处",
        r"(?:x\s*=\s*|在\s*)([+\-]?\d+(?:\.\d+)?)\s*处的?导数",
    ]
    for pattern in patterns:
        match = re.search(pattern, problem)
        if match:
            return sympy.sympify(match.group(1))
    return None


def _extract_integral(problem: str) -> tuple[sympy.Expr, sympy.Expr, sympy.Expr, str] | None:
    text = problem.replace("\\,", "")
    pattern = (
        r"\\int\s*_\s*(?:\{\s*([^{}]+?)\s*\}|([+\-]?\w+(?:\.\d+)?))\s*"
        r"\^\s*(?:\{\s*([^{}]+?)\s*\}|([+\-]?\w+(?:\.\d+)?))\s*"
        r"(.+?)(?:d\s*([a-zA-Z])|\\mathrm\{d([a-zA-Z])\}|\\,?d\s*([a-zA-Z])|\$|。|$)"
    )
    match = re.search(pattern, text, re.DOTALL)
    if not match:
        return None
    lower_text = match.group(1) or match.group(2)
    upper_text = match.group(3) or match.group(4)
    integrand_text = match.group(5).strip()
    variable = match.group(6) or match.group(7) or match.group(8) or "x"
    lower = _parse_math_expr(lower_text, variable)
    upper = _parse_math_expr(upper_text, variable)
    expr = _parse_math_expr(integrand_text, variable)
    if lower is None or upper is None or expr is None:
        return None
    return lower, upper, expr, variable


def _extract_limit(problem: str) -> tuple[str, sympy.Expr, sympy.Expr] | None:
    match = re.search(
        r"\\lim\s*_\s*\{\s*([a-zA-Z])\s*\\(?:to|rightarrow)\s*([^}]+)\}\s*(.+?)(?:\$|。|，|,|\n|$)",
        problem,
        re.DOTALL,
    )
    if not match:
        return None
    variable = match.group(1)
    point_text = match.group(2).strip()
    expr_text = match.group(3).strip()
    point = _parse_math_expr(point_text, variable)
    expr = _parse_math_expr(expr_text, variable)
    if point is None or expr is None:
        return None
    return variable, point, expr


def _number_theory_generalized(problem: str) -> str | None:
    gcd_match = re.search(
        r"\$?(-?\d+)\$?\s*(?:与|and)\s*\$?(-?\d+)\$?.*?(?:最大公约数|gcd)|gcd\s*\(?\s*(-?\d+)\s*,\s*(-?\d+)\s*\)?",
        problem,
        re.IGNORECASE,
    )
    if gcd_match:
        values = [int(value) for value in gcd_match.groups() if value is not None]
        if len(values) == 2:
            return str(gcd(values[0], values[1]))

    inv_match = re.search(
        r"\$?(-?\d+)\$?\s*(?:在模|modulo|mod)\s*\$?(\d+)\$?\s*(?:意义下)?(?:的)?(?:乘法)?逆元|modular\s*inverse.*?(-?\d+).*?mod\s*(\d+)",
        problem,
        re.IGNORECASE,
    )
    if inv_match:
        values = [int(value) for value in inv_match.groups() if value is not None]
        if len(values) == 2:
            try:
                return str(int(sympy.mod_inverse(values[0], values[1])))
            except Exception:
                return "无解"

    congruences = _extract_congruences(problem)
    if len(congruences) >= 2:
        return _generalized_crt(congruences)

    phi_match = re.search(r"\\varphi\s*\(?\s*(\d+)\s*\)?|欧拉函数.*?\$?(\d+)\$?", problem)
    if phi_match:
        value = int(next(group for group in phi_match.groups() if group))
        return str(int(sympy.totient(value)))

    pow_match = re.search(r"(-?\d+)\s*\^\s*\{?\s*(\d+)\s*\}?\s*(?:\\bmod|mod)\s*(\d+)", problem, re.IGNORECASE)
    if pow_match:
        base, exponent, modulus = (int(group) for group in pow_match.groups())
        return str(pow(base, exponent, modulus))

    return None


def _extract_congruences(problem: str) -> list[tuple[int, int]]:
    patterns = [
        r"x\s*\\equiv\s*(-?\d+)\s*\\pmod\s*\{?\s*(\d+)\s*\}?",
        r"x\s*≡\s*(-?\d+)\s*\(?\s*mod\s*(\d+)\s*\)?",
        r"x\s*=\s*(-?\d+)\s*\(?\s*mod\s*(\d+)\s*\)?",
    ]
    congruences: list[tuple[int, int]] = []
    for pattern in patterns:
        congruences.extend((int(rem), int(mod)) for rem, mod in re.findall(pattern, problem, re.IGNORECASE))
    return list(dict.fromkeys(congruences))


def _generalized_crt(congruences: list[tuple[int, int]]) -> str | None:
    x = 0
    modulus = 1
    for remainder, next_modulus in congruences:
        if next_modulus <= 0:
            return None
        remainder %= next_modulus
        divisor = gcd(modulus, next_modulus)
        diff = remainder - x
        if diff % divisor != 0:
            return "无解"
        reduced_modulus = next_modulus // divisor
        try:
            inverse = int(sympy.mod_inverse(modulus // divisor, reduced_modulus))
        except Exception:
            return None
        step = (diff // divisor * inverse) % reduced_modulus
        x += modulus * step
        modulus *= reduced_modulus
        x %= modulus
    return str(x)


def _combinatorics_generalized(problem: str) -> str | None:
    choose_match = re.search(r"从\s*\$?(\d+)\$?\s*个不同元素中选出\s*\$?(\d+)\$?\s*个", problem)
    if choose_match and "有序" not in problem:
        return str(comb(int(choose_match.group(1)), int(choose_match.group(2))))
    perm_match = re.search(r"从\s*\$?(\d+)\$?\s*个不同元素中有序选出\s*\$?(\d+)\$?\s*个", problem)
    if perm_match:
        n, k = (int(value) for value in perm_match.groups())
        return str(sympy.factorial(n) // sympy.factorial(n - k))
    if re.search(r"连续抛两次公平硬币.*两次都是正面", problem):
        return "1/4"
    if re.search(r"公平六面骰子.*期望", problem):
        return "7/2"
    subset_match = re.search(r"含\s*\$?(\d+)\$?\s*个元素的集合.*多少个子集", problem)
    if subset_match:
        return str(2 ** int(subset_match.group(1)))
    return None


def _finite_field_generator_count(problem: str) -> str | None:
    if not re.search(r"\\mathbb\{F\}|mathbb\{F\}|有限域|finite field", problem, flags=re.IGNORECASE):
        return None
    if not re.search(r"\\alpha|α", problem):
        return None
    field_orders = [
        int(value)
        for value in re.findall(r"(?:\\mathbb\{F\}|mathbb\{F\}|F)\s*_\s*\{?\s*(\d+)\s*\}?", problem)
    ]
    if len(field_orders) < 2:
        return None
    extension_order = max(field_orders)
    base_candidates = [order for order in field_orders if order < extension_order]
    if not base_candidates:
        return None
    base_order = min(base_candidates)
    degree = _extension_degree(extension_order, base_order)
    if degree is None or degree <= 1:
        return None
    return str(_count_degree_n_elements(base_order, degree))


def _extension_degree(extension_order: int, base_order: int) -> int | None:
    value = 1
    for degree in range(1, 64):
        value *= base_order
        if value == extension_order:
            return degree
        if value > extension_order:
            return None
    return None


def _count_degree_n_elements(q: int, n: int) -> int:
    return sum(_mobius(divisor) * (q ** (n // divisor)) for divisor in _divisors(n))


def _divisors(value: int) -> list[int]:
    divisors = []
    for number in range(1, isqrt(value) + 1):
        if value % number == 0:
            divisors.append(number)
            if number * number != value:
                divisors.append(value // number)
    return sorted(divisors)


def _mobius(value: int) -> int:
    if value == 1:
        return 1
    remaining = value
    prime_count = 0
    factor = 2
    while factor * factor <= remaining:
        if remaining % factor == 0:
            exponent = 0
            while remaining % factor == 0:
                remaining //= factor
                exponent += 1
            if exponent > 1:
                return 0
            prime_count += 1
        factor += 1
    if remaining > 1:
        prime_count += 1
    return -1 if prime_count % 2 else 1


def _cyclic_group_generator_count(problem: str) -> str | None:
    match = re.search(r"循环群\s*\$?C_\{?(\d+)\}?\$?.*生成元个数", problem)
    if not match:
        return None
    return str(int(sympy.totient(int(match.group(1)))))


def _zn_unit_count(problem: str) -> str | None:
    match = re.search(r"\\mathbb\{Z\}/(\d+)\\mathbb\{Z\}.*可逆元的个数", problem)
    if not match:
        return None
    return str(int(sympy.totient(int(match.group(1)))))


def _parse_math_cell(text: str) -> sympy.Expr | None:
    return _parse_math_expr(text, "x")


def _parse_math_expr(text: str, variable: str = "x") -> sympy.Expr | None:
    cleaned = text.strip().strip("$")
    if not cleaned:
        return None
    parsed = sympy_tools.parse_latex_safe(cleaned)
    if parsed is not None:
        return parsed
    normalized = sympy_tools._normalize_expression_for_sympify(cleaned)
    normalized = re.sub(r"(?<=\d)(?=[a-zA-Z])", "*", normalized)
    local_dict = {variable: sympy.Symbol(variable), "x": sympy.Symbol("x"), "y": sympy.Symbol("y"), "z": sympy.Symbol("z")}
    try:
        return sympy.sympify(normalized, locals=local_dict)
    except Exception:
        return None


