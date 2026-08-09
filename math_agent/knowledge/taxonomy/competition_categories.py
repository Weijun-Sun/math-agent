"""比赛数学类别与内部路由大类之间的映射。"""

from __future__ import annotations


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
    "geometry": "微分几何",
    "probability_statistics": "概率论",
    "abstract_algebra": "抽象代数",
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


__all__ = [
    "CATEGORY_TO_SUBJECT",
    "COMPETITION_CATEGORIES",
    "COMPETITION_CATEGORY_GUIDE",
    "COMPETITION_CATEGORY_ENGLISH",
    "competition_category_for_subject",
    "competition_category_guide",
    "competition_category_ids",
    "normalize_competition_category",
    "route_subject_for_category",
]
