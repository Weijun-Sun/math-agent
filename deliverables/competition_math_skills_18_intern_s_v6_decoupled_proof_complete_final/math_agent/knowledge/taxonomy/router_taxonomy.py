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
        subfield="olympiad_euclidean_geometry",
        subject="geometry",
        labels=("奥赛欧氏几何", "Euclidean olympiad geometry"),
        patterns=(r"外接圆|外心|垂心|切线|相切|幂定理|根轴|circumcircle|circumcentre|circumcenter|orthocentre|orthocenter|tangent|power of a point|radical axis",),
        methods=("angle_chasing", "power_of_point", "radical_axis", "coordinate_or_vector_check"),
        tools=("coordinate_checker",),
        fallback=("directed_angles", "complex_or_coordinate_geometry"),
        rule_priority=("linear_algebra_symbolic",),
        verifier_profile="olympiad_proof_dag",
        answer_format="proof",
    ),
    SubfieldSpec(
        subfield="olympiad_game_strategy",
        subject="general",
        labels=("奥赛博弈与策略", "olympiad game strategy"),
        patterns=(r"双人博弈|获胜策略|必胜策略|轮流选择|two-player game|winning strategy|players? take turns?|on the .*turn",),
        methods=("state_invariant", "strategy_stealing_or_pairing", "threshold_analysis", "adversarial_response"),
        fallback=("potential_function", "extremal_counterstrategy"),
        verifier_profile="olympiad_proof_dag",
        answer_format="classification_and_proof",
    ),
    SubfieldSpec(
        subfield="stochastic_processes",
        subject="probability_statistics",
        labels=("随机过程", "stochastic processes", "martingales"),
        patterns=(r"Poisson(?:过程| process)|泊松过程|Markov(?:链| chain)|马尔可夫链|连续时间Markov|平稳过程|宽平稳|stationary process|wide.?sense stationary|更新过程|renewal process|随机游走|random walk|吸收状态|absorbing state|independent increment|covariance function|power spectral|Brown(?:ian)?(?: motion)?|布朗运动|Wiener|It[oô](?:公式| formula)?|随机微分方程|SDE|鞅|martingale|停时|stopping time|分支过程|branching process|功率谱密度",),
        methods=("identify_process_family", "condition_on_first_event", "transition_analysis", "martingale_reasoning"),
        tools=("poisson_pmf", "solve_linear_system_matrix"),
        fallback=("condition_on_first_event", "definition_check"),
        rule_priority=("stochastic_process_reasoning",),
        verifier_profile="stochastic_structure",
        answer_format="derivation_or_proof",
    ),
    SubfieldSpec(
        subfield="discrete_logic_proof",
        subject="discrete_math",
        labels=("命题逻辑与证明方法", "逻辑与证明", "logic and proof"),
        patterns=(r"命题逻辑|谓词逻辑|命题公式|真命题|真值表|重言式|永真式|永假式|矛盾式|范式|可满足|量词|对每个.*存在|否定.*命题|数学归纳|反证法|必要条件|充分条件|\\forall|\\exists|\\neg|\\land|\\lor|\\to|tautolog|truth table|normal form|satisfiab|quantifier|for every.*there exists|negate the statement|induction|contradiction|logical equival|proposition",),
        methods=("formalize_quantifiers", "truth_table", "direct_or_contrapositive_proof"),
        tools=("truth_table", "logic_normal_forms"),
        fallback=("counterexample_search", "structural_induction"),
        rule_priority=("discrete_mathematics_reasoning",),
        verifier_profile="logical_equivalence",
        answer_format="boolean_or_proof",
    ),
    SubfieldSpec(
        subfield="discrete_sets_relations_functions",
        subject="discrete_math",
        labels=("集合、关系与函数", "集合关系函数", "sets relations functions"),
        patterns=(r"幂集|集合运算|集合.*到.*集合.*函数|二元关系|关系.*(?:自反|对称|传递|闭包)|等价类|偏序|Hasse|单射|满射|双射|可数|基数|\\cup|\\cap|\\overline|\\aleph|power set|functions? are there from.*set|binary relation|equivalence class|partial order|injective|surjective|bijective|countable|cardinality",),
        methods=("element_chasing", "relation_matrix", "closure_or_partition"),
        tools=("set_union", "set_intersection", "relation_properties", "relation_closures", "equivalence_classes", "function_properties"),
        fallback=("definition_check", "finite_counterexample"),
        rule_priority=("discrete_mathematics_reasoning",),
        verifier_profile="set_relation_structure",
        answer_format="set_or_classification",
    ),
    SubfieldSpec(
        subfield="discrete_combinatorial_counting",
        subject="discrete_math",
        labels=("组合计数与容斥", "组合计数", "combinatorial counting"),
        patterns=(r"排列|组合|鸽巢|容斥|错排|多重集|圆排列|双计数|选法|多少种|至少多少|\|A[∩\\cap]B\||\|A[∪\\cup]B\||how many|number of ways|intersection size|union size|at least how many|minimum number.*guarantee|must have the same|share the same|arrange|arrangement|committee|lineup|code words|license plates|partitioned into|identical boxes|identical round tables|necklace|balanced parentheses|coefficient of|team of|starting lineup|permutation|combination|pigeonhole|inclusion.?exclusion|derangement|multiset|double count",),
        methods=("encode_objects", "sum_product_principle", "inclusion_exclusion", "bijection"),
        tools=("combination_count", "permutation_count", "multiset_combination_count", "inclusion_exclusion_counts"),
        fallback=("casework", "small_enumeration"),
        rule_priority=("discrete_mathematics_reasoning", "combinatorics_counting"),
        verifier_profile="integer_count",
        answer_format="integer",
    ),
    SubfieldSpec(
        subfield="discrete_recurrence_generating_asymptotics",
        subject="discrete_math",
        labels=("递推、生成函数与渐近", "递推与生成函数", "recurrences generating functions asymptotics"),
        patterns=(r"递推|递归式|求和\s*1\+2|特征根|生成函数|渐近|主定理|分治递归|a_?0\s*=.*a_(?:n|t)|Evaluate the sum\s*1\+2|sequence satisfies.*a_n|recurrence|generating function|asymptotic|master theorem|divide.?and.?conquer",),
        methods=("normalize_recurrence", "characteristic_equation", "generating_function", "asymptotic_bounds"),
        tools=("linear_recurrence_term", "fibonacci_number", "recurrence_linear_first_order"),
        fallback=("unroll_recurrence", "induction"),
        rule_priority=("discrete_mathematics_reasoning",),
        verifier_profile="recurrence_replay",
        answer_format="closed_form_or_bound",
    ),
    SubfieldSpec(
        subfield="discrete_graphs_networks",
        subject="discrete_math",
        labels=("图论基础、路径与连通性", "图与网络", "graphs and networks"),
        patterns=(r"图论|无向图|有向图|顶点|边集|路径|圈|连通|二分图|Euler|欧拉|Hamilton|哈密顿|匹配|着色|平面图|完全图|共同朋友|共同陌生人|graph|vertices|vertex|edges?|links?|nodes?|path|cycle|connected|bipartite|matching|coloring|planar|complete graph|mutual friends|mutual strangers|polyhedron|3d.?object",),
        methods=("choose_graph_representation", "degree_invariant", "connectivity_or_coloring"),
        tools=("graph_adjacency", "is_connected", "shortest_path_unweighted", "is_bipartite", "euler_trail", "topological_sort", "chromatic_number_small", "euler_planar_edge_bound"),
        fallback=("small_graph_enumeration", "extremal_bound"),
        rule_priority=("discrete_mathematics_reasoning",),
        verifier_profile="graph_invariants",
        answer_format="classification_or_construction",
    ),
    SubfieldSpec(
        subfield="discrete_trees_spanning_structures",
        subject="discrete_math",
        labels=("树、生成树与离散结构", "树与生成树", "trees and spanning structures"),
        patterns=(r"生成树|最小生成树|根树|二叉树|森林|Pr[uü]fer|Cayley|Huffman|树的遍历|spanning tree|minimum spanning|rooted tree|binary tree|labelled forest|tree traversal",),
        methods=("tree_invariant", "delete_a_leaf", "cut_cycle_property", "tree_encoding"),
        tools=("cayley_tree_count", "minimum_spanning_tree", "graph_adjacency"),
        fallback=("induction_on_vertices", "construct_and_verify"),
        rule_priority=("discrete_mathematics_reasoning",),
        verifier_profile="tree_structure",
        answer_format="tree_or_encoding",
    ),
    SubfieldSpec(
        subfield="discrete_number_theory_crypto",
        subject="discrete_math",
        labels=("初等数论与模算术", "数论与密码", "elementary number theory and cryptography"),
        patterns=(r"正整数|整数.*(?:平方|整除|因子|倍数)|整除|余数|最大公约数|gcd|同余|模逆|中国剩余|欧拉函数|丢番图|RSA|素因数|末位|最后.*位|星期|日历|for an integer|positive integers?|largest integer|smallest positive integer|least nonnegative inverse.*modulo|perfect square|highest power|factor of|multiple of|relatively prime|remainder|\bmod\b|divided by|divides|divisib|congruence|modular inverse|Chinese remainder|totient|Diophantine|prime factor|ISBN|decimal expansion|day of the week|trailing zeros|last\s+\d*\s*digits?|digit.*preced(?:es|ing).*zeros",),
        methods=("Euclidean_algorithm", "Bezout", "modular_reduction", "generalized_CRT"),
        tools=("gcd_lcm", "prime_factorization", "modular_inverse", "solve_linear_congruence", "modular_power", "euler_totient", "chinese_remainder", "solve_linear_diophantine"),
        fallback=("case_split_modulo", "bruteforce_small"),
        rule_priority=("discrete_mathematics_reasoning", "number_theory_arithmetic"),
        verifier_profile="integer_modular",
        answer_format="integer_or_parameterization",
    ),
    SubfieldSpec(
        subfield="discrete_boolean_lattices",
        subject="discrete_math",
        labels=("偏序、格与布尔代数", "格与布尔代数", "lattices and Boolean algebra"),
        patterns=(r"格论|上确界|下确界|上界|下界|meet|join|补元|分配格|布尔代数|开关函数|lattice|Boolean algebra|complemented lattice",),
        methods=("Hasse_diagram", "meet_join", "Boolean_identity"),
        tools=("relation_properties", "logic_normal_forms"),
        fallback=("finite_enumeration", "definition_check"),
        rule_priority=("discrete_mathematics_reasoning",),
        verifier_profile="lattice_structure",
        answer_format="classification_or_table",
    ),
    SubfieldSpec(
        subfield="discrete_algebraic_structures",
        subject="discrete_math",
        labels=("初等代数系统", "代数结构与运算表", "elementary algebraic structures"),
        patterns=(r"代数系统|整环和域|运算表|运算定义|二元运算|封闭性|结合律|可结合|单位元|逆元|半群|幺半群|交换群|Z_?\d+.*addition modulo|整数模.*环|ring of integers modulo|operation table|binary operation|associative|semigroup|monoid|identity element|inverse element",),
        methods=("check_axioms", "operation_table_witness", "finite_structure_classification"),
        tools=("check_operation_table",),
        fallback=("definition_check", "counterexample_triple"),
        rule_priority=("discrete_mathematics_reasoning",),
        verifier_profile="algebraic_structure",
        answer_format="classification_with_witness",
    ),
    SubfieldSpec(
        subfield="discrete_automata_computation",
        subject="discrete_math",
        labels=("算法、自动机与计算模型", "自动机与形式语言", "automata and computation"),
        patterns=(r"DFA|NFA|有限自动机|正则语言|形式语言|文法|泵引理|状态最小化|图灵机|automata|finite automaton|regular language|grammar|pumping lemma|Turing machine",),
        methods=("simulate_transitions", "subset_construction", "partition_refinement", "language_invariant"),
        tools=("dfa_accepts", "dfa_reachable_states", "minimize_dfa", "topological_sort"),
        fallback=("distinguishing_suffix", "closure_property"),
        rule_priority=("discrete_mathematics_reasoning",),
        verifier_profile="automaton_structure",
        answer_format="state_trace_or_automaton",
    ),
    SubfieldSpec(
        subfield="discrete_probability",
        subject="discrete_math",
        labels=("离散概率", "有限概率", "finite discrete probability"),
        patterns=(r"有限样本空间|组合概率|公平硬币|公平骰子|条件概率|全概率|Bayes|离散随机变量|指示变量|finite sample space|coin toss|dice|conditional probability|discrete random variable|indicator variable",),
        methods=("count_sample_space", "condition_on_partition", "indicator_variables"),
        tools=("probability_fraction", "exact_discrete_expectation", "combination_count"),
        fallback=("complement_event", "law_of_total_probability"),
        rule_priority=("discrete_mathematics_reasoning",),
        verifier_profile="probability_check",
        answer_format="exact_fraction",
    ),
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
    return [spec.subfield for spec in SUBFIELD_SPECS]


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
    return next((spec for spec in SUBFIELD_SPECS if spec.subfield == subfield), None)


