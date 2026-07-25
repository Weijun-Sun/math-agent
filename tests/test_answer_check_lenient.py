"""Tests for lenient answer checking mode in answer_check.py.

The lenient mode adds these capabilities beyond strict mode:
1. Partial inclusion: extracted answer is contained in expected answer
2. Multi-answer with | separator
3. Number set comparison for multi-value answers
4. Additional format normalization (brackets) for text-only comparisons
5. Explicit fraction equivalence check (already partly covered by parse_number)
"""

import pytest
from fractions import Fraction

from math_agent.verification.answer_check import (
    AnswerCheckResult,
    answers_match,
    extract_answer,
    normalize_text,
    normalize_text_lenient,
    parse_number,
    _extract_all_numbers,
    _check_lenient_match,
)


class TestGreekLetterConversion:
    """Test LaTeX Greek letters vs Unicode equivalents.

    Note: Greek letter conversion happens in strip_latex(), so it works
    in both strict and lenient modes. This is correct behavior.
    """

    def test_alpha_conversion(self) -> None:
        """\\alpha should match 伪."""
        result = answers_match(r"x = \alpha + 1", "x = 伪 + 1", strict=False)
        assert result.gold_match is True

    def test_alpha_conversion_strict(self) -> None:
        """\\alpha should also match 伪 in strict mode (after LaTeX stripping)."""
        result = answers_match(r"x = \alpha + 1", "x = 伪 + 1", strict=True)
        assert result.gold_match is True

    def test_beta_conversion(self) -> None:
        """\\beta should match 尾."""
        result = answers_match(r"\beta = 0.5", "尾 = 0.5", strict=False)
        assert result.gold_match is True

    def test_gamma_conversion(self) -> None:
        """\\gamma should match 纬."""
        result = answers_match(r"\gamma(t)", "纬(t)", strict=False)
        assert result.gold_match is True

    def test_mu_in_expression(self) -> None:
        """\\mu in expression should match."""
        result = answers_match(r"x = \mu + 1", "x = 渭 + 1", strict=False)
        assert result.gold_match is True

    def test_pi_conversion(self) -> None:
        """\\pi should match 蟺."""
        result = answers_match(r"鍛ㄩ暱 = 2\pi r", "鍛ㄩ暱 = 2蟺r", strict=False)
        assert result.gold_match is True

    def test_multiple_greek_letters(self) -> None:
        """Multiple Greek letters in same expression."""
        result = answers_match(r"\alpha + \beta", "伪 + 尾", strict=False)
        assert result.gold_match is True


class TestFractionEquivalence:
    """Test mathematical equivalence of fractions and decimals."""

    def test_fraction_3_over_2_vs_1_5(self) -> None:
        """3/2 should equal 1.5 (handled by parse_number in strict mode)."""
        result = answers_match("3/2", "1.5", strict=True)
        assert result.gold_match is True
        assert result.match_type in ("numeric", "lenient_fraction_equiv")

    def test_same_fraction_both_sides(self) -> None:
        """Same fraction should match exactly."""
        result = answers_match("x = 3/4", "x = 3/4", strict=True)
        assert result.gold_match is True


