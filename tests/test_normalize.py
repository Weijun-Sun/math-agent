"""normalize.py 测试：文本归一化、关键词提取、指纹计算。"""

from __future__ import annotations

from tools.problem_pipeline.normalize import (
    compute_content_hash,
    extract_expression_structure,
    extract_math_keywords,
    get_target_format,
    infer_missing_knowledge,
    normalize_problem_text,
    normalize_subject,
    normalize_subfield,
)


class TestContentHash:
    """content_hash 计算测试。"""

    def test_hash_length(self) -> None:
        h = compute_content_hash("test problem")
        assert len(h) == 16

    def test_hash_deterministic(self) -> None:
        h1 = compute_content_hash("求矩阵的特征值")
        h2 = compute_content_hash("求矩阵的特征值")
        assert h1 == h2

    def test_hash_whitespace_invariant(self) -> None:
        h1 = compute_content_hash("求矩阵 特征值")
        h2 = compute_content_hash("  求矩阵  特征值  ")
        assert h1 == h2

    def test_hash_case_insensitive(self) -> None:
        h1 = compute_content_hash("ABC")
        h2 = compute_content_hash("abc")
        assert h1 == h2

    def test_hash_different_problems(self) -> None:
        h1 = compute_content_hash("求矩阵的特征值")
        h2 = compute_content_hash("求导数的值")
        assert h1 != h2


class TestNormalizeSubject:
    """subject 归一化测试。"""

    def test_english_subject(self) -> None:
        assert normalize_subject("linear_algebra") == "linear_algebra"

    def test_chinese_subject(self) -> None:
        assert normalize_subject("线性代数") == "linear_algebra"

    def test_unknown_subject(self) -> None:
        assert normalize_subject("unknown_xyz") == "general"

    def test_empty_subject(self) -> None:
        assert normalize_subject("") == "general"


class TestNormalizeSubfield:
    """subfield 归一化测试。"""

    def test_valid_subfield(self) -> None:
        result = normalize_subfield("eigen_diagonalization", "linear_algebra")
        assert result == "eigen_diagonalization"

    def test_chinese_subfield(self) -> None:
        result = normalize_subfield("特征值", "linear_algebra")
        assert result == "eigen_diagonalization"

    def test_empty_subfield(self) -> None:
        assert normalize_subfield("") == "general"


class TestNormalizeProblemText:
    """题面文本归一化测试。"""

    def test_strip_whitespace(self) -> None:
        assert normalize_problem_text("  hello  ") == "hello"

    def test_normalize_punctuation(self) -> None:
        text = normalize_problem_text("求矩阵，的特征值。")
        assert "，" not in text
        assert "。" not in text

    def test_empty_text(self) -> None:
        assert normalize_problem_text("") == ""


class TestExtractMathKeywords:
    """数学关键词提取测试。"""

    def test_eigenvalue_keyword(self) -> None:
        keywords = extract_math_keywords("求矩阵的特征值")
        assert "eigenvalue" in keywords

    def test_derivative_keyword(self) -> None:
        keywords = extract_math_keywords("求导数 f'(x)")
        assert "derivative" in keywords

    def test_integral_keyword(self) -> None:
        keywords = extract_math_keywords("计算积分 \\int_0^1 x dx")
        assert "integral" in keywords

    def test_multiple_keywords(self) -> None:
        keywords = extract_math_keywords("求矩阵的特征值和行列式")
        assert "eigenvalue" in keywords
        assert "determinant" in keywords

    def test_no_keywords(self) -> None:
        keywords = extract_math_keywords("这是一个简单的问题")
        assert keywords == []

    def test_empty_text(self) -> None:
        assert extract_math_keywords("") == []


class TestExtractExpressionStructure:
    """表达式结构提取测试。"""

    def test_matrix_structure(self) -> None:
        text = "求矩阵 $\\begin{pmatrix} 1 & 2 \\\\ 3 & 4 \\end{pmatrix}$ 的特征值"
        structures = extract_expression_structure({}, text)
        assert "matrix" in structures

    def test_congruence_structure(self) -> None:
        parsed = {"possible_methods": ["congruence"]}
        structures = extract_expression_structure(parsed, "求同余")
        assert "congruence_expr" in structures

    def test_parsed_problem_type(self) -> None:
        parsed = {"problem_type": ["matrix"]}
        structures = extract_expression_structure(parsed, "矩阵问题")
        assert "matrix" in structures


class TestInferMissingKnowledge:
    """缺失知识点推断测试。"""

    def test_route_error(self) -> None:
        result = infer_missing_knowledge("route_error", "eigen_diagonalization", "determinant_matrix_ops", subject="linear_algebra")
        assert "linear_algebra_routing" in result

    def test_subfield_error(self) -> None:
        result = infer_missing_knowledge("subfield_error", "eigen_diagonalization", "determinant_matrix_ops")
        assert "determinant_matrix_ops_to_eigen_diagonalization_routing" == result

    def test_rule_missing(self) -> None:
        result = infer_missing_knowledge("rule_missing", "eigen_diagonalization", "")
        assert "eigen_diagonalization_rule_definition" == result

    def test_rule_error_with_name(self) -> None:
        result = infer_missing_knowledge("rule_error", "eigen_diagonalization", "", rule_name="eigen_diagonalization")
        assert "eigen_diagonalization_computation" == result


class TestGetTargetFormat:
    """答案格式查询测试。"""

    def test_eigen_diagonalization(self) -> None:
        fmt = get_target_format("eigen_diagonalization")
        assert fmt == "list_or_matrix"

    def test_unknown_subfield(self) -> None:
        fmt = get_target_format("nonexistent_subfield")
        assert fmt == "auto"
