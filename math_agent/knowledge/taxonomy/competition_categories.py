"""比赛数学类别与内部路由大类之间的映射。"""

from __future__ import annotations

import re


COMPETITION_CATEGORIES = (
    "离散数学",
    "数值分析",
    "测度积分",
    "微分几何",
    "概率论",
    "抽象代数",
    "随机过程",
    "复分析",
    "常微分方程",
    "统计推断",
    "泛函分析",
    "线性回归",
    "偏微分方程",
    "非基础及进阶课程",
    "高等代数",
    "运筹学",
    "数学分析",
    "拓扑学",
)


COMPETITION_CATEGORY_GUIDE = {
    "离散数学": "图论、组合计数、离散结构与逻辑",
    "数值分析": "迭代近似、插值、数值积分与误差",
    "测度积分": "测度、Lebesgue 积分、Tonelli 与 Fubini",
    "微分几何": "曲线曲面、曲率、流形与张量",
    "概率论": "随机变量、分布、期望方差与极限定理",
    "抽象代数": "群、环、域、同态与商结构",
    "随机过程": "Brownian 运动、Markov 过程与时间相关随机变量",
    "复分析": "复变函数、解析性、留数与围道积分",
    "常微分方程": "常微分方程、齐次或尺度不变判别、稳定性",
    "统计推断": "参数估计、假设检验、Fisher 信息与置信区间",
    "泛函分析": "赋范空间、算子、泛函与函数空间",
    "线性回归": "回归模型、相关系数、最小二乘与回归检验",
    "偏微分方程": "偏微分方程、边值问题与 Fourier 变换求解",
    "非基础及进阶课程": "无法归入其他类别的进阶专题",
    "高等代数": "矩阵、行列式、线性空间、二次型与多项式",
    "运筹学": "线性规划、网络优化、排队与决策模型",
    "数学分析": "极限、微积分、级数、多元微分与积分",
    "拓扑学": "开闭集、连续映射、紧致性、连通性与同伦",
}


CATEGORY_TO_SUBJECT = {
    "离散数学": "discrete_math",
    "数值分析": "numerical_analysis",
    "测度积分": "real_analysis",
    "微分几何": "differential_geometry",
    "概率论": "probability_statistics",
    "抽象代数": "abstract_algebra",
    "随机过程": "probability_statistics",
    "复分析": "complex_analysis",
    "常微分方程": "ordinary_differential_equations",
    "统计推断": "probability_statistics",
    "泛函分析": "functional_analysis",
    "线性回归": "probability_statistics",
    "偏微分方程": "partial_differential_equations",
    "非基础及进阶课程": "general",
    "高等代数": "linear_algebra",
    "运筹学": "operations_research",
    "数学分析": "calculus",
    "拓扑学": "topology",
}


SUBJECT_TO_CATEGORY = {
    "discrete_math": "离散数学",
    "combinatorics": "离散数学",
    "numerical_analysis": "数值分析",
    "real_analysis": "测度积分",
    "differential_geometry": "微分几何",
    # Elementary/olympiad Euclidean geometry is not differential geometry.
    # The official 18-category taxonomy has no standalone Euclidean-geometry
    # bucket, so route it to the cross-disciplinary category instead.
    "geometry": "非基础及进阶课程",
    "probability_statistics": "概率论",
    "abstract_algebra": "抽象代数",
    "number_theory": "离散数学",
    "complex_analysis": "复分析",
    "ordinary_differential_equations": "常微分方程",
    "functional_analysis": "泛函分析",
    "partial_differential_equations": "偏微分方程",
    "linear_algebra": "高等代数",
    "operations_research": "运筹学",
    "optimization": "运筹学",
    "calculus": "数学分析",
    "inequality": "数学分析",
    "topology": "拓扑学",
}


