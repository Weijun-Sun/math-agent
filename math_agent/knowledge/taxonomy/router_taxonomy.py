from __future__ import annotations

from dataclasses import dataclass
import re




# 1. 有哪些数学大类
# 2. 每个大类有哪些关键词
# 3. 每个大类适合什么解题方法
# 4. 每个大类优先用什么工具/规则
# 5. 有哪些数学子领域
# 6. 每个子领域属于哪个大类
# 7. 每个子领域适合什么 solver
# 8. 每个子领域答案大概是什么格式

# 比如它知道：
# 题目里出现“留数、极点、Laurent”
# => 可能是复分析
# => 子领域可能是复变积分与留数
# => 优先用 simple_residue 规则
# => 答案格式可能是 number_or_expression


#核心作用：对输入的数学题做一个大致分类，然后决定后面该怎么解。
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


@dataclass(frozen=True)
class SubfieldSpec:
    subfield: str
    subject: str
    labels: tuple[str, ...]
    patterns: tuple[str, ...]
    methods: tuple[str, ...]
    tools: tuple[str, ...] = ()
    fallback: tuple[str, ...] = ("direct_reasoning", "case_split")
    rule_priority: tuple[str, ...] = ()
    verifier_profile: str = "llm_judge"
    answer_format: str = "auto"



#数学大类和数学子领域是分开定义的，但它们通过 subject 字段关联起来。
#SUBJECT_SPECS，负责定义数学大类。
#SUBFIELD_SPECS，负责定义数学子领域。


