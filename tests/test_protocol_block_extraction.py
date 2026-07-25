"""Tests for [[ANSWER_BEGIN]]...[[ANSWER_END]] protocol block extraction."""

import pytest

from agent_core.answer_check import (
    extract_answer,
    extract_protocol_block_content,
    normalize_text,
)


class TestProtocolBlockExtraction:
    """Test protocol block content extraction."""

    def test_simple_protocol_block(self) -> None:
        """Simple protocol block without PART markers."""
        text = """Some reasoning text here.
[[ANSWER_BEGIN]]R是等价关系[[ANSWER_END]]
More text after."""
        result = extract_protocol_block_content(text)
        assert result == "R是等价关系"

    def test_multi_part_protocol_block(self) -> None:
        """Protocol block with multiple [[PART_N]] sections."""
        text = """[[ANSWER_BEGIN]][[PART_1]]R是等价关系[[PART_2]]等价类为{0,2,4,6}和{1,3,5,7}[[ANSWER_END]]"""
        result = extract_protocol_block_content(text)
        assert result == "R是等价关系\n等价类为{0,2,4,6}和{1,3,5,7}"

    def test_no_protocol_block(self) -> None:
        """Text without protocol block returns None."""
        text = "This is just regular text without any protocol markers."
        result = extract_protocol_block_content(text)
        assert result is None

    def test_empty_protocol_block(self) -> None:
        """Empty protocol block returns None."""
        text = "[[ANSWER_BEGIN]][[ANSWER_END]]"
        result = extract_protocol_block_content(text)
        assert result is None

    def test_case_insensitive(self) -> None:
        """Protocol markers are case insensitive."""
        text = "[[answer_begin]]R是等价关系[[answer_end]]"
        result = extract_protocol_block_content(text)
        assert result == "R是等价关系"

    def test_protocol_block_with_whitespace(self) -> None:
        """Protocol block with extra whitespace is handled."""
        text = """
        [[ANSWER_BEGIN]]
        
        R是等价关系
        
        [[ANSWER_END]]
        """
        result = extract_protocol_block_content(text)
        assert result == "R是等价关系"


class TestExtractAnswerPrefersProtocol:
    """Test that extract_answer prioritizes protocol block content."""

    def test_protocol_before_last_line(self) -> None:
        """Protocol block content is preferred over last line."""
        text = """This is reasoning text.
More reasoning.
[[ANSWER_BEGIN]]R是等价关系[[ANSWER_END]]
Last line that should not be extracted."""
        result = extract_answer(text)
        assert result == "R是等价关系"

    def test_protocol_before_numbered_parts(self) -> None:
        """Protocol block content is preferred over numbered parts."""
        text = """1. First part
2. Second part
[[ANSWER_BEGIN]]The final answer[[ANSWER_END]]
3. Third part"""
        result = extract_answer(text)
        assert result == "The final answer"

    def test_multi_part_protocol_before_last_line(self) -> None:
        """Multi-part protocol block is preferred over last line."""
        text = """推理过程...
[[ANSWER_BEGIN]][[PART_1]]R是等价关系[[PART_2]]等价类是012346和1357[[ANSWER_END]]
This is the last line."""
        result = extract_answer(text)
        # The multi-part content should be extracted and joined
        assert "R是等价关系" in result
        assert "等价类是012346和1357" in result

    def test_no_protocol_falls_back_to_last_line(self) -> None:
        """Without protocol block, falls back to last line."""
        text = """This is some reasoning.
And more reasoning.
The final answer is 42"""
        result = extract_answer(text)
        # Note: normalize_text strips trailing punctuation
        assert result == "The final answer is 42"

    def test_protocol_with_boxed(self) -> None:
        """Protocol block content is preferred over boxed content."""
        text = """The answer is $\\boxed{42}$.
[[ANSWER_BEGIN]]The correct answer is 43[[ANSWER_END]]"""
        result = extract_answer(text)
        # Protocol block should take priority
        assert "43" in result

    def test_protocol_with_final_answer_pattern(self) -> None:
        """Protocol block is preferred over FINAL_ANSWER pattern."""
        text = """FINAL_ANSWER: 42
[[ANSWER_BEGIN]]43[[ANSWER_END]]"""
        result = extract_answer(text)
        # Protocol block should take priority
        assert result == "43"


class TestRegressionFromTaskDescription:
    """Regression tests based on the task description examples."""

    def test_idx_306_like_case(self) -> None:
        """idx=306 case: protocol block should be extracted correctly."""
        text = """是等价关系，等价类为{0,2,4,6}和{1,3,5,7}。
    
    [[ANSWER_BEGIN]]
    R是等价关系，等价类是012346和1357
    [[ANSWER_END]]
    
    经过计算，确定解... (推理片段泄漏)"""
        result = extract_answer(text)
        # Should extract the protocol block content, not the reasoning
        # Note: commas are removed by normalize_text
        assert result == "R是等价关系等价类是012346和1357"
        # The result should NOT contain "推理"
        assert "推理" not in result

    def test_idx_308_like_case(self) -> None:
        """idx=308 case: no protocol block, reasoning fragment is unavoidable."""
        text = """Step 2: Assign vertices...

继续推理...

最后一个推理步骤。"""
        result = extract_answer(text)
        # No protocol block available, so last line is extracted
        assert "推理" in result or "最后一个" in result

    def test_multi_question_with_protocol(self) -> None:
        """Multi-question answer with protocol block."""
        text = """第一问和第二问的解答...
    
    [[ANSWER_BEGIN]][[PART_1]]R是等价关系[[PART_2]]等价类是012346和1357[[ANSWER_END]]
    
    中间推理过程...
    
    最后的推理。"""
        result = extract_answer(text)
        # Should have both parts
        assert "R是等价关系" in result
        assert "等价类是012346和1357" in result
        # Should NOT have the reasoning
        assert "推理" not in result


class TestProtocolBlockVsReasoningFragments:
    """Test that protocol blocks correctly override reasoning fragments."""

    def test_reasoning_in_last_line_is_ignored(self) -> None:
        """When protocol block exists, reasoning in last line is ignored."""
        text = """
Some reasoning steps...

[[ANSWER_BEGIN]]最终答案[[ANSWER_END]]

最后的推理步骤，不应该被提取。
"""
        result = extract_answer(text)
        assert result == "最终答案"
        assert "推理" not in result

    def test_complex_reasoning_with_protocol(self) -> None:
        """Complex multi-line reasoning with protocol block."""
        text = """
经过详细分析...

我们得出以下结论：

[[ANSWER_BEGIN]]
R是等价关系
等价类为012346和1357
[[ANSWER_END]]

验证过程：
1. 检查自反性
2. 检查对称性
3. 检查传递性

这是最后的验证步骤。
"""
        result = extract_answer(text)
        # Should extract from protocol block, not reasoning
        assert "R是等价关系" in result
        assert "等价类为012346和1357" in result
        assert "验证" not in result