def subfields_for_subject(subject: str) -> list[SubfieldSpec]:
    return [spec for spec in SUBFIELD_SPECS if spec.subject == subject]


def _match_score(pattern: str, text: str) -> int:
    matches = list(re.finditer(pattern, text, flags=re.IGNORECASE))
    if not matches:
        return 0
    matched_text_weight = sum(len(re.sub(r"\W+", "", match.group(0))) for match in matches)
    return len(matches) * 10 + min(matched_text_weight, 40)


def _olympiad_route_hint(text: str) -> tuple[str, str]:
    """Return a high-precision route for characteristic olympiad structures.

    These rules intentionally require multiple structural signals.  Generic
    words such as ``minimum``, ``function`` or ``circle`` are insufficient on
    their own and must not steal ordinary course problems.
    """

    value = str(text or "")
    if (
        re.search(
            r"外接圆|circumcircle|circumcentre|circumcenter|cercle circonscrit|circunfer[eê]ncia circunscrit[ao]|Umkreis",
            value,
            flags=re.IGNORECASE,
        )
        and re.search(
            r"垂心|orthocentre|orthocenter|切线|相切|tangent|orthocentre|ortocentro|H[oö]henschnittpunkt|Tangente",
            value,
            flags=re.IGNORECASE,
        )
    ):
        return "geometry", "olympiad_euclidean_geometry"
    if (
        re.search(
            r"双人博弈|two-player game|players? take turns?|轮流选择|jeu [àa] deux joueurs|juego de dos jugadores|jogo de dois jogadores|Zwei.?Personen.?Spiel|abwechselnd|alternadamente",
            value,
            flags=re.IGNORECASE,
        )
        and re.search(
            r"获胜策略|必胜策略|winning strategy|strat[eé]gie gagnante|estrategia ganadora|estrat[eé]gia vencedora|Gewinnstrategie",
            value,
            flags=re.IGNORECASE,
        )
    ):
        return "general", "olympiad_game_strategy"
    if (
        re.search(
            r"网格.*矩形|grid of unit squares.*rectangular tiles|cuadr[ií]cula.*rect[aá]ngul|grille.*rectangle|grade.*ret[aâ]ngul|Gitter.*Rechteck",
            value,
            flags=re.IGNORECASE | re.DOTALL,
        )
        and re.search(
            r"每行.*每列|each row and each column|cada fila.*cada columna|chaque ligne.*chaque colonne|cada linha.*cada coluna|jede Zeile.*jede Spalte",
            value,
            flags=re.IGNORECASE | re.DOTALL,
        )
    ):
        return "discrete_math", "discrete_combinatorial_counting"
    if (
        re.search(r"格点|lattice points?|points?\s*\(a\s*,\s*b\)|positive integers?\s+a\s+and\s+b", value, flags=re.IGNORECASE)
        and re.search(
            r"直线.*覆盖|lines?.*contains?|lines?.*on at least one|on at least one.*lines?",
            value,
            flags=re.IGNORECASE | re.DOTALL,
        )
    ):
        return "discrete_math", "discrete_combinatorial_counting"
    if (
        re.search(
            r"f\s*:\s*(?:\\mathbb\{N\}|N).*?(?:\\mathbb\{N\}|N)|函数.*正整数|funci[oó]n.*enteros positivos|fonction.*entiers positifs|fun[cç][aã]o.*inteiros positivos|Funktion.*positiven ganzen Zahlen",
            value,
            flags=re.IGNORECASE | re.DOTALL,
        )
        and re.search(r"整除|divides|divise|divide|teilt", value, flags=re.IGNORECASE)
        and re.search(
            r"任意.*正整数|for all positive integers|para todos.*enteros positivos|pour tous.*entiers positifs|para todos.*inteiros positivos|f[uü]r alle.*positiven ganzen Zahlen",
            value,
            flags=re.IGNORECASE | re.DOTALL,
        )
    ):
        return "discrete_math", "discrete_number_theory_crypto"
    if (
        re.search(r"真因数|proper divisors?", value, flags=re.IGNORECASE)
        and re.search(r"三个最大|three largest", value, flags=re.IGNORECASE)
        and re.search(r"数列|sequence", value, flags=re.IGNORECASE)
    ):
        return "discrete_math", "discrete_number_theory_crypto"
    return "", ""


