from __future__ import annotations

from math_agent.agent_algorithms.generation_guard import inspect_generation


def test_length_truncation_removes_incomplete_tail_and_reports_character_delta() -> None:
    text = (
        "The model has 60 vertices and must count every valid Hamiltonian path. "
        "The exact finite count is the remaining task. "
        "The next step is to preserve direction on"
    )

    report = inspect_generation(text, finish_reason="length")

    assert report["clean_prefix"] == (
        "The model has 60 vertices and must count every valid Hamiltonian path. "
        "The exact finite count is the remaining task."
    )
    assert report["clean_prefix_chars"] < report["original_chars"]
    assert report["removed_chars"] > 0
    assert report["clean_reason"] == "incomplete_truncated_tail"
    assert report["usable_as_history"] is True


def test_repeated_sentence_block_keeps_first_copy_and_removes_later_copies() -> None:
    first = "The transfer matrix records the exact number of valid paths."
    repeated = "The recurrence gives the count after processing each column."
    text = f"{first}\n{repeated}\n{repeated}\n{repeated}\n"

    report = inspect_generation(text, finish_reason="length")

    assert report["clean_prefix"].count(repeated) == 1
    assert report["clean_prefix"].startswith(first)
    assert report["clean_prefix_chars"] < report["original_chars"]
    assert report["generation_degenerated"] is True


def test_length_drops_last_sentence_even_if_truncation_lands_on_punctuation() -> None:
    text = "The model is complete. The exact count remains to be computed."

    report = inspect_generation(text, finish_reason="length")

    assert report["clean_prefix"] == "The model is complete."
    assert report["clean_prefix_chars"] < report["original_chars"]
    assert report["removed_chars"] > 0


def test_stop_preserves_complete_answer_text() -> None:
    text = "The path uses a finite transfer-matrix recurrence."

    report = inspect_generation(text, finish_reason="stop")

    assert report["clean_prefix"] == text
    assert report["removed_chars"] == 0


def test_chinese_sentence_boundary_without_spaces_survives_truncation_cleanup() -> None:
    report = inspect_generation("题意与变量范围已经确认。接下来需要计算", finish_reason="length")

    assert report["clean_prefix"] == "题意与变量范围已经确认。"
    assert report["clean_prefix_chars"] > 0
    assert report["removed_chars"] > 0


def test_truncated_text_without_a_safe_boundary_is_not_discarded() -> None:
    text = "The finite model preserves every required boundary and then leaves an unclosed formula x = (a + b"
    report = inspect_generation(text, finish_reason="length")

    assert report["clean_prefix"] == text
    assert report["clean_prefix_chars"] > 0
    assert report["usable_as_history"] is True


def test_adjacent_repeated_chinese_sentence_is_removed() -> None:
    sentence = "模型按原题的完整范围统计所有满足条件的有序路径，并严格保留起点终点与方向约束。"
    report = inspect_generation(f"{sentence}{sentence}", finish_reason="stop")

    assert report["generation_degenerated"] is True
    assert report["clean_prefix"] == sentence
    assert report["removed_chars"] == len(sentence)
