from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
import unittest

from math_agent.agent_algorithms.openai_math.nodes.proof_precheck import proof_precheck_node
from math_agent.agent_algorithms.openai_math.nodes.proof_verify import proof_verify_node
from math_agent.agent_algorithms.openai_math.proof.formatter import compile_verified_proof
from math_agent.agent_algorithms.openai_math.proof.models import proof_parts_from_conclusions
from math_agent.knowledge.skills.registry import DEFAULT_SKILL_REGISTRY, resolve_skill_cards
from math_agent.knowledge.taxonomy.competition_categories import (
    classify_competition_category,
    competition_category_for_subject,
)
from math_agent.knowledge.taxonomy.router_taxonomy import classify_subfield, classify_subject
from math_agent.schemas.model_response_adapter import ModelResponse


ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "eval_datasets" / "imo_2025_skill_regression.jsonl"
MULTILINGUAL_DATASET = ROOT / "data" / "eval_datasets" / "olympiad_multilingual_route_regression.jsonl"
SOURCE_MANIFEST = ROOT / "data" / "eval_datasets" / "olympiad_source_adaptation_manifest.jsonl"


def _rows() -> list[dict[str, object]]:
    return [
        json.loads(line)
        for line in DATASET.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _jsonl(path: Path) -> list[dict[str, object]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


class _VerifierAgent:
    config = SimpleNamespace(max_tokens=4096)

    def openai_proof_verifier_agent(self, prompt: str, **_: object) -> ModelResponse:
        assert "depends_on" in prompt
        return ModelResponse(
            content=json.dumps(
                {
                    "verdict": "correct",
                    "verification_report": {
                        "summary": "all dependencies and targets verified",
                        "critical_errors": [],
                        "gaps": [],
                    },
                    "repair_hints": "",
                },
                ensure_ascii=False,
            ),
            finish_reason="stop",
        )


class _PartialVerifierAgent:
    config = SimpleNamespace(max_tokens=4096)

    def openai_proof_verifier_agent(self, prompt: str, **_: object) -> ModelResponse:
        assert "lemma_verdicts" in prompt
        return ModelResponse(
            content=json.dumps(
                {
                    "lemma_verdicts": [
                        {
                            "conclusion_id": "lemma_1",
                            "verdict": "correct",
                            "critical_errors": [],
                            "gaps": [],
                        },
                        {
                            "conclusion_id": "final",
                            "verdict": "wrong",
                            "critical_errors": [],
                            "gaps": [{"location": "final", "issue": "target not closed"}],
                        },
                    ],
                    "verification_report": {
                        "summary": "one reusable lemma, incomplete final reduction",
                        "critical_errors": [],
                        "gaps": [{"location": "final", "issue": "target not closed"}],
                    },
                    "completeness_level": "partial",
                    "verdict": "wrong",
                    "repair_hints": "Keep lemma_1 and repair only final.",
                },
                ensure_ascii=False,
            ),
            finish_reason="stop",
        )


class OlympiadSkillAdaptationTests(unittest.TestCase):
    def test_imo_2025_six_problem_routes(self) -> None:
        rows = _rows()
        self.assertEqual(len(rows), 6)
        self.assertEqual({row["official_shortlist_id"] for row in rows}, {"C1", "G4", "N7", "N3", "A3", "C8"})
        for row in rows:
            problem = str(row["problem"])
            subject = classify_subject(problem)
            subfield = classify_subfield(problem, subject)
            category = classify_competition_category(problem, subject)
            with self.subTest(idx=row["idx"]):
                self.assertEqual(subject, row["expected_subject"])
                self.assertEqual(subfield, row["expected_subfield"])
                self.assertEqual(category, row["expected_competition_category"])

    def test_elementary_geometry_is_not_mislabeled_as_differential_geometry(self) -> None:
        self.assertEqual(competition_category_for_subject("geometry"), "非基础及进阶课程")
        self.assertEqual(competition_category_for_subject("number_theory"), "离散数学")

    def test_multilingual_olympiad_routes_use_structural_signals(self) -> None:
        rows = _jsonl(MULTILINGUAL_DATASET)
        self.assertEqual({row["language"] for row in rows}, {"es", "fr", "de", "pt"})
        for row in rows:
            problem = str(row["problem"])
            subject = classify_subject(problem)
            subfield = classify_subfield(problem, subject)
            category = classify_competition_category(problem, subject)
            with self.subTest(case=row["id"]):
                self.assertEqual(subject, row["expected_subject"])
                self.assertEqual(subfield, row["expected_subfield"])
                self.assertEqual(category, row["expected_competition_category"])

    def test_runtime_compaction_selects_the_intended_olympiad_topic(self) -> None:
        for row in _rows():
            problem = str(row["problem"])
            cards = resolve_skill_cards(
                str(row["expected_subject"]),
                str(row["expected_subfield"]),
                str(row["expected_competition_category"]),
                problem=problem,
            )
            with self.subTest(idx=row["idx"]):
                self.assertTrue(cards)
                active_topics = [
                    topic.get("topic")
                    for card in cards
                    for topic in card.get("active_topics", [])
                    if isinstance(topic, dict)
                ]
                if row["expected_subfield"] == "olympiad_euclidean_geometry":
                    self.assertIn("olympiad-euclidean-geometry", active_topics)
                elif row["expected_subfield"] == "olympiad_game_strategy":
                    self.assertIn("olympiad-game-strategy", active_topics)
                elif row["expected_subfield"] == "discrete_combinatorial_counting":
                    self.assertIn("discrete_combinatorial_counting", active_topics)
                elif row["expected_subfield"] == "discrete_number_theory_crypto":
                    self.assertIn("discrete_number_theory_crypto", active_topics)

    def test_public_corpora_are_provenance_not_runtime_dependencies(self) -> None:
        for skill_name in ("discrete_mathematics", "advanced_mathematics_topics"):
            card = DEFAULT_SKILL_REGISTRY.get(skill_name)
            self.assertIsNotNone(card)
            provenance = card["upstream_provenance"]
            self.assertFalse(provenance["runtime_dependency"])
            serialized = json.dumps(provenance, ensure_ascii=False)
            self.assertNotIn("C:\\\\Users", serialized)
            self.assertNotIn(".pdf", serialized.lower())
            self.assertIn("IMO-Steps", serialized)
            self.assertIn("FIMO", serialized)
            self.assertIn("Tencent IMO-Lemmas", serialized)
            self.assertIn("Superhuman Reasoning IMO Bench", serialized)
            self.assertIn("MathNet", serialized)

    def test_source_manifest_enforces_no_runtime_answer_lookup(self) -> None:
        rows = _jsonl(SOURCE_MANIFEST)
        self.assertEqual(
            {row["source_id"] for row in rows},
            {
                "google-deepmind/superhuman:imobench",
                "Tencent-IMO/IMO-Lemmas",
                "ShadenA/MathNet",
            },
        )
        for row in rows:
            self.assertFalse(row["runtime_dependency"])
            self.assertTrue(row["prohibited_use"])
        deepmind = next(row for row in rows if row["source_id"] == "google-deepmind/superhuman:imobench")
        self.assertIn("answerbench_v2", deepmind["accepted_assets"])
        self.assertIn("proofbench_v2", deepmind["accepted_assets"])
        self.assertIn("deprecated answerbench or proofbench", deepmind["prohibited_use"])

    def test_olympiad_policy_requires_missing_visual_and_retrieval_guards(self) -> None:
        for relative in (
            "math_agent/knowledge/skills/cards/discrete_mathematics/references/olympiad_evaluation_policy.md",
            "math_agent/knowledge/skills/cards/advanced_mathematics_topics/references/olympiad_evaluation_policy.md",
        ):
            text = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn("complete", text)
            self.assertIn("partial", text)
            self.assertIn("final", text)
            self.assertRegex(text, r"图像|多模态")
            self.assertRegex(text, r"检索|RAG")
            self.assertRegex(text, r"污染|同源")

    def test_proof_parts_preserve_explicit_dependency_ids(self) -> None:
        parts = proof_parts_from_conclusions(
            [
                {
                    "part_id": 1,
                    "conclusion_id": "lemma_1",
                    "statement": "A",
                    "proof": "A follows from the stated hypotheses by a complete argument.",
                    "depends_on": [],
                },
                {
                    "part_id": 2,
                    "conclusion_id": "final",
                    "statement": "T",
                    "proof": "Combining lemma_1 with the final reduction proves the target.",
                    "depends_on": ["lemma_1"],
                },
            ]
        )
        self.assertEqual([part.conclusion_id for part in parts], ["lemma_1", "final"])
        self.assertEqual(parts[1].depends_on, ["lemma_1"])

    def test_proof_precheck_accepts_dag_and_rejects_forward_reference(self) -> None:
        valid = {
            "problem": "Prove T.",
            "solve_state": {
                "parsed": {"target": "T", "answer_type": "proof"},
                "proof_submissions": [
                    {
                        "conclusion_id": "lemma_1",
                        "statement": "A",
                        "proof": "Using the hypotheses, we establish A with all boundary cases included.",
                        "depends_on": [],
                    },
                    {
                        "conclusion_id": "final",
                        "statement": "T",
                        "proof": "Apply lemma_1 and the stated reduction to obtain T in every allowed case.",
                        "depends_on": ["lemma_1"],
                    },
                ],
            },
        }
        result = proof_precheck_node(None, valid)
        self.assertTrue(result["solve_state"]["proof_precheck"]["passed"])

        invalid = json.loads(json.dumps(valid))
        invalid["solve_state"]["proof_submissions"][0]["depends_on"] = ["final"]
        result = proof_precheck_node(None, invalid)
        self.assertFalse(result["solve_state"]["proof_precheck"]["passed"])
        issues = result["solve_state"]["proof_precheck"]["issues"]
        self.assertTrue(any("earlier conclusion" in issue["issue"] for issue in issues))

    def test_proof_verifier_commits_stable_ids_and_dependencies(self) -> None:
        state = {
            "problem": "Prove T.",
            "solve_state": {
                "proof_submissions": [
                    {
                        "part_id": 1,
                        "conclusion_id": "lemma_1",
                        "statement": "A",
                        "proof": "A follows from the hypotheses after checking the exceptional case.",
                        "depends_on": [],
                    },
                    {
                        "part_id": 2,
                        "conclusion_id": "final",
                        "statement": "T",
                        "proof": "The final reduction and lemma_1 together prove T without extra assumptions.",
                        "depends_on": ["lemma_1"],
                    },
                ]
            },
        }
        result = proof_verify_node(_VerifierAgent(), state)
        solve_state = result["solve_state"]
        self.assertTrue(solve_state["proof_verification_report"]["passed"])
        self.assertEqual(set(solve_state["verified_conclusions"]), {"lemma_1", "final"})
        self.assertEqual(solve_state["verified_conclusions"]["final"]["depends_on"], ["lemma_1"])
        compiled = compile_verified_proof(solve_state["verified_conclusions"].values())
        self.assertTrue(compiled["answer_valid"])
        self.assertEqual(compiled["dependency_order"], ["lemma_1", "final"])
        self.assertIn("[lemma_1]", compiled["answer"])
        self.assertIn("[final]", compiled["answer"])

    def test_partial_verification_preserves_only_independently_valid_lemmas(self) -> None:
        state = {
            "problem": "Prove T.",
            "solve_state": {
                "proof_submissions": [
                    {
                        "part_id": 1,
                        "conclusion_id": "lemma_1",
                        "statement": "A",
                        "proof": "A follows from the hypotheses after a complete boundary check.",
                        "depends_on": [],
                    },
                    {
                        "part_id": 2,
                        "conclusion_id": "final",
                        "statement": "T",
                        "proof": "This draft claims that lemma_1 immediately proves T.",
                        "depends_on": ["lemma_1"],
                    },
                ]
            },
        }
        result = proof_verify_node(_PartialVerifierAgent(), state)
        solve_state = result["solve_state"]
        report = solve_state["proof_verification_report"]
        self.assertFalse(report["passed"])
        self.assertEqual(report["completeness_level"], "partial")
        self.assertEqual(set(solve_state["verified_conclusions"]), {"lemma_1"})
        self.assertEqual(set(solve_state["failed_conclusions"]), {"final"})
        compiled = compile_verified_proof(solve_state["verified_conclusions"].values())
        self.assertFalse(compiled["answer_valid"])
        self.assertEqual(compiled["answer"], "UNKNOWN")

    def test_verifier_rejects_empty_submission_even_if_model_says_correct(self) -> None:
        result = proof_verify_node(
            _VerifierAgent(),
            {"problem": "Prove T.", "solve_state": {"proof_submissions": []}},
        )
        self.assertFalse(result["solve_state"]["proof_verification_report"]["passed"])


if __name__ == "__main__":
    unittest.main()
