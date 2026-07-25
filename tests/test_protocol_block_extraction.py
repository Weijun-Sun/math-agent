"""Tests for [[ANSWER_BEGIN]]...[[ANSWER_END]] protocol block extraction."""

import pytest

from math_agent.verification.answer_check import (
    extract_answer,
    extract_protocol_block_content,
    normalize_text,
)


class TestProtocolBlockExtraction:
    """Test protocol block content extraction."""

    def test_simple_protocol_block(self) -> None:
        """Simple protocol block without PART markers."""
        text = """Some reasoning text here.
[[ANSWER_BEGIN]]R鏄瓑浠峰叧绯籟[ANSWER_END]]
More text after."""
        result = extract_protocol_block_content(text)
        assert result == "R鏄瓑浠峰叧绯?

    def test_multi_part_protocol_block(self) -> None:
        """Protocol block with multiple [[PART_N]] sections."""
        text = """[[ANSWER_BEGIN]][[PART_1]]R鏄瓑浠峰叧绯籟[PART_2]]绛変环绫讳负{0,2,4,6}鍜寋1,3,5,7}[[ANSWER_END]]"""
        result = extract_protocol_block_content(text)
        assert result == "R鏄瓑浠峰叧绯籠n绛変环绫讳负{0,2,4,6}鍜寋1,3,5,7}"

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
        text = "[[answer_begin]]R鏄瓑浠峰叧绯籟[answer_end]]"
        result = extract_protocol_block_content(text)
        assert result == "R鏄瓑浠峰叧绯?

    def test_protocol_block_with_whitespace(self) -> None:
        """Protocol block with extra whitespace is handled."""
        text = """
        [[ANSWER_BEGIN]]
        
        R鏄瓑浠峰叧绯?
        
        [[ANSWER_END]]
        """
        result = extract_protocol_block_content(text)
        assert result == "R鏄瓑浠峰叧绯?


class TestExtractAnswerPrefersProtocol:
    """Test that extract_answer prioritizes protocol block content."""

    def test_protocol_before_last_line(self) -> None:
        """Protocol block content is preferred over last line."""
        text = """This is reasoning text.
More reasoning.
[[ANSWER_BEGIN]]R鏄瓑浠峰叧绯籟[ANSWER_END]]
Last line that should not be extracted."""
        result = extract_answer(text)
        assert result == "R鏄瓑浠峰叧绯?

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
        text = """鎺ㄧ悊杩囩▼...
[[ANSWER_BEGIN]][[PART_1]]R鏄瓑浠峰叧绯籟[PART_2]]绛変环绫绘槸012346鍜?357[[ANSWER_END]]
This is the last line."""
        result = extract_answer(text)
        # The multi-part content should be extracted and joined
        assert "R鏄瓑浠峰叧绯? in result
        assert "绛変环绫绘槸012346鍜?357" in result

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
        text = """鏄瓑浠峰叧绯伙紝绛変环绫讳负{0,2,4,6}鍜寋1,3,5,7}銆?
    
    [[ANSWER_BEGIN]]
    R鏄瓑浠峰叧绯伙紝绛変环绫绘槸012346鍜?357
    [[ANSWER_END]]
    
    缁忚繃璁＄畻锛岀‘瀹氳В... (鎺ㄧ悊鐗囨娉勬紡)"""
        result = extract_answer(text)
        # Should extract the protocol block content, not the reasoning
        # Note: commas are removed by normalize_text
        assert result == "R鏄瓑浠峰叧绯荤瓑浠风被鏄?12346鍜?357"
        # The result should NOT contain "鎺ㄧ悊"
        assert "鎺ㄧ悊" not in result

    def test_idx_308_like_case(self) -> None:
        """idx=308 case: no protocol block, reasoning fragment is unavoidable."""
        text = """Step 2: Assign vertices...

缁х画鎺ㄧ悊...

鏈€鍚庝竴涓帹鐞嗘楠ゃ€?""
        result = extract_answer(text)
        # No protocol block available, so last line is extracted
        assert "鎺ㄧ悊" in result or "鏈€鍚庝竴涓? in result

    def test_multi_question_with_protocol(self) -> None:
        """Multi-question answer with protocol block."""
        text = """绗竴闂拰绗簩闂殑瑙ｇ瓟...
    
    [[ANSWER_BEGIN]][[PART_1]]R鏄瓑浠峰叧绯籟[PART_2]]绛変环绫绘槸012346鍜?357[[ANSWER_END]]
    
    涓棿鎺ㄧ悊杩囩▼...
    
    鏈€鍚庣殑鎺ㄧ悊銆?""
        result = extract_answer(text)
        # Should have both parts
        assert "R鏄瓑浠峰叧绯? in result
        assert "绛変环绫绘槸012346鍜?357" in result
        # Should NOT have the reasoning
        assert "鎺ㄧ悊" not in result


class TestProtocolBlockVsReasoningFragments:
    """Test that protocol blocks correctly override reasoning fragments."""

    def test_reasoning_in_last_line_is_ignored(self) -> None:
        """When protocol block exists, reasoning in last line is ignored."""
        text = """
Some reasoning steps...

[[ANSWER_BEGIN]]鏈€缁堢瓟妗圼[ANSWER_END]]

鏈€鍚庣殑鎺ㄧ悊姝ラ锛屼笉搴旇琚彁鍙栥€?
"""
        result = extract_answer(text)
        assert result == "鏈€缁堢瓟妗?
        assert "鎺ㄧ悊" not in result

    def test_complex_reasoning_with_protocol(self) -> None:
        """Complex multi-line reasoning with protocol block."""
        text = """
缁忚繃璇︾粏鍒嗘瀽...

鎴戜滑寰楀嚭浠ヤ笅缁撹锛?

[[ANSWER_BEGIN]]
R鏄瓑浠峰叧绯?
绛変环绫讳负012346鍜?357
[[ANSWER_END]]

楠岃瘉杩囩▼锛?
1. 妫€鏌ヨ嚜鍙嶆€?
2. 妫€鏌ュ绉版€?
3. 妫€鏌ヤ紶閫掓€?

杩欐槸鏈€鍚庣殑楠岃瘉姝ラ銆?
"""
        result = extract_answer(text)
        # Should extract from protocol block, not reasoning
        assert "R鏄瓑浠峰叧绯? in result
        assert "绛変环绫讳负012346鍜?357" in result
        assert "楠岃瘉" not in result