<<<<<<< HEAD
COMPETITION_CATEGORY_ENGLISH = {
    "离散数学": "Discrete Mathematics",
    "数值分析": "Numerical Analysis",
    "测度积分": "Measure Theory and Integration",
    "微分几何": "Differential Geometry",
    "概率论": "Probability Theory",
    "抽象代数": "Abstract Algebra",
    "随机过程": "Stochastic Processes",
    "复分析": "Complex Analysis",
    "常微分方程": "Ordinary Differential Equations",
    "统计推断": "Statistical Inference",
    "泛函分析": "Functional Analysis",
    "线性回归": "Linear Regression",
    "偏微分方程": "Partial Differential Equations",
    "非基础及进阶课程": "Non-Elementary and Advanced Courses",
    "高等代数": "Advanced Algebra",
    "运筹学": "Operations Research",
    "数学分析": "Mathematical Analysis",
    "拓扑学": "Topology",
}
=======
# Specific categories precede broader ones.  These expressions are a deterministic
# fallback for extraction failures; the primary extractor may still use richer LLM
# context.  Keep generic words such as "function" or "equation" out of this table.
COMPETITION_CATEGORY_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "随机过程",
        (
            r"Poisson(?:过程| process)|泊松过程|Markov(?:链| process| chain)|马尔可夫|Brown(?:ian)? motion|布朗运动|Wiener过程|随机过程|stochastic process|martingale|鞅|stopping time|停时|renewal process|更新过程|stationary process|平稳过程|It[oô]公式|随机微分方程|\bSDE\b",
        ),
    ),
    (
        "线性回归",
        (
            r"线性回归|linear regression|least.?squares regression|design matrix|设计矩阵|hat matrix|帽子矩阵|ANOVA|残差诊断|residual diagnostic|Cook.?s distance|leverage|杠杆值|heteroskedastic|异方差|\bOLS\b|\bWLS\b|\bGLS\b",
        ),
    ),
    (
        "统计推断",
        (
            r"统计推断|statistical inference|maximum likelihood|最大似然|method of moments|矩估计|confidence interval|置信区间|hypothesis test|假设检验|p.?value|p值|Fisher information|充分统计量|sufficient statistic|Neyman.?Pearson|posterior|后验分布|先验分布|Bayesian inference",
        ),
    ),
    (
        "测度积分",
        (
            r"σ.?代数|sigma.?algebra|Lebesgue|勒贝格|measure space|测度空间|almost everywhere|几乎处处|Tonelli|Fubini|Radon.?Nikodym|Carath[eé]odory|L\^?p空间|\bL[pP]\b|可测函数|measurable function",
        ),
    ),
    (
        "泛函分析",
        (
            r"Banach|Hilbert|泛函分析|functional analysis|Hahn.?Banach|bounded linear operator|有界线性算子|uniform boundedness|一致有界|open mapping theorem|closed graph theorem|compact operator|紧算子|resolvent|预解式|weak.?star|弱星",
        ),
    ),
    (
        "微分几何",
        (
            r"微分几何|differential geometry|Frenet|曲率|curvature|torsion|挠率|first fundamental form|第一基本形式|Riemannian|黎曼流形|geodesic|测地线|Christoffel|differential form|微分形式|Gauss.?Bonnet",
        ),
    ),
    (
        "偏微分方程",
        (
            r"偏微分方程|partial differential|\bPDE\b|Laplace方程|Poisson方程|heat equation|热方程|wave equation|波动方程|elliptic|parabolic|hyperbolic|分离变量.*Fourier|boundary value.*partial",
        ),
    ),
    (
        "复分析",
        (
            r"复分析|complex analysis|holomorphic|全纯|Cauchy.?Riemann|围道积分|contour integral|Laurent|留数|residue|极点|pole|conformal|共形|M[oö]bius|最大模原理",
        ),
    ),
    (
        "抽象代数",
        (
            r"抽象代数|abstract algebra|正规子群|normal subgroup|quotient group|商群|group homomorphism|群同态|Sylow|ideal|理想|quotient ring|商环|field extension|域扩张|finite field|有限域|Galois|不可约多项式",
        ),
    ),
    (
        "拓扑学",
        (
            r"拓扑学|topological space|拓扑空间|homeomorphism|同胚|quotient topology|商拓扑|product topology|积拓扑|Hausdorff|compactness|紧致性|connectedness|道路连通|homotopy|同伦|fundamental group|基本群|covering space|覆盖空间|homology|同调",
        ),
    ),
    (
        "数值分析",
        (
            r"数值分析|numerical analysis|round.?off|舍入误差|condition number|条件数|Newton迭代|bisection|二分法|interpolation error|插值余项|Newton.?Cotes|Simpson公式|Gaussian quadrature|Gauss求积|Jacobi迭代|Gauss.?Seidel|Runge.?Kutta|数值积分|数值解",
        ),
    ),
    (
        "运筹学",
        (
            r"运筹学|operations research|linear program|线性规划|simplex|单纯形|dual price|影子价格|transportation problem|运输问题|assignment problem|指派问题|maximum flow|最大流|minimum cut|最小割|integer program|整数规划|dynamic programming|动态规划|queueing|排队|inventory|库存|newsvendor",
        ),
    ),
    (
        "离散数学",
        (
            r"离散数学|discrete math|命题逻辑|truth table|真值表|等价关系|equivalence relation|偏序|Hasse|pigeonhole|鸽巢|inclusion.?exclusion|容斥|排列组合|combinatorial count|图论|graph theory|Euler path|Hamiltonian|生成树|spanning tree|automaton|自动机|Boolean algebra|布尔代数",
        ),
    ),
    (
        "非基础及进阶课程",
        (
            r"non.?smooth|非光滑|convex conjugate|凸共轭|Fenchel|subgradient|次梯度|proximal|近端算子|calculus of variations|变分法|Euler.?Lagrange泛函|Sobolev embedding|Sobolev嵌入|distribution theory|分布理论|bifurcation|分岔",
        ),
    ),
    (
        "高等代数",
        (
            r"高等代数|linear algebra|matrix|矩阵|determinant|行列式|linear system|线性方程组|rank|秩|vector space|线性空间|eigenvalue|特征值|Jordan|quadratic form|二次型|positive definite|正定|Gram.?Schmidt|奇异值分解|\bSVD\b",
        ),
    ),
    (
        "常微分方程",
        (
            r"常微分方程|ordinary differential|\bODE\b|初值问题|initial value problem|Bernoulli方程|Riccati|Wronskian|特征方程.*微分|variation of parameters|参数变易|phase portrait|相平面|Lyapunov稳定|Sturm.?Liouville|Laplace变换.*初值",
        ),
    ),
    (
        "概率论",
        (
            r"概率论|probability theory|conditional probability|条件概率|Bayes公式|贝叶斯公式|random variable|随机变量|probability density|概率密度|joint distribution|联合分布|expectation|期望|variance|方差|moment generating|矩母函数|central limit theorem|中心极限定理|law of large numbers|大数定律|order statistic|次序统计量",
        ),
    ),
    (
        "数学分析",
        (
            r"数学分析|mathematical analysis|epsilon.?delta|ε.?δ|函数极限|sequence limit|一致连续|uniform continuity|mean value theorem|中值定理|Taylor展开|Riemann积分|Riemann.?Stieltjes|反常积分|improper integral|series convergence|级数收敛|uniform convergence|一致收敛|implicit function theorem|隐函数定理|multiple integral|多重积分",
        ),
    ),
)
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)


