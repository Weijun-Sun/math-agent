from math_agent.agent_algorithms.openai_math.nodes.extract import (
    _complete_marked_response,
    _extract_marked_fields,
)


FIELDS = {
    "problem_type": "Discrete Mathematics",
    "subfield_candidates": "1. Combinatorics",
    "variables": "n",
    "conditions": "n >= 2",
    "hard_constraints": "n is an integer",
    "target": "Find N(n)",
    "domain": "integer",
    "answer_type": "number",
}


def _body(markers: dict[str, tuple[str, str]], *, paired: bool) -> str:
    chunks = []
    for field, (start, end) in markers.items():
        if paired:
            chunks.append(f"{start}\n{FIELDS[field]}\n{end}")
        else:
            chunks.append(f"{start}\n{FIELDS[field]}")
    return "\n".join(chunks)


def test_single_header_protocol() -> None:
    from math_agent.agent_algorithms.openai_math.prompts import PROBLEM_EXTRACTION_MARKERS

    data, missing = _extract_marked_fields(_body(PROBLEM_EXTRACTION_MARKERS, paired=False))
    assert data == FIELDS
    assert missing == []


def test_short_paired_protocol() -> None:
    from math_agent.agent_algorithms.openai_math.prompts import PROBLEM_EXTRACTION_PAIRED_MARKERS

    data, missing = _extract_marked_fields(_body(PROBLEM_EXTRACTION_PAIRED_MARKERS, paired=True))
    assert data == FIELDS
    assert missing == []


def test_legacy_begin_end_protocol() -> None:
    from math_agent.agent_algorithms.openai_math.prompts import PROBLEM_EXTRACTION_LEGACY_MARKERS

    data, missing = _extract_marked_fields(_body(PROBLEM_EXTRACTION_LEGACY_MARKERS, paired=True))
    assert data == FIELDS
    assert missing == []


def test_duplicate_one_field_does_not_discard_canonical_fields() -> None:
    from math_agent.agent_algorithms.openai_math.prompts import PROBLEM_EXTRACTION_MARKERS

    text = _body(PROBLEM_EXTRACTION_MARKERS, paired=False) + "\n[[ANSWER_TYPE]]"
    data, missing = _extract_marked_fields(text)
    assert data == FIELDS
    assert missing == []


def test_prefilled_type_is_completed_before_parsing() -> None:
    from math_agent.agent_algorithms.openai_math.prompts import PROBLEM_EXTRACTION_MARKERS

    body = _body(PROBLEM_EXTRACTION_MARKERS, paired=False)
    body = body.removeprefix("[[TYPE]]\n")
    data, missing = _extract_marked_fields(_complete_marked_response(body))
    assert data == FIELDS
    assert missing == []
