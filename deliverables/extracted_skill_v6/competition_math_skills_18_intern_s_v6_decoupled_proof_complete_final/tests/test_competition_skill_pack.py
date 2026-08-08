from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from math_agent.knowledge.skills import DEFAULT_SKILL_REGISTRY, resolve_skill_cards
from math_agent.knowledge.taxonomy.competition_categories import (
    COMPETITION_CATEGORIES,
    classify_competition_category,
)


REPO_ROOT = Path(__file__).resolve().parents[1]
CARD_ROOT = REPO_ROOT / "math_agent" / "knowledge" / "skills" / "cards"
MANIFEST_PATH = CARD_ROOT / "competition_skill_manifest.json"
ROUTER_GOLD_PATH = REPO_ROOT / "data" / "eval_datasets" / "competition_skill_router_gold.jsonl"


ROUTE_CASES = {
    "离散数学": ("discrete_math", "discrete_graphs_networks", "discrete_mathematics"),
    "数值分析": ("numerical_analysis", "numerical_analysis", "numerical_analysis"),
    "测度积分": ("real_analysis", "measure_integration", "measure_integration"),
    "微分几何": ("differential_geometry", "differential_geometry", "differential_geometry"),
    "概率论": ("probability_statistics", "probability_expectation", "probability_theory"),
    "抽象代数": ("abstract_algebra", "group_homomorphism_cosets", "abstract_algebra"),
    "随机过程": ("probability_statistics", "stochastic_processes", "stochastic_processes"),
    "复分析": ("complex_analysis", "complex_integral_residue", "complex_analysis"),
    "常微分方程": ("ordinary_differential_equations", "ordinary_differential_equations", "ordinary_differential_equations"),
    "统计推断": ("probability_statistics", "statistical_inference", "statistical_inference"),
    "泛函分析": ("functional_analysis", "functional_analysis", "functional_analysis"),
    "线性回归": ("probability_statistics", "linear_regression", "linear_regression"),
    "偏微分方程": ("partial_differential_equations", "partial_differential_equations", "partial_differential_equations"),
    "非基础及进阶课程": ("general", "advanced_mathematics_topics", "advanced_mathematics_topics"),
    "高等代数": ("linear_algebra", "eigen_diagonalization", "advanced_algebra"),
    "运筹学": ("operations_research", "operations_research", "operations_research"),
    "数学分析": ("calculus", "derivatives_extrema", "mathematical_analysis"),
    "拓扑学": ("topology", "topology", "topology"),
}


class CompetitionSkillPackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def test_manifest_exactly_matches_official_18_categories(self) -> None:
        entries = self.manifest["skills"]
        self.assertEqual(self.manifest["category_count"], 18)
        self.assertEqual(len(entries), 18)
        self.assertEqual(
            tuple(entry["category"] for entry in entries),
            COMPETITION_CATEGORIES,
        )
        self.assertEqual(set(ROUTE_CASES), set(COMPETITION_CATEGORIES))
        self.assertEqual(len({entry["folder"] for entry in entries}), 18)
        self.assertEqual(len({entry["runtime_name"] for entry in entries}), 18)

    def test_each_skill_has_valid_core_files_and_progressive_disclosure(self) -> None:
        frontmatter = re.compile(
            r"\A---\s*\nname:\s*[^\n]+\ndescription:\s*[^\n]+\n---\s*\n",
            re.MULTILINE,
        )
        for entry in self.manifest["skills"]:
            with self.subTest(category=entry["category"]):
                root = CARD_ROOT / entry["folder"]
                skill_path = root / "SKILL.md"
                card_path = root / "skill.json"
                self.assertTrue(skill_path.is_file())
                self.assertTrue(card_path.is_file())
                skill_text = skill_path.read_text(encoding="utf-8")
                self.assertRegex(skill_text, frontmatter)
                self.assertLessEqual(len(skill_text.splitlines()), 500)
                self.assertIn("答案", skill_text)
                self.assertIn("验证", skill_text)
                references = list((root / "references").glob("*.md"))
                self.assertGreaterEqual(len(references), 1)

                card = json.loads(card_path.read_text(encoding="utf-8"))
                self.assertEqual(card["name"], entry["runtime_name"])
                self.assertEqual(card["subject"], entry["subject"])
                self.assertEqual(card["competition_categories"], [entry["category"]])
                self.assertGreaterEqual(len(card.get("decision_protocol", [])), 6)
                self.assertGreaterEqual(len(card.get("topic_router", [])), 7)
                self.assertGreaterEqual(len(card.get("core_invariants", [])), 6)
                self.assertGreaterEqual(len(card.get("verification_checks", [])), 6)
                self.assertGreaterEqual(len(card.get("forbidden_steps", [])), 5)
                self.assertGreaterEqual(len(card.get("answer_contract", [])), 5)

    def test_registry_has_one_top_level_card_per_category(self) -> None:
        cards = [
            DEFAULT_SKILL_REGISTRY.get(name)
            for name in DEFAULT_SKILL_REGISTRY.list_skills()
        ]
        for category in COMPETITION_CATEGORIES:
            with self.subTest(category=category):
                matches = [
                    card
                    for card in cards
                    if card and category in (card.get("competition_categories") or [])
                ]
                self.assertEqual(len(matches), 1)

    def test_category_aware_resolution_selects_the_right_skill(self) -> None:
        top_level_names = {entry["runtime_name"] for entry in self.manifest["skills"]}
        for category, (subject, subfield, expected) in ROUTE_CASES.items():
            with self.subTest(category=category):
                resolved = resolve_skill_cards(
                    subject=subject,
                    subfield=subfield,
                    competition_category=category,
                )
                resolved_top_level = [
                    card["name"]
                    for card in resolved
                    if card.get("name") in top_level_names
                ]
                self.assertEqual(resolved_top_level, [expected])

    def test_probability_family_does_not_cross_load(self) -> None:
        expected = {
            "概率论": ("probability_expectation", "probability_theory"),
            "随机过程": ("stochastic_processes", "stochastic_processes"),
            "统计推断": ("statistical_inference", "statistical_inference"),
            "线性回归": ("linear_regression", "linear_regression"),
        }
        family = {value[1] for value in expected.values()}
        for category, (subfield, wanted) in expected.items():
            with self.subTest(category=category):
                names = {
                    card["name"]
                    for card in resolve_skill_cards(
                        subject="probability_statistics",
                        subfield=subfield,
                        competition_category=category,
                    )
                }
                self.assertEqual(names & family, {wanted})

    def test_deterministic_category_fallback_on_bilingual_gold_set(self) -> None:
        rows = [
            json.loads(line)
            for line in ROUTER_GOLD_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertEqual(len(rows), 54)
        counts: dict[str, int] = {}
        languages: dict[str, set[str]] = {}
        for row in rows:
            counts[row["category"]] = counts.get(row["category"], 0) + 1
            languages.setdefault(row["category"], set()).add(row["language"])
            with self.subTest(problem_id=row["id"]):
                self.assertEqual(
                    classify_competition_category(row["problem"]),
                    row["category"],
                )
        self.assertEqual(set(counts), set(COMPETITION_CATEGORIES))
        self.assertTrue(all(count == 3 for count in counts.values()))
        self.assertTrue(all(values == {"zh", "en"} for values in languages.values()))

    def test_no_source_pdf_or_absolute_user_path_is_embedded(self) -> None:
        forbidden = re.compile(r"[A-Za-z]:[\\/]|Users[\\/]zyy20|\.pdf\b", re.I)
        for entry in self.manifest["skills"]:
            root = CARD_ROOT / entry["folder"]
            for path in root.rglob("*"):
                if path.is_file() and path.suffix.lower() in {".md", ".json"}:
                    with self.subTest(path=str(path)):
                        self.assertNotRegex(path.read_text(encoding="utf-8"), forbidden)


if __name__ == "__main__":
    unittest.main()
