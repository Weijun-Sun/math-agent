from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class SubjectSpec:
    subject: str
    labels: tuple[str, ...]
    patterns: tuple[str, ...]
    methods: tuple[str, ...]
    tools: tuple[str, ...] = ()
    fallback: tuple[str, ...] = ("direct_reasoning", "case_split")
    rule_priority: tuple[str, ...] = ()
    medium_by_default: bool = False


SUBJECT_SPECS: tuple[SubjectSpec, ...] = (
    SubjectSpec(
        subject="partial_differential_equations",
        labels=("偏微分方程", "PDE", "partial differential equations"),
        patterns=(r"偏微分|PDE|partial differential|heat equation|wave equation|Laplace equation|热方程|波动方程|拉普拉斯方程",),
        methods=("separation_of_variables", "characteristics", "Fourier_series", "boundary_conditions"),
        tools=("sympy_calculus",),
        fallback=("separation_of_variables", "characteristics", "boundary_condition_check"),
        rule_priority=("elementary_calculus",),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="complex_analysis",
        labels=("复分析", "complex analysis"),
        patterns=(r"留数|residue|pole|极点|Laurent|解析|围道|contour|Cauchy|complex",),
        methods=("residue", "Laurent expansion", "contour integral"),
        tools=("sympy_residue",),
        fallback=("Laurent expansion", "direct_residue_formula"),
        rule_priority=("simple_residue", "elementary_calculus"),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="topology",
        labels=("拓扑学", "topology"),
        patterns=(r"拓扑|紧致|连通|开集|闭集|同胚|compact|connected|topology|homeomorphism|open set|closed set",),
        methods=("definition_check", "compactness", "connectedness", "continuity"),
        fallback=("definition_check", "counterexample_search"),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="operations_research",
        labels=("运筹学", "operations research"),
        patterns=(r"运筹|线性规划|单纯形|对偶|网络流|operations research|linear programming|simplex|duality|network flow",),
        methods=("linear_programming", "duality", "simplex", "network_flow"),
        tools=("sympy_matrix",),
        fallback=("duality", "graph_model", "simplex_tableau"),
        rule_priority=("linear_algebra_symbolic",),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="probability_statistics",
        labels=("概率统计", "probability statistics"),
        patterns=(r"统计|分布|方差|贝叶斯|随机变量|条件概率|statistics|distribution|variance|Bayes|random variable|conditional probability",),
        methods=("distribution", "expectation", "variance", "Bayes", "combinatorial_probability"),
        tools=("sympy_combinatorics",),
        fallback=("distribution_table", "law_of_total_probability"),
        rule_priority=("combinatorics_counting", "elementary_calculus"),
    ),
    SubjectSpec(
        subject="calculus",
        labels=("微积分", "calculus"),
        patterns=(r"积分|导数|极限|反函数|级数|f['′]\s*\(|derivative|integral|limit|inverse function|series|calculus",),
        methods=("derivative", "definite_integral", "limit", "series", "monotonicity", "Taylor"),
        tools=("sympy_calculus",),
        fallback=("numeric_check", "Taylor"),
        rule_priority=("elementary_calculus", "inverse_integral_derivative"),
    ),
    SubjectSpec(
        subject="real_analysis",
        labels=("实分析", "real analysis"),
        patterns=(r"实分析|一致收敛|数列|级数|连续性|real analysis|uniform convergence|sequence|series|continuity",),
        methods=("epsilon_delta", "sequence_limit", "continuity", "uniform_convergence"),
        tools=("sympy_calculus",),
        fallback=("epsilon_delta", "counterexample_search"),
        rule_priority=("elementary_calculus",),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="linear_algebra",
        labels=("线性代数", "linear algebra"),
        patterns=(r"矩阵|行列式|特征值|特征向量|秩|迹|matrix|determinant|eigenvalue|eigenvector|rank|trace",),
        methods=("determinant", "rank", "trace", "eigenvalue", "row reduction"),
        tools=("sympy_matrix",),
        fallback=("row_reduction",),
        rule_priority=("linear_algebra_symbolic",),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="functional_analysis",
        labels=("泛函分析", "functional analysis"),
        patterns=(r"泛函分析|巴拿赫|希尔伯特|算子|范数空间|functional analysis|Banach|Hilbert|operator|normed space",),
        methods=("normed_space", "operator", "inner_product", "fixed_point"),
        tools=("sympy_matrix",),
        fallback=("operator_norm", "definition_check"),
        rule_priority=("linear_algebra_symbolic",),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="number_theory",
        labels=("数论", "number theory"),
        patterns=(r"同余|整除|在模|\\pmod|\\bmod|模\s*\$?\d+|gcd|最大公约数|乘法逆元|欧拉函数|CRT|congruence|divisibility|number theory",),
        methods=("gcd", "mod_inverse", "CRT", "Euler_phi", "modular_power"),
        tools=("sympy_number_theory",),
        fallback=("case_split", "bruteforce_small"),
        rule_priority=("number_theory_arithmetic",),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="abstract_algebra",
        labels=("抽象代数", "有限域", "abstract algebra"),
        patterns=(r"有限域|\\mathbb\{F\}|子域|扩张次数|生成元|群阶|群|环|域|field|group|ring|subfield|extension degree",),
        methods=("finite_field", "extension_degree", "cyclic_group", "unit_group"),
        fallback=("definition_check", "order_counting"),
        rule_priority=("finite_field_generator_count", "cyclic_group_generator_count", "zn_unit_count"),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="combinatorics",
        labels=("组合数学", "combinatorics"),
        patterns=(r"排列|组合|容斥|递推|计数|选法|有序选出|不同元素|子集|硬币|骰子|期望|permutation|combination|inclusion.exclusion|recurrence|counting|combinatorics",),
        methods=("combination", "permutation", "inclusion_exclusion", "recurrence"),
        tools=("sympy_combinatorics",),
        fallback=("generating_function", "recurrence_unroll"),
        rule_priority=("combinatorics_counting",),
    ),
    SubjectSpec(
        subject="geometry",
        labels=("几何", "geometry"),
        patterns=(r"几何|三角形|圆|角|面积|geometry|triangle|circle|angle|area",),
        methods=("coordinate", "vector", "angle_chasing", "power_of_point"),
        tools=("coordinate_checker",),
        fallback=("coordinate", "vector"),
        rule_priority=("linear_algebra_symbolic",),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="differential_geometry",
        labels=("微分几何", "differential geometry"),
        patterns=(r"微分几何|曲率|测地线|流形|度量张量|differential geometry|curvature|geodesic|manifold|metric tensor",),
        methods=("curvature", "geodesic", "metric_tensor", "local_coordinates"),
        fallback=("local_coordinates", "definition_check"),
        rule_priority=("elementary_calculus", "linear_algebra_symbolic"),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="ordinary_differential_equations",
        labels=("常微分方程", "ODE"),
        patterns=(r"常微分|微分方程|ODE|ordinary differential|initial value|初值问题",),
        methods=("separation", "linear_ode", "characteristic_equation", "initial_value"),
        tools=("sympy_calculus",),
        fallback=("integrating_factor", "characteristic_equation"),
        rule_priority=("elementary_calculus",),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="optimization",
        labels=("最优化", "optimization"),
        patterns=(r"最优化|优化|凸|KKT|梯度|极值|optimization|convex|gradient|extremum",),
        methods=("convexity", "KKT", "gradient", "linear_programming"),
        tools=("sympy_calculus", "sympy_matrix"),
        fallback=("KKT", "convexity_check"),
        rule_priority=("linear_algebra_symbolic", "elementary_calculus"),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="discrete_math",
        labels=("离散数学", "discrete math"),
        patterns=(r"离散|图论|递推|逻辑|布尔|discrete|graph|recurrence|logic|Boolean",),
        methods=("graph", "recurrence", "counting", "logic"),
        fallback=("invariant", "induction"),
        rule_priority=("number_theory_arithmetic", "combinatorics_counting"),
    ),
    SubjectSpec(
        subject="numerical_analysis",
        labels=("数值分析", "numerical analysis"),
        patterns=(r"数值分析|插值|迭代|误差|牛顿法|numerical|interpolation|iteration|error|Newton method",),
        methods=("error_estimate", "iteration", "interpolation", "linear_solver"),
        tools=("sympy_matrix", "sympy_calculus"),
        fallback=("error_bound", "iteration_table"),
        rule_priority=("linear_algebra_symbolic", "elementary_calculus"),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="inequality",
        labels=("不等式", "inequality"),
        patterns=(r"不等式|inequality|Cauchy|Jensen|AM-GM|柯西|均值不等式",),
        methods=("Cauchy-Schwarz", "AM-GM", "Jensen", "uvw", "sos"),
        fallback=("sos", "numeric_search"),
        rule_priority=("elementary_calculus",),
        medium_by_default=True,
    ),
)