#目前的话，这里写的就是一些数学大类和子领域的定义，后续可以根据需要继续扩展。
SUBFIELD_SPECS: tuple[SubfieldSpec, ...] = (
    SubfieldSpec(
        subfield="finite_field_extensions",
        subject="abstract_algebra",
        labels=("有限域与域扩张", "finite field", "field extension"),
        patterns=(r"有限域|\\mathbb\{F\}|F_\{?\d+\}?|子域|扩张次数|primitive element|field extension",),
        methods=("finite_field_degree_count", "Mobius inversion", "subfield_lattice"),
        fallback=("definition_check", "order_counting"),
        rule_priority=("finite_field_generator_count",),
        verifier_profile="integer_count",
        answer_format="integer",
    ),
    SubfieldSpec(
        subfield="group_homomorphism_cosets",
        subject="abstract_algebra",
        labels=("群论与同态/陪集", "group theory", "cosets"),
        patterns=(r"群|同态|正规子群|陪集|商群|group|homomorphism|coset|normal subgroup|quotient group",),
        methods=("Lagrange theorem", "kernel_image", "coset_counting"),
        fallback=("definition_check", "small_group_table"),
        rule_priority=("cyclic_group_generator_count", "group_order_count"),
        verifier_profile="algebraic_structure",
        answer_format="auto",
    ),
    SubfieldSpec(
        subfield="ring_ideal_quotient",
        subject="abstract_algebra",
        labels=("环论与理想/商环", "ring theory", "ideal quotient"),
        patterns=(r"环|理想|商环|主理想|极大理想|ring|ideal|quotient ring|maximal ideal",),
        methods=("ideal_membership", "quotient_ring", "unit_count"),
        fallback=("definition_check", "finite_ring_enumeration"),
        rule_priority=("zn_unit_count", "quotient_ring_units"),
        verifier_profile="algebraic_structure",
        answer_format="auto",
    ),
    SubfieldSpec(
        subfield="polynomial_factorization",
        subject="abstract_algebra",
        labels=("多项式与因式分解", "polynomial factorization"),
        patterns=(r"多项式|因式分解|不可约|根|余式|polynomial|factor|irreducible|remainder theorem",),
        methods=("factorization", "root_test", "polynomial_division"),
        tools=("sympy_polynomial",),
        fallback=("rational_root_test", "coefficient_comparison"),
        rule_priority=("polynomial_factorization",),
        verifier_profile="symbolic_identity",
        answer_format="expression",
    ),
    SubfieldSpec(
        subfield="linear_system_elimination",
        subject="linear_algebra",
        labels=("线性方程组与消元", "linear systems", "elimination"),
        patterns=(r"线性方程组|增广矩阵|高斯消元|解空间|linear system|augmented matrix|Gaussian elimination",),
        methods=("row_reduction", "rref", "rank_nullity"),
        tools=("sympy_matrix",),
        fallback=("substitution", "rank_check"),
        rule_priority=("linear_system_rref", "linear_algebra_symbolic"),
        verifier_profile="substitution_check",
        answer_format="vector_or_set",
    ),
    SubfieldSpec(
        subfield="determinant_matrix_ops",
        subject="linear_algebra",
        labels=("行列式与矩阵运算", "determinant", "matrix operations"),
        patterns=(r"矩阵.*(?:行列式|迹|秩|逆矩阵)|行列式|迹|秩|逆矩阵|matrix.*(?:determinant|trace|rank|inverse)|determinant|trace|rank|inverse",),
        methods=("determinant", "rank", "trace", "inverse", "matrix_power"),
        tools=("sympy_matrix",),
        fallback=("row_reduction", "cofactor_expansion"),
        rule_priority=("linear_algebra_symbolic", "matrix_operations"),
        verifier_profile="symbolic_matrix",
        answer_format="matrix_or_number",
    ),
    SubfieldSpec(
        subfield="eigen_diagonalization",
        subject="linear_algebra",
        labels=("特征值/特征向量/对角化", "eigenvalues", "diagonalization"),
        patterns=(r"特征值|特征向量|对角化|特征多项式|eigenvalue|eigenvector|diagonal",),
        methods=("characteristic_polynomial", "eigenbasis", "diagonalization_check"),
        tools=("sympy_matrix",),
        fallback=("triangular_matrix", "trace_det_constraints"),
        rule_priority=("linear_algebra_symbolic", "eigen_diagonalization"),
        verifier_profile="symbolic_matrix",
        answer_format="list_or_matrix",
    ),
    SubfieldSpec(
        subfield="quadratic_forms_definiteness",
        subject="linear_algebra",
        labels=("二次型与正定性", "quadratic forms", "definiteness"),
        patterns=(r"二次型|正定|负定|半正定|合同|quadratic form|positive definite|semidefinite",),
        methods=("symmetric_matrix", "principal_minors", "eigenvalue_signs"),
        tools=("sympy_matrix",),
        fallback=("complete_square", "Sylvester_criterion"),
        rule_priority=("quadratic_form_definiteness", "linear_algebra_symbolic"),
        verifier_profile="symbolic_matrix",
        answer_format="classification",
    ),
    SubfieldSpec(
        subfield="limits_continuity",
        subject="calculus",
        labels=("极限与连续", "limits", "continuity"),
        patterns=(r"极限|连续|间断|\\lim|limit|continuity|continuous|discontinuity",),
        methods=("limit", "one_sided_limit", "continuity_check"),
        tools=("sympy_calculus",),
        fallback=("Taylor", "squeeze_theorem", "numeric_check"),
        rule_priority=("elementary_calculus", "limit_continuity"),
        verifier_profile="symbolic_numeric",
        answer_format="number_or_classification",
    ),
    SubfieldSpec(
        subfield="derivatives_extrema",
        subject="calculus",
        labels=("导数与单调/极值", "derivatives", "extrema"),
        patterns=(r"导数|单调|极值|最大值|最小值|derivative|monotonic|extremum|max|min",),
        methods=("differentiate", "critical_points", "monotonicity_table"),
        tools=("sympy_calculus", "partial_derivative", "critical_points", "hessian_matrix", "hessian_determinant"),
        fallback=("sign_chart", "second_derivative"),
        rule_priority=("elementary_calculus", "derivative_extrema"),
        verifier_profile="symbolic_numeric",
        answer_format="number_or_interval",
    ),
    SubfieldSpec(
        subfield="integrals_methods",
        subject="calculus",
        labels=("积分与换元/分部", "integrals", "substitution", "integration by parts"),
        patterns=(r"积分|换元|分部|\\int|integral|substitution|integration by parts",),
        methods=("definite_integral", "substitution", "integration_by_parts"),
        tools=("sympy_calculus",),
        fallback=("symmetry", "differentiate_under_integral"),
        rule_priority=("elementary_calculus", "integral_methods"),
        verifier_profile="symbolic_numeric",
        answer_format="number_or_expression",
    ),
    SubfieldSpec(
        subfield="series_convergence",
        subject="calculus",
        labels=("级数与收敛性", "series convergence"),
        patterns=(r"级数|收敛|发散|幂级数|series|converge|diverge|power series",),
        methods=("ratio_test", "comparison_test", "Taylor_series"),
        tools=("sympy_calculus",),
        fallback=("integral_test", "root_test"),
        rule_priority=("series_convergence", "elementary_calculus"),
        verifier_profile="symbolic_numeric",
        answer_format="classification_or_value",
    ),
    SubfieldSpec(
        subfield="complex_numbers_algebra",
        subject="complex_analysis",
        labels=("复数代数运算", "complex numbers"),
        patterns=(r"复数|模长|辐角|arg\s*\(|共轭|complex number|modulus|argument|conjugate",),
        methods=("rectangular_form", "polar_form", "root_of_unity"),
        tools=("sympy_complex",),
        fallback=("real_imag_split", "polar_geometry"),
        rule_priority=("complex_number_algebra",),
        verifier_profile="symbolic_numeric",
        answer_format="complex_or_number",
    ),
    SubfieldSpec(
        subfield="complex_integral_residue",
        subject="complex_analysis",
        labels=("复变积分与留数", "complex integral", "residue"),
        patterns=(r"留数|极点|围道|Laurent|Cauchy|复积分|residue|pole|contour|complex integral",),
        methods=("residue", "Laurent expansion", "Cauchy integral formula"),
        tools=("sympy_residue",),
        fallback=("series_expansion", "direct_residue_formula"),
        rule_priority=("simple_residue", "higher_order_residue"),
        verifier_profile="symbolic_numeric",
        answer_format="number_or_expression",
    ),
    SubfieldSpec(
        subfield="divisibility_congruence",
        subject="number_theory",
        labels=("同余与整除", "divisibility", "congruence"),
        patterns=(r"同余|整除|最大公约数|gcd|divisible|divisibility|congruence",),
        methods=("gcd", "Euclidean algorithm", "modular_reduction"),
        tools=("sympy_number_theory",),
        fallback=("case_split_modulo", "bruteforce_small"),
        rule_priority=("number_theory_arithmetic", "divisibility_congruence"),
        verifier_profile="integer_modular",
        answer_format="integer_or_boolean",
    ),
    SubfieldSpec(
        subfield="crt_inverse_order",
        subject="number_theory",
        labels=("CRT/逆元/阶", "CRT", "mod inverse", "order"),
        patterns=(r"中国剩余|CRT|乘法逆元|逆元|阶|primitive root|Chinese remainder|modular inverse|order",),
        methods=("generalized_CRT", "mod_inverse", "multiplicative_order"),
        tools=("sympy_number_theory",),
        fallback=("Euclidean algorithm", "bruteforce_small"),
        rule_priority=("number_theory_arithmetic", "crt_inverse_order"),
        verifier_profile="integer_modular",
        answer_format="integer_or_no_solution",
    ),
    SubfieldSpec(
        subfield="combinatorial_counting",
        subject="combinatorics",
        labels=("计数组合", "combinatorial counting"),
        patterns=(r"排列|组合|容斥|计数|选法|子集|permutation|combination|inclusion.exclusion|counting|subset",),
        methods=("combination", "permutation", "inclusion_exclusion", "generating_function"),
        tools=("sympy_combinatorics",),
        fallback=("casework", "recurrence"),
        rule_priority=("combinatorics_counting",),
        verifier_profile="integer_count",
        answer_format="integer",
    ),
    SubfieldSpec(
        subfield="probability_expectation",
        subject="probability_statistics",
        labels=("概率与期望", "probability", "expectation"),
        patterns=(r"概率|期望|随机变量|条件概率|公平硬币|公平骰子|正面|probability|expectation|random variable|conditional probability",),
        methods=("sample_space", "linearity_of_expectation", "conditional_probability"),
        tools=("sympy_combinatorics",),
        fallback=("tree_diagram", "law_of_total_probability"),
        rule_priority=("combinatorics_counting", "probability_expectation"),
        verifier_profile="probability_check",
        answer_format="number_or_fraction",
    ),
)