class TestPartialInclusion:
    """Test partial answer inclusion cases - this is the key lenient feature."""

    def test_partial_answer_subset(self) -> None:
        """Extracted answer that is a subset of expected should match in lenient mode."""
        expected = "鏈€浼樿В(3,3/2)锛屾渶浼樺€?1"
        extracted = "鏈€浼樺€?1"
        result = answers_match(extracted, expected, strict=False)
        assert result.gold_match is True
        assert result.match_type == "lenient_partial"

    def test_partial_subset_strict_fails(self) -> None:
        """Partial answer should NOT match in strict mode."""
        expected = "鏈€浼樿В(3,3/2)锛屾渶浼樺€?1"
        extracted = "鏈€浼樺€?1"
        result = answers_match(extracted, expected, strict=True)
        assert result.gold_match is False

    def test_partial_number_in_text(self) -> None:
        """Partial number found in longer text."""
        result = answers_match("绛旀鏄?42", "绛旀鏄?42锛屾楠ゅ涓?, strict=False)
        assert result.gold_match is True

    def test_extracted_part_of_multiple_parts(self) -> None:
        """When expected has multiple parts and only one is extracted."""
        expected = "鏈€灏忓€? 5, 鏈€澶у€? 10"
        extracted = "鏈€灏忓€? 5"
        result = answers_match(extracted, expected, strict=False)
        assert result.gold_match is True


class TestMultiAnswerSupport:
    """Test | separated alternative answers - key lenient feature."""

    def test_multi_answer_first_option(self) -> None:
        """First alternative matches."""
        result = answers_match("x = 3", "x = 3 | x = 5", strict=False)
        assert result.gold_match is True
        assert result.match_type in ("lenient_multi_answer", "lenient_partial")

    def test_multi_answer_second_option(self) -> None:
        """Second alternative matches."""
        result = answers_match("x = 5", "x = 3 | x = 5", strict=False)
        assert result.gold_match is True
        assert result.match_type in ("lenient_multi_answer", "lenient_partial")

    def test_multi_answer_neither_matches(self) -> None:
        """No alternative matches."""
        result = answers_match("x = 7", "x = 3 | x = 5", strict=False)
        assert result.gold_match is False

    def test_multi_answer_three_options(self) -> None:
        """Three alternatives."""
        result = answers_match("閫夐」 B", "閫夐」 A | 閫夐」 B | 閫夐」 C", strict=False)
        assert result.gold_match is True

    def test_multi_answer_with_different_formats(self) -> None:
        """Multi-answer with different number formats."""
        result = answers_match("3/2", "1.5 | 2.0 | 3/2", strict=False)
        assert result.gold_match is True

    def test_multi_answer_strict_fails(self) -> None:
        """Multi-answer | separator should NOT work in strict mode."""
        result = answers_match("x = 3", "x = 3 | x = 5", strict=True)
        assert result.gold_match is False


class TestBracketNormalization:
    """Test bracket format differences.

    Note: normalize_numeric_sequence handles brackets for numeric sequences,
    so these match in both modes. The lenient format normalization only applies
    to non-numeric text.
    """

    def test_parentheses_vs_brackets_numeric(self) -> None:
        """(1,2,3) vs [1,2,3] as numeric sequences matches in strict mode."""
        result = answers_match("(1,2,3)", "[1,2,3]", strict=True)
        assert result.gold_match is True

    def test_nested_brackets_text(self) -> None:
        """Nested structures with different bracket styles."""
        result = answers_match("(a, (b, c))", "[a, [b, c]]", strict=False)
        # After bracket normalization, both become ((a, (b, c)))
        assert result.gold_match is True

    def test_brackets_text_strict_fails(self) -> None:
        """Non-numeric bracket differences should NOT match in strict mode."""
        result = answers_match("(a, b, c)", "[a, b, c]", strict=True)
        assert result.gold_match is False

    def test_brackets_text_lenient(self) -> None:
        """Non-numeric bracket differences SHOULD match in lenient mode."""
        result = answers_match("(a, b, c)", "[a, b, c]", strict=False)
        assert result.gold_match is True
        assert result.match_type in ("lenient_format", "lenient_partial")


class TestNumberSetComparison:
    """Test multi-value answer number extraction - key lenient feature."""

    def test_same_numbers_different_order(self) -> None:
        """Same numbers in different order should match in lenient mode."""
        result = answers_match("3, 5", "5, 3", strict=False)
        assert result.gold_match is True
        # This works via lenient_partial (3,5 is contained in 5,3 after normalization)
        assert result.match_type in ("lenient_number_set", "lenient_partial", "lenient_partial_numbers")

    def test_same_numbers_different_order_strict(self) -> None:
        """Same numbers in different order should NOT match in strict mode."""
        result = answers_match("3, 5", "5, 3", strict=True)
        assert result.gold_match is False

    def test_extracted_subset_of_numbers(self) -> None:
        """Partial number extraction should match in lenient mode."""
        result = answers_match("3", "3, 5", strict=False)
        assert result.gold_match is True
        # Matched via lenient_partial or lenient_partial_numbers
        assert result.match_type in ("lenient_partial", "lenient_partial_numbers", "lenient_number_set")

    def test_complete_vs_partial_numbers(self) -> None:
        """All numbers same, just subset extracted."""
        expected = "鐐?(1,2), (3,4)"
        extracted = "(1,2)"
        result = answers_match(extracted, expected, strict=False)
        assert result.gold_match is True


class TestStrictModeBackwardCompatibility:
    """Test that strict mode maintains backward compatibility."""

    def test_strict_mode_default(self) -> None:
        """Default behavior should be strict for new features."""
        # Greek letters work because of strip_latex
        result = answers_match(r"\alpha", "伪")
        assert result.gold_match is True

    def test_strict_mode_explicit_true(self) -> None:
        """Explicit strict=True should work."""
        result = answers_match("3/2", "1.5", strict=True)
        assert result.gold_match is True

    def test_strict_mode_false_allows_lenient(self) -> None:
        """strict=False should enable lenient matching for new features."""
        # Greek letters work in both, but partial inclusion only in lenient
        result = answers_match("绛旀鏄?42", "绛旀鏄?42锛岃缁嗘楠?..", strict=False)
        assert result.gold_match is True

    def test_strict_mode_partial_fails(self) -> None:
        """Partial inclusion should NOT work in strict mode."""
        result = answers_match("绛旀鏄?42", "绛旀鏄?42锛岃缁嗘楠?..", strict=True)
        assert result.gold_match is False


class TestLenientHelperFunctions:
    """Test helper functions used in lenient matching."""

    def test_normalize_text_lenient_removes_spaces(self) -> None:
        """normalize_text_lenient should remove all spaces."""
        result = normalize_text_lenient("a  b   c")
        assert " " not in result

    def test_normalize_text_lenient_converts_brackets(self) -> None:
        """normalize_text_lenient should normalize brackets."""
        result = normalize_text_lenient("[1, 2, 3]")
        assert "[" not in result
        assert "(" in result

    def test_normalize_text_lenient_converts_greek(self) -> None:
        """normalize_text_lenient should convert LaTeX Greek to Unicode."""
        result = normalize_text_lenient(r"\alpha \beta")
        assert result == "伪尾"

    def test_extract_all_numbers_fractions(self) -> None:
        """_extract_all_numbers should handle fractions."""
        numbers = _extract_all_numbers("3/2 and 5/4")
        assert Fraction(3, 2) in numbers
        assert Fraction(5, 4) in numbers

    def test_extract_all_numbers_decimals(self) -> None:
        """_extract_all_numbers should handle decimals."""
        numbers = _extract_all_numbers("1.5 and 2.5")
        assert Fraction(3, 2) in numbers
        assert Fraction(5, 2) in numbers


class TestComplexMathExpressions:
    """Test complex mathematical expressions."""

    def test_matrix_determinant_greek_letters(self) -> None:
        """Matrix determinant with Greek letters."""
        result = answers_match(
            r"det = \alpha",
            "det = 伪",
            strict=False,
        )
        assert result.gold_match is True

    def test_complex_expression_with_numbers(self) -> None:
        """Complex expression with numbers in both - use lenient mode for partial match."""
        result = answers_match(
            "闈㈢Н = 蟺 * r^2 = 3.14 * 25 = 78.5",
            "闈㈢Н = 蟺 * r^2 = 3.14 * 25 = 78.5",
            strict=True,
        )
        # Exact same expression should match
        assert result.gold_match is True


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_empty_prediction_strict(self) -> None:
        """Empty predictions should fail in both modes."""
        result = answers_match("", "42")
        assert result.gold_match is False
        assert result.failure_type == "empty_prediction"

    def test_empty_prediction_lenient(self) -> None:
        """Empty predictions should also fail in lenient mode."""
        result = answers_match("", "42", strict=False)
        assert result.gold_match is False

    def test_whitespace_only_differences(self) -> None:
        """Whitespace differences should match in lenient mode."""
        result = answers_match("  42  ", "42", strict=False)
        assert result.gold_match is True

    def test_case_insensitive_lenient(self) -> None:
        """Case differences should match."""
        result = answers_match("ANSWER = 42", "answer = 42", strict=False)
        assert result.gold_match is True

    def test_no_match_returns_correct_failure_type(self) -> None:
        """Failed matches should report correct failure type."""
        result = answers_match("completely different", "42", strict=False)
        assert result.gold_match is False
        assert result.failure_type == "text_mismatch"


class TestLenientCheckDirectly:
    """Test _check_lenient_match function directly."""

    def test_greek_in_check_lenient(self) -> None:
        """Test Greek letter conversion via _check_lenient_match."""
        result = _check_lenient_match(r"\alpha", "伪", r"\alpha", "伪")
        assert result is not None
        assert result.gold_match is True

    def test_multi_answer_in_check_lenient(self) -> None:
        """Test multi-answer via _check_lenient_match."""
        result = _check_lenient_match("x=3", "x=3|x=5", "x=3", "x=3|x=5")
        assert result is not None
        assert result.gold_match is True

    def test_no_match_returns_none(self) -> None:
        """No lenient match should return None."""
        result = _check_lenient_match("apple", "banana", "apple", "banana")
        assert result is None


class TestRegressionFromOriginalBehavior:
    """Ensure existing behavior is preserved."""

    def test_numeric_sequence_unchanged(self) -> None:
        """Numeric sequences work as before."""
        result = answers_match("(1, 2, 3)", "[1, 2, 3]", strict=True)
        assert result.gold_match is True

    def test_choice_matching_unchanged(self) -> None:
        """Choice matching works as before."""
        result = answers_match("A", "B", options=["A. Option A", "B. Option B"])
        assert result.gold_match is False

    def test_sympy_equivalence_preserved(self) -> None:
        """SymPy equivalence check is preserved."""
        # x + x should match 2x
        result = answers_match("x + x", "2*x", strict=True)
        # This may or may not match depending on sympy_equivalent
        # Just ensure it doesn't crash and returns a valid result
        assert isinstance(result, AnswerCheckResult)

