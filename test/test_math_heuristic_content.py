import json
from copy import deepcopy
from pathlib import Path

from math_agent.agent_ability.math_heuristics.router import KeywordIndex, LIBRARY


def test_background_topics_and_algebraic_residual_do_not_trigger_regression():
    router = KeywordIndex()
    for text in (
        "The player works in a regression laboratory; add the printed integers.",
        "An algebraic residual remains after substituting a candidate root.",
    ):
        assert not any(hit["name"] == "regression-projection" for hit in router.search(text)["selected"])
    text = "In a regression laboratory, estimate a coefficient by least squares."
    assert router.search(text)["selected"][0]["name"] == "regression-projection"


def test_method_cards_have_auditable_sources_and_no_answer_fields():
    root = Path(__file__).resolve().parents[1]
    annotations = json.loads((root / "experiment/math_heuristic_annotations.json").read_text(encoding="utf-8"))
    cards = json.loads(LIBRARY.read_text(encoding="utf-8"))
    supported = {name for item in annotations["problems"] for name in item["methods"]}
    assert len(annotations["problems"]) == 112
    assert all(card["name"] in supported for card in cards)
    for card in cards:
        assert not set(card) & {"idx", "ground_truth", "answer", "problem", "solution", "steps"}
        assert card["idea"] and card["caution"] and card["questions"]
        assert len(card["idea"] + card["caution"] + "".join(card["questions"])) <= 750


def test_method_body_cannot_change_the_keyword_route():
    cards = json.loads(LIBRARY.read_text(encoding="utf-8"))
    changed = deepcopy(cards)
    for card in changed:
        card.update(idea="least squares " * 100,
                    questions=["Hamiltonian path " * 100],
                    caution="finite field " * 100)
    before, after = KeywordIndex(cards), KeywordIndex(changed)
    for text in ("Compute 7+8.", "Find a least squares coefficient.",
                 "Count Hamiltonian paths on a narrow grid."):
        assert before.search(text) == after.search(text)
