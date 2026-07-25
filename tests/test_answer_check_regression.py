from math_agent.verification.answer_check import extract_answer


def test_multi_part_answer_keeps_every_part() -> None:
    answer = "1. 鏈€浼樿В(3,3/2)\n2. 鏈€浼樺€?1"
    extracted = extract_answer(answer)
    assert "鏈€浼樿В" in extracted
    assert "鏈€浼樺€? in extracted


def test_descriptive_answer_with_numbers_is_not_reduced_to_last_number() -> None:
    answer = "渭=2.5鏃秞=0涓嶇ǔ瀹氾紝x=0.6绋冲畾"
    extracted = extract_answer(answer)
    assert extracted not in {"0", "0.6"}
    assert "涓嶇ǔ瀹? in extracted
    assert "绋冲畾" in extracted

