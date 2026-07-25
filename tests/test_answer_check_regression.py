from agent_core.answer_check import extract_answer


def test_multi_part_answer_keeps_every_part() -> None:
    answer = "1. 最优解(3,3/2)\n2. 最优值21"
    extracted = extract_answer(answer)
    assert "最优解" in extracted
    assert "最优值" in extracted


def test_descriptive_answer_with_numbers_is_not_reduced_to_last_number() -> None:
    answer = "μ=2.5时x=0不稳定，x=0.6稳定"
    extracted = extract_answer(answer)
    assert extracted not in {"0", "0.6"}
    assert "不稳定" in extracted
    assert "稳定" in extracted