def classify_subject(text: str) -> str:
    lowered = str(text or "").lower()
    stochastic_markers = re.search(
        r"Poisson(?:过程| process)|泊松过程|Markov(?:链| chain)|马尔可夫链|\bBrownian(?: motion)?\b|\bBrown motion\b|布朗运动|Wiener|\bIt[oô]\b|随机微分方程|\bSDE\b|鞅|martingale|停时|stopping time|平稳过程|宽平稳|stationary process|wide.?sense stationary|更新过程|renewal process|随机游走|random walk|吸收状态|absorbing state|independent increment|power spectral|分支过程|branching process",
        str(text or ""),
        flags=re.IGNORECASE,
    )
    if stochastic_markers:
        return "probability_statistics"
    olympiad_subject, _ = _olympiad_route_hint(str(text or ""))
    if olympiad_subject:
        return olympiad_subject
    if re.search(
        r"理想|商环|域扩张|正规子群|群同构|零因子|product of two nonzero elements.*zero|structurally distinct Abelian groups|group.*up to isomorphism|additive abelian groups|group.*homomorphism|maximal ideal|quotient ring|field extension|normal subgroup|group isomorphism|zero divisor",
        lowered,
        flags=re.IGNORECASE,
    ):
        return "abstract_algebra"
    if re.search(
        r"开集|闭集|紧致|同胚|拓扑空间|open set|closed set|compactness|homeomorphism|topological space",
        lowered,
        flags=re.IGNORECASE,
    ):
        return "topology"
    if re.search(
        r"有限样本空间|公平.*硬币|公平.*骰子|fair.*coin|fair.*(?:die|dice)|independent trials?|独立试验|coin toss|dice|组合概率|指示变量|finite sample space",
        lowered,
        flags=re.IGNORECASE,
    ):
        return "discrete_math"
    if re.search(
        r"Chebyshev|切比雪夫|probability distribution|概率分布|Bayesian network|贝叶斯网络",
        str(text or ""),
        flags=re.IGNORECASE,
    ):
        return "probability_statistics"
    discrete_score = max(
        (
            sum(_match_score(pattern, str(text or "")) for pattern in _subfield_patterns(spec))
            for spec in SUBFIELD_SPECS
            if spec.subject == "discrete_math"
        ),
        default=0,
    )
    if discrete_score > 0:
        return "discrete_math"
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
    if subject == "probability_statistics" and re.search(
        r"Poisson(?:过程| process)|泊松过程|Markov(?:链| chain)|马尔可夫链|\bBrownian(?: motion)?\b|\bBrown motion\b|布朗运动|Wiener|\bIt[oô]\b|随机微分方程|\bSDE\b|鞅|martingale|停时|stopping time|平稳过程|宽平稳|stationary process|wide.?sense stationary|更新过程|renewal process|随机游走|random walk|吸收状态|absorbing state|independent increment|covariance function|power spectral|分支过程|branching process",
        str(text or ""),
        flags=re.IGNORECASE,
    ):
        return "stochastic_processes"
    olympiad_subject, olympiad_subfield = _olympiad_route_hint(str(text or ""))
    if olympiad_subfield and subject == olympiad_subject:
        return olympiad_subfield
    if subject == "discrete_math":
        value = str(text or "")
        explicit_routes = (
            ("discrete_automata_computation", r"\bDFA\b|\bNFA\b|有限自动机|正则语言|regular language|unary alphabet|automaton"),
            ("discrete_probability", r"概率|probability|fair.*(?:coin|die|dice)|公平.*(?:硬币|骰子)|independent trials?|独立试验|成功次数|number of successes|\bE\[X\]"),
            ("discrete_boolean_lattices", r"布尔恒等式|布尔代数|Boolean identity|Boolean algebra|divisibility order.*meet and join|格|lattice|meet|join"),
            ("discrete_trees_spanning_structures", r"生成树|spanning tree|最小生成树|minimum spanning|有限树|finite tree|标号.*树|labeled trees?|根树|rooted.*tree|binary tree|内部顶点|internal vertices|leaf|leaves|叶子|Pr[uü]fer|Cayley|Huffman"),
            ("discrete_logic_proof", r"Negate the statement|否定.*命题|for every.*there exists|对每个.*存在|真值|truth table|tautolog|命题公式|Prove:|证明：|proof route|证明路线|\\forall|\\exists|\\neg|\\land|\\lor|\\to"),
            ("discrete_algebraic_structures", r"Z_?\d+.*(?:(?:addition|加法).*mod|(?:模|mod).*加法)|Abel\s*群|abelian group|运算表|operation table|二元运算|结合律|可结合|monoid|semigroup"),
            ("discrete_combinatorial_counting", r"intersection size|union size|\|A[∩\\cap]B\||求\s*\|A[∪\\cup]B\|"),
            ("discrete_sets_relations_functions", r"多少个子集|how many subsets|how many functions.*set|集合.*到.*集合.*函数|equivalence relation|等价关系|等价类|transitive closure|binary relation|幂集|power set"),
            ("discrete_recurrence_generating_asymptotics", r"求和|Evaluate the sum|a_?0\s*=|a_n\s*=|a_t\s*=|sequence satisfies|Give A\(x\)|递推|recurrence|generating function|渐近|asymptotic"),
            ("discrete_number_theory_crypto", r"模\s*\d+.*逆元|inverse of.*modulo|modular inverse|中国剩余|Chinese remainder|同余|congruence|丢番图|Diophantine|欧拉函数|totient|RSA"),
            ("discrete_graphs_networks", r"图论|graph|顶点|vertex|edges?|连通|connected|二分|bipartite|Euler|Hamilton|matching|着色|coloring|平面|planar"),
            ("discrete_combinatorial_counting", r"排列|组合|容斥|多少种|how many|number of ways|arrange|committee|pigeonhole|inclusion.?exclusion"),
        )
        for subfield_name, pattern in explicit_routes:
            if re.search(pattern, value, flags=re.IGNORECASE):
                return subfield_name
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
    text = value.lower()
    candidates = subfields_for_subject(subject) if subject else list(SUBFIELD_SPECS)
    for spec in candidates:
        if spec.subfield.lower() in text:
            return spec.subfield
        if any(label.lower() in text for label in spec.labels):
            return spec.subfield
        if any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in _subfield_patterns(spec)):
            return spec.subfield
    return "general"


def methods_for_subject(subject: str) -> list[str]:
    spec = get_subject_spec(subject)
    return list(spec.methods) if spec else ["direct_reasoning", "algebraic_simplification"]


def methods_for_subfield(subfield: str) -> list[str]:
    spec = get_subfield_spec(subfield)
    return list(spec.methods) if spec else ["direct_reasoning", "algebraic_simplification"]


def tools_for_subject(subject: str) -> list[str]:
    spec = get_subject_spec(subject)
    return list(spec.tools) if spec else []


def tools_for_subfield(subfield: str) -> list[str]:
    spec = get_subfield_spec(subfield)
    return list(spec.tools) if spec else []


def fallback_methods(subject: str) -> list[str]:
    spec = get_subject_spec(subject)
    return list(spec.fallback) if spec else ["direct_reasoning", "case_split"]


def fallback_methods_for_subfield(subfield: str) -> list[str]:
    spec = get_subfield_spec(subfield)
    return list(spec.fallback) if spec else ["direct_reasoning", "case_split"]


def rule_priority_for_subject(subject: str) -> list[str]:
    spec = get_subject_spec(subject)
    return list(spec.rule_priority) if spec else []


def rule_priority_for_subfield(subfield: str) -> list[str]:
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