#这个就是数学大类的定义
SUBJECT_SPECS: tuple[SubjectSpec, ...] = (
    SubjectSpec(
        subject="partial_differential_equations",
        labels=("偏微分方程", "PDE", "partial differential equations"),
        patterns=(r"偏微分方程|偏微分|PDE|partial differential|heat equation|wave equation|Laplace equation|热方程|波动方程|拉普拉斯方程",),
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
        patterns=(
            r"运筹|线性规划|单纯形|对偶|网络流|operations research|linear programming|simplex|duality|network flow",
            # Adopted rule route_operations_research_general_002 (supporting cases 221/223):
            # expand keywords so EOQ / scheduling / makespan problems are no longer
            # mis-routed to general.
            r"EOQ|库存|inventory|经济订货|调度|scheduling|makespan",
            # Route fix (probe 222): 整数规划 / integer programming 题面之前被
            # calculus 的 derivatives_extrema 子领域（命中 "max z=..."）经 subfield
            # 回退路径抢走。补充精确组合词，使 OR 在 subject 层面得分 > 0，
            # 直接短路回退，稳定路由到 operations_research。
            r"整数规划|integer programming",
        ),
        methods=("linear_programming", "duality", "simplex", "network_flow"),
        tools=("sympy_matrix",),
        fallback=("duality", "graph_model", "simplex_tableau"),
        rule_priority=("linear_algebra_symbolic",),
        medium_by_default=True,
    ),
    SubjectSpec(
        subject="probability_statistics",
        labels=("概率统计", "probability statistics"),
        patterns=(r"概率|统计|分布|方差|贝叶斯|随机变量|条件概率|statistics|distribution|variance|Bayes|random variable|conditional probability",),
        methods=("distribution", "expectation", "variance", "Bayes", "combinatorial_probability"),
        tools=("sympy_combinatorics",),
        fallback=("distribution_table", "law_of_total_probability"),
        rule_priority=("combinatorics_counting", "elementary_calculus"),
    ),
    SubjectSpec(
        subject="calculus",
        labels=("微积分", "calculus"),
        patterns=(r"积分|导数|极限|反函数|级数|f['′]\s*\(|derivative|integral|limit|inverse function|series|calculus|勒贝格测度|Lebesgue",),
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
        patterns=(r"泛函分析|巴拿赫|希尔伯特|算子|范数空间|functional analysis|Banach|Hilbert|operator|normed space|Heine-Borel",),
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
        patterns=(r"有限域|\\mathbb\{F\}|子域|扩张次数|生成元|群阶|群|环|域论|field|group|ring|subfield|extension degree",),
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
        patterns=(r"常微分|微分方程|ODE|ordinary differential|initial value|初值问题|摄动|perturbation",),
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
        patterns=(
            r"离散|图论|递推|逻辑|布尔|discrete|graph|recurrence|logic|Boolean",
            # Adopted rule route_discrete_math_general_001 (supporting cases 216/217/218/219):
            # expand keywords so asymptotic / formal-language / automata / tree problems
            # are no longer mis-routed to general.
            r"渐近|asymptotic|大O|正则语言|自动机|automata|DFA|有限自动机|形式语言|树|Cayley|tree",
        ),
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


def subfield_ids() -> list[str]:
    ids = [spec.subfield for spec in SUBFIELD_SPECS]
    from math_agent.knowledge.skills.discrete_math import get_spec

    for subtype in (
        "discrete_logic",
        "discrete_sets_relations",
        "discrete_number_theory",
        "combinatorial_counting",
        "recurrence_generating_functions",
        "graph_basic",
        "trees",
        "matching_flow",
        "coloring_planarity",
        "boolean_lattice",
        "discrete_probability",
    ):
        if get_spec(subtype) is not None and subtype not in ids:
            ids.append(subtype)
    return ids


SUBJECTS = tuple(subject_ids())
SUBFIELDS = tuple(subfield_ids())


def _patterns(spec: SubjectSpec) -> tuple[str, ...]:
    if isinstance(spec.patterns, str):
        return (spec.patterns,)
    return spec.patterns


def _subfield_patterns(spec: SubfieldSpec) -> tuple[str, ...]:
    if isinstance(spec.patterns, str):
        return (spec.patterns,)
    return spec.patterns


def get_subject_spec(subject: str) -> SubjectSpec | None:
    return next((spec for spec in SUBJECT_SPECS if spec.subject == subject), None)


def get_subfield_spec(subfield: str) -> SubfieldSpec | None:
    spec = next((spec for spec in SUBFIELD_SPECS if spec.subfield == subfield), None)
    if spec is not None:
        return spec
    from math_agent.knowledge.skills.discrete_math import get_spec

    return get_spec(subfield)


def subfields_for_subject(subject: str) -> list[SubfieldSpec]:
    specs = [spec for spec in SUBFIELD_SPECS if spec.subject == subject]
    from math_agent.knowledge.skills.discrete_math import (
        DISCRETE_SUBJECTS,
        get_spec,
    )

    if subject in DISCRETE_SUBJECTS:
        specs.extend(
            get_spec(subfield)
            for subfield in subfield_ids()
            if get_spec(subfield) is not None
            and get_spec(subfield).subject == subject
        )
    return specs


def _match_score(pattern: str, text: str) -> int:
    matches = list(re.finditer(pattern, text, flags=re.IGNORECASE))
    if not matches:
        return 0
    matched_text_weight = sum(len(re.sub(r"\W+", "", match.group(0))) for match in matches)
    return len(matches) * 10 + min(matched_text_weight, 40)


def classify_subject(text: str) -> str:
    from math_agent.knowledge.skills.discrete_math import classify, subject_for_subtype

    discrete = classify(text)
    if discrete.subtype != "general":
        return subject_for_subtype(discrete.subtype)
    best_subject = "general"
    best_score = 0
    for spec in SUBJECT_SPECS:
        score = sum(_match_score(pattern, text) for pattern in _patterns(spec))
        if score > best_score:
            best_subject = spec.subject
            best_score = score
    if best_subject == "general":
        inferred = classify_subfield(text)
        subfield_spec = get_subfield_spec(inferred)
        if subfield_spec:
            return subfield_spec.subject
    return best_subject


def classify_subfield(text: str, subject: str | None = None) -> str:
    from math_agent.knowledge.skills.discrete_math import classify, is_discrete_subject

    discrete = classify(text)
    if discrete.subtype != "general" and (subject is None or is_discrete_subject(subject)):
        return discrete.subtype
    if subject == "number_theory" and len(re.findall(r"\\pmod|\\bmod|≡|\\equiv", text)) >= 2:
        return "crt_inverse_order"
    candidates = subfields_for_subject(subject) if subject else list(SUBFIELD_SPECS)
    best_subfield = "general"
    best_score = 0
    for spec in candidates:
        score = sum(_match_score(pattern, text) for pattern in _subfield_patterns(spec))
        if score > best_score:
            best_subfield = spec.subfield
            best_score = score
    return best_subfield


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


def normalize_subfield(value: str, subject: str | None = None) -> str:
    from math_agent.knowledge.skills.discrete_math import get_spec, is_discrete_subject

    discrete_spec = get_spec(value)
    if discrete_spec is not None and (subject is None or is_discrete_subject(subject)):
        return discrete_spec.subtype
    text = value.lower()
    candidates = subfields_for_subject(subject) if subject else list(SUBFIELD_SPECS)
    for spec in candidates:
        if spec.subfield.lower() in text:
            return spec.subfield
        labels = getattr(spec, "labels", ())
        if any(str(label).lower() in text for label in labels):
            return spec.subfield
        if any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in _subfield_patterns(spec)):
            return spec.subfield
    return "general"


def methods_for_subject(subject: str) -> list[str]:
    spec = get_subject_spec(subject)
    return list(spec.methods) if spec else ["direct_reasoning", "algebraic_simplification"]


def methods_for_subfield(subfield: str) -> list[str]:
    from math_agent.knowledge.skills.discrete_math import get_spec

    discrete_spec = get_spec(subfield)
    if discrete_spec is not None:
        return list(discrete_spec.methods)
    spec = get_subfield_spec(subfield)
    return list(spec.methods) if spec else ["direct_reasoning", "algebraic_simplification"]


def tools_for_subject(subject: str) -> list[str]:
    spec = get_subject_spec(subject)
    return list(spec.tools) if spec else []


def tools_for_subfield(subfield: str) -> list[str]:
    from math_agent.knowledge.skills.discrete_math import get_spec

    discrete_spec = get_spec(subfield)
    if discrete_spec is not None:
        return list(discrete_spec.tools)
    spec = get_subfield_spec(subfield)
    return list(spec.tools) if spec else []


def fallback_methods(subject: str) -> list[str]:
    spec = get_subject_spec(subject)
    return list(spec.fallback) if spec else ["direct_reasoning", "case_split"]


def fallback_methods_for_subfield(subfield: str) -> list[str]:
    from math_agent.knowledge.skills.discrete_math import get_spec

    discrete_spec = get_spec(subfield)
    if discrete_spec is not None:
        return list(discrete_spec.fallback)
    spec = get_subfield_spec(subfield)
    return list(spec.fallback) if spec else ["direct_reasoning", "case_split"]


def rule_priority_for_subject(subject: str) -> list[str]:
    spec = get_subject_spec(subject)
    return list(spec.rule_priority) if spec else []


def rule_priority_for_subfield(subfield: str) -> list[str]:
    from math_agent.knowledge.skills.discrete_math import get_spec

    discrete_spec = get_spec(subfield)
    if discrete_spec is not None:
        return list(discrete_spec.rule_priority)
    spec = get_subfield_spec(subfield)
    return list(spec.rule_priority) if spec else []


def is_medium_by_default(subject: str) -> bool:
    spec = get_subject_spec(subject)
    return bool(spec and spec.medium_by_default)


def subfield_specs_as_rows() -> list[dict[str, object]]:
    return [
        {
            "subfield": spec.subfield,
            "subject": spec.subject,
            "labels": list(spec.labels),
            "patterns": list(spec.patterns),
            "methods": list(spec.methods),
            "tools": list(spec.tools),
            "fallback": list(spec.fallback),
            "rule_priority": list(spec.rule_priority),
            "verifier_profile": spec.verifier_profile,
            "answer_format": spec.answer_format,
        }
        for spec in SUBFIELD_SPECS
    ]
