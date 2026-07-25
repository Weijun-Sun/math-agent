"""文本归一化、subject/subfield 归一化、content_hash 计算、关键词提取�?

委托 router_taxonomy 完成中英�?subject 归一化，
自行实现题面关键词正则提取和缺失知识点推断�?
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

from math_agent.knowledge.capabilities.router_taxonomy import (
    get_subfield_spec,
    normalize_problem_type,
    normalize_subfield as _normalize_subfield_raw,
)

# 数学操作关键词正则表（中英文混合�?
_MATH_KEYWORD_PATTERNS: list[tuple[str, str]] = [
    ("derivative", r"导数|derivative|f['′]\s*\(|微分"),
    ("integral", r"积分|integral|\\int"),
    ("limit", r"极限|limit|\\lim"),
    ("eigenvalue", r"特征值|eigenvalue|eigenvalues"),
    ("eigenvector", r"特征向量|eigenvector"),
    ("determinant", r"行列式|determinant|\\det"),
    ("rank", r"秩|\brank\b"),
    ("trace", r"迹|\btrace\b"),
    ("inverse_matrix", r"逆矩阵|inverse matrix"),
    ("diagonalization", r"对角化|diagonaliz"),
    ("quadratic_form", r"二次型|quadratic form"),
    ("positive_definite", r"正定|positive definite"),
    ("congruence", r"同余|congruence|\\equiv|\\pmod|\\bmod"),
    ("divisibility", r"整除|divisible|divisib"),
    ("gcd", r"最大公约数|gcd|GCD"),
    ("modular_inverse", r"逆元|modular inverse|mod_inverse"),
    ("crt", r"中国剩余|CRT|Chinese remainder"),
    ("euler_phi", r"欧拉函数|\\varphi|Euler phi|totient"),
    ("permutation", r"排列|permutation"),
    ("combination", r"组合|combination|\\binom"),
    ("inclusion_exclusion", r"容斥|inclusion.exclusion"),
    ("probability", r"概率|probability"),
    ("expectation", r"期望|expectation"),
    ("group", r"\b群\b|group theory|\\mathbb\{G\}"),
    ("ring", r"\b环\b|ring theory|\\mathbb\{Z\}/"),
    ("field", r"有限域|finite field|\\mathbb\{F\}"),
    ("subfield", r"子域|subfield|extension degree|扩张次数"),
    ("matrix", r"矩阵|matrix|\\begin\{.*matrix\}"),
    ("polynomial", r"多项式|polynomial"),
    ("series", r"级数|series|\\sum"),
    ("convergence", r"收敛|converge|convergence"),
    ("complex_number", r"复数|complex number|\\mathbb\{C\}"),
    ("residue", r"留数|residue"),
    ("pole", r"极点|pole"),
    ("laurent", r"Laurent"),
    ("contour", r"围道|contour"),
    ("cauchy", r"Cauchy"),
]

# 表达式结构关键词正则�?
_STRUCTURE_PATTERNS: list[tuple[str, str]] = [
    ("matrix", r"\\begin\{.*?matrix\}|pmatrix|bmatrix|vmatrix|smallmatrix"),
    ("polynomial", r"多项式|polynomial|\\frac\{[^}]+\}\{[^}]+\}.*x"),
    ("fraction", r"\\frac|分式|/"),
    ("equation_system", r"方程组|linear system|augmented matrix"),
    ("integral_expr", r"\\int|积分"),
    ("derivative_expr", r"导数|derivative|f['′]"),
    ("limit_expr", r"\\lim|极限"),
    ("congruence_expr", r"\\equiv|\\pmod|\\bmod|�?),
    ("matrix_expr", r"矩阵|matrix"),
    ("complex_expr", r"复数|complex|\\mathbb\{C\}"),
    ("series_expr", r"级数|series|\\sum"),
    ("polynomial_factor", r"因式分解|factor|irreducible"),
]


def compute_content_hash(problem_text: str) -> str:
    """计算题目文本�?content_hash�?

    归一化方式：去除所有空白字�?+ 转小写，然后�?sha256 �?16 位�?
    """
    normalized = re.sub(r"\s+", "", problem_text.strip().lower())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def normalize_subject(value: str) -> str:
    """中英�?subject 归一化为规范英文 ID�?

    委托 router_taxonomy.normalize_problem_type 完成�?
    """
    if not value:
        return "general"
    return normalize_problem_type(value)


def normalize_subfield(value: str, subject: str | None = None) -> str:
    """subfield 归一化�?

    委托 router_taxonomy.normalize_subfield 完成�?
    """
    if not value:
        return "general"
    return _normalize_subfield_raw(value, subject)


def normalize_problem_text(text: str) -> str:
    """归一化题面文本：去多余空白、统一标点�?""
    if not text:
        return ""
    text = text.strip()
    text = re.sub(r"\s+", " ", text)
    # 统一中文标点为英文标�?
    text = text.replace("�?, ",").replace("�?, ".")
    text = text.replace("�?, ":").replace("�?, ";")
    text = text.replace("�?, "(").replace("�?, ")")
    return text


def extract_math_keywords(text: str) -> list[str]:
    """从题面文本中正则提取数学操作关键词�?

    返回去重后的关键词列表，�?["derivative", "eigenvalue"]�?
    """
    if not text:
        return []
    keywords: list[str] = []
    seen: set[str] = set()
    for keyword, pattern in _MATH_KEYWORD_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            if keyword not in seen:
                keywords.append(keyword)
                seen.add(keyword)
    return keywords


def extract_expression_structure(parsed: dict, text: str) -> list[str]:
    """�?extract_agent 的解析结果和题面推断表达式结构标签�?

    参数:
        parsed: trace_content(trace, "extract_agent") 返回�?dict
        text: 题面文本

    返回:
        表达式结构标签列表，�?["matrix", "polynomial"]
    """
    structures: list[str] = []
    seen: set[str] = set()

    # �?extract_agent �?problem_type 推断
    problem_types = parsed.get("problem_type", [])
    if isinstance(problem_types, str):
        problem_types = [problem_types]
    for ptype in problem_types:
        ptype_lower = str(ptype).lower()
        if "matrix" in ptype_lower and "matrix" not in seen:
            structures.append("matrix")
            seen.add("matrix")
        elif "polynomial" in ptype_lower and "polynomial" not in seen:
            structures.append("polynomial")
            seen.add("polynomial")
        elif "integral" in ptype_lower and "integral_expr" not in seen:
            structures.append("integral_expr")
            seen.add("integral_expr")
        elif "derivative" in ptype_lower and "derivative_expr" not in seen:
            structures.append("derivative_expr")
            seen.add("derivative_expr")
        elif "limit" in ptype_lower and "limit_expr" not in seen:
            structures.append("limit_expr")
            seen.add("limit_expr")

    # �?possible_methods 推断
    possible_methods = parsed.get("possible_methods", [])
    if isinstance(possible_methods, str):
        possible_methods = [possible_methods]
    for method in possible_methods:
        method_lower = str(method).lower()
        if "congruence" in method_lower and "congruence_expr" not in seen:
            structures.append("congruence_expr")
            seen.add("congruence_expr")
        elif "complex" in method_lower and "complex_expr" not in seen:
            structures.append("complex_expr")
            seen.add("complex_expr")
        elif "series" in method_lower and "series_expr" not in seen:
            structures.append("series_expr")
            seen.add("series_expr")

    # 从题面关键词补充
    for struct_name, pattern in _STRUCTURE_PATTERNS:
        if struct_name not in seen and re.search(pattern, text, re.IGNORECASE):
            structures.append(struct_name)
            seen.add(struct_name)

    return structures


def infer_missing_knowledge(
    failure_type: str,
    subfield: str,
    route_subfield: str,
    rule_name: str = "",
    subject: str = "",
) -> str:
    """根据错误类型和子领域推断缺失的知识点�?

    参数:
        failure_type: 错误类型�?2 类之一�?
        subfield: 期望的子领域
        route_subfield: 实际路由到的子领�?
        rule_name: 触发的规则名（无则空串）
        subject: 题目 subject

    返回:
        推断的缺失知识点描述字符�?
    """
    knowledge_map: dict[str, str] = {
        "route_error": f"{subject}_routing" if subject else "subject_routing",
        "subfield_error": f"{route_subfield}_to_{subfield}_routing" if route_subfield else f"{subfield}_routing",
        "rule_missing": f"{subfield}_rule_definition" if subfield else "rule_definition",
        "rule_not_triggered": f"{rule_name}_pattern_matching" if rule_name else "rule_pattern_matching",
        "rule_error": f"{rule_name}_computation" if rule_name else "rule_computation",
        "parse_error": "problem_type_classification",
        "model_reasoning_error": f"{subfield}_llm_reasoning" if subfield else "llm_reasoning",
        "verify_error": "verifier_judgment",
        "extract_error": "answer_extraction",
        "format_error": "answer_format_normalization",
        "data_error": "data_quality",
        "runtime_error": "runtime_handling",
    }
    return knowledge_map.get(failure_type, failure_type)


def get_target_format(subfield: str) -> str:
    """查询子领域对应的答案格式�?""
    spec = get_subfield_spec(subfield)
    if spec is not None:
        return spec.answer_format
    return "auto"