def subject_ids() -> list[str]:
    return [spec.subject for spec in SUBJECT_SPECS]


def _patterns(spec: SubjectSpec) -> tuple[str, ...]:
    if isinstance(spec.patterns, str):
        return (spec.patterns,)
    return spec.patterns


def get_subject_spec(subject: str) -> SubjectSpec | None:
    return next((spec for spec in SUBJECT_SPECS if spec.subject == subject), None)


def classify_subject(text: str) -> str:
    for spec in SUBJECT_SPECS:
        if any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in _patterns(spec)):
            return spec.subject
    return "general"


def normalize_problem_type(value: str) -> str:
    text = value.lower()
    for spec in SUBJECT_SPECS:
        if spec.subject.lower() in text:
            return spec.subject
        if any(label.lower() in text for label in spec.labels):
            return spec.subject
        if any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in _patterns(spec)):
            return spec.subject
    return "general"


def methods_for_subject(subject: str) -> list[str]:
    spec = get_subject_spec(subject)
    return list(spec.methods) if spec else ["direct_reasoning", "algebraic_simplification"]


def tools_for_subject(subject: str) -> list[str]:
    spec = get_subject_spec(subject)
    return list(spec.tools) if spec else []


def fallback_methods(subject: str) -> list[str]:
    spec = get_subject_spec(subject)
    return list(spec.fallback) if spec else ["direct_reasoning", "case_split"]


def rule_priority_for_subject(subject: str) -> list[str]:
    spec = get_subject_spec(subject)
    return list(spec.rule_priority) if spec else []


def is_medium_by_default(subject: str) -> bool:
    spec = get_subject_spec(subject)
    return bool(spec and spec.medium_by_default)