def competition_category_ids() -> tuple[str, ...]:
    return COMPETITION_CATEGORIES


def competition_category_guide() -> dict[str, str]:
    return dict(COMPETITION_CATEGORY_GUIDE)


def normalize_competition_category(value: str) -> str:
    text = str(value or "").strip()
    if text in CATEGORY_TO_SUBJECT:
        return text
    compact = text.replace(" ", "").replace("：", "").replace(":", "")
    for category in COMPETITION_CATEGORIES:
        if compact == category or category in compact:
            return category
    compact_lower = compact.casefold()
    for category, english_name in COMPETITION_CATEGORY_ENGLISH.items():
        english_compact = english_name.replace(" ", "").casefold()
        if compact_lower == english_compact or english_compact in compact_lower:
            return category
    return ""


def route_subject_for_category(category: str) -> str:
    normalized = normalize_competition_category(category)
    return CATEGORY_TO_SUBJECT.get(normalized, "general")


def competition_category_for_subject(subject: str) -> str:
    return SUBJECT_TO_CATEGORY.get(str(subject or "").strip(), "非基础及进阶课程")


def classify_competition_category(problem: str, fallback_subject: str = "") -> str:
    """Classify an obvious competition category without solving the problem.

    This high-precision fallback intentionally returns the subject-derived category when
    no category-specific signal is present.  The LLM extractor remains the primary path.
    """

    text = str(problem or "").strip()
    # ODE spectral boundary-value language often also contains the linear-algebra
    # word "eigenvalue"; recognize the differential structure first.
    if re.search(
        r"常微分方程|ordinary differential|\bODE\b|Sturm.?Liouville|Wronskian|参数变易|variation of parameters|一阶微分方程|二阶微分方程",
        text,
        flags=re.IGNORECASE,
    ):
        return "常微分方程"
    for category, patterns in COMPETITION_CATEGORY_PATTERNS:
        if any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns):
            return category
    return competition_category_for_subject(fallback_subject)


__all__ = [
    "CATEGORY_TO_SUBJECT",
    "COMPETITION_CATEGORIES",
    "COMPETITION_CATEGORY_GUIDE",
<<<<<<< HEAD
    "COMPETITION_CATEGORY_ENGLISH",
=======
    "COMPETITION_CATEGORY_PATTERNS",
    "classify_competition_category",
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
    "competition_category_for_subject",
    "competition_category_guide",
    "competition_category_ids",
    "normalize_competition_category",
    "route_subject_for_category",
]
