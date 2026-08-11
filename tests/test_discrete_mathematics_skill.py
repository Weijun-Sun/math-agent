from __future__ import annotations

from collections import Counter, defaultdict
from fractions import Fraction
import json
import random
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.nodes.context import build_rule_context_node
from math_agent.agent_algorithms.openai_math.nodes.reason import (
    _build_reason_prompt,
    _preferred_answer_language,
)
from math_agent.agent_algorithms.openai_math.nodes.route import build_route
from math_agent.knowledge.skills import DEFAULT_SKILL_REGISTRY, resolve_skill_cards
from math_agent.knowledge.taxonomy import router_taxonomy
from math_agent.math_tools import discrete_tools
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher
from math_agent.rule_tools.rule_solvers import get_rule_solver_registration
from math_agent.schemas import ParsedProblem, RouteDecision, RuleContext
from math_agent.verification.answer_check import extract_answer
from math_agent.verification.discrete import verify_discrete_tool_result
from scripts.evaluate_discrete_skill import evaluate_ab_predictions


REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPO_ROOT / "math_agent" / "knowledge" / "skills" / "cards" / "discrete_mathematics"
COURSE_DATA = REPO_ROOT / "data" / "eval_datasets" / "discrete_mathematics_course_coverage.jsonl"
NEGATIVE_DATA = REPO_ROOT / "data" / "eval_datasets" / "discrete_mathematics_adjacent_negatives.jsonl"
AB_MANIFEST = REPO_ROOT / "data" / "eval_datasets" / "discrete_mathematics_ab_manifest.jsonl"
CORE_DATA = REPO_ROOT / "data" / "problem_test" / "intern_s1_eval_verified_core.jsonl"

SUBFIELDS = (
    "discrete_logic_proof",
    "discrete_sets_relations_functions",
    "discrete_combinatorial_counting",
    "discrete_recurrence_generating_asymptotics",
    "discrete_graphs_networks",
    "discrete_trees_spanning_structures",
    "discrete_number_theory_crypto",
    "discrete_boolean_lattices",
    "discrete_algebraic_structures",
    "discrete_automata_computation",
    "discrete_probability",
)
ACCEPTED_DISCRETE_SUBJECTS = {"discrete_math", "combinatorics", "number_theory"}


def _jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


class DiscreteMathematicsSkillTests(unittest.TestCase):
    def test_umbrella_and_eleven_specialist_cards_load(self) -> None:
        names = set(DEFAULT_SKILL_REGISTRY.list_skills())
        self.assertIn("discrete_mathematics", names)
        self.assertTrue(set(SUBFIELDS) <= names)
        self.assertEqual(len(set(SUBFIELDS)), 11)
        umbrella = DEFAULT_SKILL_REGISTRY.get("discrete_mathematics")
        assert umbrella is not None
        self.assertEqual(umbrella["activation_level"], "subject")
        self.assertEqual(set(umbrella["reference_routes"]), set(SUBFIELDS))
        self.assertFalse(umbrella["upstream_provenance"]["runtime_dependency"])

    def test_skill_is_lightweight_and_has_no_runtime_pdf_dependency(self) -> None:
        skill_lines = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(skill_lines), 500)
        forbidden_fragments = ("C:\\Users", "z-library", "1lib.sk", ".pdf")
        for path in SKILL_ROOT.rglob("*"):
            if not path.is_file():
                continue
            self.assertNotEqual(path.suffix.lower(), ".pdf")
            text = path.read_text(encoding="utf-8")
            for fragment in forbidden_fragments:
                self.assertNotIn(fragment, text, msg=str(path))

    def test_reference_routes_and_repository_references_exist(self) -> None:
        umbrella = DEFAULT_SKILL_REGISTRY.get("discrete_mathematics")
        assert umbrella is not None
        for route in umbrella["reference_routes"].values():
            self.assertTrue((SKILL_ROOT / route).is_file(), msg=route)
        for name in SUBFIELDS:
            card = DEFAULT_SKILL_REGISTRY.get(name)
            assert card is not None
            source = Path(card["source_path"])
            for route in card["reference_routes"].values():
                self.assertTrue((source.parent / route).resolve().is_file(), msg=f"{name}: {route}")
        for reference in umbrella["repository_references"]:
            self.assertTrue((REPO_ROOT / reference["path"]).is_file(), msg=reference["path"])

    def test_runtime_loads_only_umbrella_and_one_specialist(self) -> None:
        for subfield in SUBFIELDS:
            with self.subTest(subfield=subfield):
                names = [
                    card["name"]
                    for card in resolve_skill_cards(subject="discrete_math", subfield=subfield)
                ]
                self.assertEqual(names, ["discrete_mathematics", subfield])
        legacy = resolve_skill_cards(
            subject="combinatorics",
            subfield="combinatorial_counting",
        )
        self.assertEqual(
            [card["name"] for card in legacy],
            ["discrete_mathematics", "discrete_combinatorial_counting"],
        )

    def test_compact_runtime_view_injects_answer_contract_not_sources(self) -> None:
        cards = resolve_skill_cards(
            subject="discrete_math",
            subfield="discrete_graphs_networks",
        )
        for card in cards:
            self.assertTrue(card["answer_contract"])
            self.assertNotIn("upstream_provenance", card)
            self.assertNotIn("repository_references", card)

    def test_language_policy(self) -> None:
        self.assertEqual(_preferred_answer_language("Find a spanning tree."), "English")
        self.assertEqual(_preferred_answer_language("求一棵生成树。"), "Chinese")
        self.assertEqual(_preferred_answer_language("求 graph G 的生成树。"), "Chinese")
        self.assertEqual(_preferred_answer_language("123 + 456"), "Chinese")

    def test_representative_questions_cover_all_subfields(self) -> None:
        examples = {
            "discrete_logic_proof": "Construct a truth table and decide whether p -> q is a tautology.",
            "discrete_sets_relations_functions": "Compute the transitive closure of this binary relation.",
            "discrete_combinatorial_counting": "Use inclusion-exclusion to count the arrangements.",
            "discrete_recurrence_generating_asymptotics": "Solve this recurrence relation with a generating function.",
            "discrete_graphs_networks": "Is this undirected graph bipartite and connected?",
            "discrete_trees_spanning_structures": "Find a minimum spanning tree and verify the cut property.",
            "discrete_number_theory_crypto": "Solve this Chinese remainder system and check the modular inverse.",
            "discrete_boolean_lattices": "Is this bounded lattice a Boolean algebra?",
            "discrete_algebraic_structures": "Check whether this operation table is a monoid or a group.",
            "discrete_automata_computation": "Minimize this DFA for the regular language.",
            "discrete_probability": "In a finite sample space, compute the conditional probability exactly.",
        }
        for expected, question in examples.items():
            with self.subTest(subfield=expected):
                subject = router_taxonomy.classify_subject(question)
                self.assertIn(subject, ACCEPTED_DISCRETE_SUBJECTS)
                self.assertEqual(
                    router_taxonomy.classify_subfield(question, "discrete_math"),
                    expected,
                )

    def test_official_labels_normalize_to_stable_subfields(self) -> None:
        labels = {
            "命题逻辑与证明方法": "discrete_logic_proof",
            "集合、关系与函数": "discrete_sets_relations_functions",
            "组合计数与容斥": "discrete_combinatorial_counting",
            "图论基础、路径与连通性": "discrete_graphs_networks",
            "树、生成树与离散结构": "discrete_trees_spanning_structures",
            "初等数论与模算术": "discrete_number_theory_crypto",
        }
        for label, expected in labels.items():
            self.assertEqual(
                router_taxonomy.normalize_subfield(label, "discrete_math"),
                expected,
            )

    def test_rule_registry_has_skill_driven_entry_for_every_subfield(self) -> None:
        for subfield in SUBFIELDS:
            registration = get_rule_solver_registration(subfield)
            self.assertIsNotNone(registration, msg=subfield)
            assert registration is not None
            self.assertEqual(registration.status, "skill_driven")
            self.assertIn("discrete_mathematics_reasoning", registration.primary_rules)

    def test_context_and_reason_prompt_include_both_cards_and_contract(self) -> None:
        agent = SimpleNamespace(config=SimpleNamespace(enable_rules=True))
        state = {
            "problem": "判断该无向图是否为二分图。",
            "solve_state": {
                "parsed": {
                    "problem_type": "离散数学",
                    "subfield_candidates": ["图论基础、路径与连通性"],
                    "target": "判断二分性",
                    "domain": "finite",
                    "answer_type": "classification",
                },
                "route": {
                    "subject": "discrete_math",
                    "subfield": "discrete_graphs_networks",
                    "methods": ["choose_graph_representation"],
                    "fallback_methods": ["small_graph_enumeration"],
                    "rules": ["discrete_mathematics_reasoning"],
                    "tools": ["is_bipartite"],
                },
            },
        }
        solve_state = build_rule_context_node(agent, state)["solve_state"]
        self.assertEqual(
            solve_state["loaded_skills"],
            ["discrete_mathematics", "discrete_graphs_networks"],
        )
        prompt = _build_reason_prompt(
            problem=state["problem"],
            parsed=ParsedProblem(
                problem_type="离散数学",
                subfield_candidates=["图论基础、路径与连通性"],
                target="判断二分性",
                domain="finite",
                answer_type="classification",
            ),
            route=RouteDecision(
                subject="discrete_math",
                subfield="discrete_graphs_networks",
                methods=["choose_graph_representation"],
                rules=["discrete_mathematics_reasoning"],
            ),
            rule_context=RuleContext(skills=solve_state["rule_context"]["skills"]),
            reasoning_context=SimpleNamespace(remaining_budget={"reasoning_rounds": 3}),
            is_first_round=True,
        )
        self.assertIn('"answer_language": "Chinese"', prompt)
        self.assertIn('"answer_contract"', prompt)
        self.assertIn('"discrete_mathematics"', prompt)
        self.assertIn('"discrete_graphs_networks"', prompt)

    def test_live_route_uses_official_metadata_and_exposes_topic_tools(self) -> None:
        agent = SimpleNamespace(config=AgentConfig(), tool_dispatcher=MathToolDispatcher())
        parsed = ParsedProblem(
            problem_type="离散数学",
            subfield_candidates=["图论基础、路径与连通性"],
            target="判断二分性",
            answer_type="classification",
        )
        route = build_route(agent, "给定边集，判断该图是否为二分图。", parsed)
        self.assertEqual(route.subject, "discrete_math")
        self.assertEqual(route.subfield, "discrete_graphs_networks")
        self.assertIn("discrete_mathematics_reasoning", route.rules)
        self.assertIn("is_bipartite", route.tools)

    def test_course_dataset_exact_quotas_and_routing(self) -> None:
        rows = _jsonl(COURSE_DATA)
        self.assertEqual(len(rows), 440)
        self.assertEqual(len({row["idx"] for row in rows}), 440)
        by_subfield: dict[str, list[dict]] = defaultdict(list)
        for row in rows:
            by_subfield[row["subfield"]].append(row)
            self.assertTrue(row["problem"].strip())
            self.assertTrue(str(row["answer"]).strip())
            self.assertTrue(row["solution"].strip())
            self.assertIn(
                router_taxonomy.classify_subject(row["problem"]),
                ACCEPTED_DISCRETE_SUBJECTS,
                msg=row["idx"],
            )
            self.assertEqual(
                router_taxonomy.classify_subfield(row["problem"], "discrete_math"),
                row["subfield"],
                msg=row["idx"],
            )
        self.assertEqual(set(by_subfield), set(SUBFIELDS))
        for subfield, topic_rows in by_subfield.items():
            with self.subTest(subfield=subfield):
                self.assertEqual(len(topic_rows), 40)
                self.assertEqual(Counter(row["split"] for row in topic_rows), {"dev": 30, "holdout": 10})
                self.assertEqual(
                    Counter(row["difficulty"] for row in topic_rows),
                    {"easy": 10, "medium": 18, "hard": 12},
                )
                self.assertGreaterEqual(sum(row["language"] == "en" for row in topic_rows), 12)
                self.assertGreaterEqual(sum("implicit_route" in row["tags"] for row in topic_rows), 5)
                self.assertGreaterEqual(sum("adversarial" in row["tags"] for row in topic_rows), 5)

    def test_adjacent_negative_precision_gate(self) -> None:
        rows = _jsonl(NEGATIVE_DATA)
        self.assertEqual(len(rows), 220)
        false_positives = [
            row
            for row in rows
            if router_taxonomy.classify_subject(row["problem"]) in ACCEPTED_DISCRETE_SUBJECTS
        ]
        self.assertLessEqual(len(false_positives), 11)
        self.assertGreaterEqual(1 - len(false_positives) / len(rows), 0.95)

    def test_ab_manifest_is_fixed_balanced_and_contains_no_gold(self) -> None:
        rows = _jsonl(AB_MANIFEST)
        self.assertEqual(len(rows), 220)
        self.assertEqual(len({row["idx"] for row in rows}), 220)
        self.assertEqual(
            Counter(row["subfield"] for row in rows),
            {subfield: 20 for subfield in SUBFIELDS},
        )
        self.assertTrue(all("answer" not in row and "solution" not in row for row in rows))

    def test_ab_evaluator_accepts_paired_outputs_and_computes_metrics(self) -> None:
        manifest = _jsonl(AB_MANIFEST)
        course_rows = _jsonl(COURSE_DATA)
        gold = {row["idx"]: row["answer"] for row in course_rows}
        paired = [
            {
                "idx": row["idx"],
                "baseline_output": f"FINAL_ANSWER: {gold[row['idx']]}",
                "skill_output": f"[[ANSWER_BEGIN]]{gold[row['idx']]}[[ANSWER_END]]",
            }
            for row in manifest
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "paired.jsonl"
            path.write_text(
                "\n".join(json.dumps(row, ensure_ascii=False) for row in paired) + "\n",
                encoding="utf-8",
            )
            result = evaluate_ab_predictions(path, course_rows)
        self.assertEqual(result["status"], "MEASURED")
        self.assertEqual(result["usable_count"], 220)
        self.assertEqual(result["baseline_accuracy"], 1.0)
        self.assertEqual(result["skill_accuracy"], 1.0)

    def test_historical_core_regression_and_label_conflict_audit(self) -> None:
        rows = [row for row in _jsonl(CORE_DATA) if row["subject"] == "离散数学"]
        self.assertEqual(len(rows), 178)
        missed = {
            int(row["idx"]): router_taxonomy.classify_subject(row["problem"])
            for row in rows
            if router_taxonomy.classify_subject(row["problem"]) not in ACCEPTED_DISCRETE_SUBJECTS
        }
        expected_conflicts = {
            793: "probability_statistics",
            1868: "probability_statistics",
            1878: "abstract_algebra",
            1890: "abstract_algebra",
            1891: "abstract_algebra",
            1902: "abstract_algebra",
            1916: "abstract_algebra",
            1919: "abstract_algebra",
        }
        self.assertEqual(missed, expected_conflicts)
        self.assertGreaterEqual((len(rows) - len(missed)) / len(rows), 0.95)

    def test_answer_extraction_contract_has_no_unknowns(self) -> None:
        rows = _jsonl(COURSE_DATA)
        wrappers = (
            lambda answer: f"FINAL_ANSWER: {answer}",
            lambda answer: f"最终答案：{answer}",
            lambda answer: f"[[ANSWER_BEGIN]]{answer}[[ANSWER_END]]",
            lambda answer: f"#### {answer}",
            lambda answer: f"Answer: {answer}",
        )
        failures = 0
        for index, row in enumerate(rows):
            extracted = extract_answer(wrappers[index % len(wrappers)](str(row["answer"])))
            if not extracted.strip() or extracted.strip().upper() == "UNKNOWN":
                failures += 1
        self.assertEqual(failures, 0)


class DiscreteToolPropertyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dispatcher = MathToolDispatcher()

    def test_dispatcher_exposes_every_required_deterministic_tool(self) -> None:
        required = {
            "truth_table",
            "logic_normal_forms",
            "relation_properties",
            "relation_closures",
            "equivalence_classes",
            "combination_count",
            "inclusion_exclusion_counts",
            "linear_recurrence_term",
            "is_connected",
            "is_bipartite",
            "euler_trail",
            "topological_sort",
            "chromatic_number_small",
            "minimum_spanning_tree",
            "modular_power",
            "euler_totient",
            "chinese_remainder",
            "solve_linear_diophantine",
            "check_operation_table",
            "dfa_accepts",
            "dfa_reachable_states",
            "minimize_dfa",
            "probability_fraction",
            "exact_discrete_expectation",
        }
        self.assertTrue(required <= set(self.dispatcher.available_tool_names()))
        self.assertTrue(
            set(discrete_tools.__all__) <= set(self.dispatcher.available_tool_names())
        )

    def test_dispatcher_json_adapters_and_verifier_evidence(self) -> None:
        cases = (
            ("set_union", {"sets": [[1, 2], [2, 3]]}, [1, 2, 3]),
            ("gcd_lcm", {"numbers": [12, 18]}, {"gcd": 6, "lcm": 36}),
            ("probability_fraction", {"favorable": 2, "total": 6}, {"fraction": "1/3"}),
        )
        for name, arguments, expected in cases:
            with self.subTest(tool=name):
                result = self.dispatcher.execute({"tool_name": name, "arguments": arguments})
                self.assertEqual(result.status, "success")
                self.assertIn("verified:discrete", result.evidence)
                if isinstance(expected, dict):
                    for key, value in expected.items():
                        self.assertEqual(result.result[key], value)
                else:
                    self.assertEqual(sorted(result.result), expected)

    def test_logic_relations_and_closures(self) -> None:
        table = discrete_tools.truth_table("p -> q", ["p", "q"])
        assert table is not None
        self.assertEqual(len(table), 4)
        self.assertEqual(sum(not row["value"] for row in table), 1)
        forms = discrete_tools.logic_normal_forms("(p -> q) & p", ["p", "q"])
        self.assertTrue(forms["applicable"])
        self.assertFalse(forms["tautology"])
        closures = discrete_tools.relation_closures([1, 2, 3], [(1, 2), (2, 3)])
        self.assertIn((1, 3), closures["transitive"])
        report = verify_discrete_tool_result(
            "relation_closures",
            {"elements": [1, 2, 3], "relation": [[1, 2], [2, 3]]},
            closures,
        )
        self.assertTrue(report["valid"])

    def test_graph_algorithms_and_invariants(self) -> None:
        even_cycle = [(1, 2), (2, 3), (3, 4), (4, 1)]
        odd_cycle = [(1, 2), (2, 3), (3, 1)]
        self.assertTrue(discrete_tools.is_bipartite(even_cycle)["bipartite"])
        self.assertFalse(discrete_tools.is_bipartite(odd_cycle)["bipartite"])
        self.assertEqual(discrete_tools.chromatic_number_small(odd_cycle), 3)
        self.assertEqual(len(discrete_tools.euler_trail(odd_cycle) or []), 4)
        order = discrete_tools.topological_sort([(1, 2), (1, 3), (2, 4), (3, 4)])
        assert order is not None
        positions = {node: index for index, node in enumerate(order)}
        self.assertLess(positions[1], positions[4])
        self.assertIsNone(discrete_tools.topological_sort([(1, 2), (2, 1)]))
        mst = discrete_tools.minimum_spanning_tree([(1, 2, 1), (2, 3, 2), (1, 3, 5)])
        self.assertEqual(mst["weight"], 3)
        self.assertTrue(mst["connected"])

    def test_randomized_crt_recurrence_and_group_tables(self) -> None:
        rng = random.Random(20260731)
        for _ in range(40):
            modulus_a = rng.randint(2, 30)
            modulus_b = rng.randint(2, 30)
            witness = rng.randint(0, 1000)
            result = discrete_tools.chinese_remainder(
                [(witness % modulus_a, modulus_a), (witness % modulus_b, modulus_b)]
            )
            self.assertTrue(result["has_solution"])
            residue = result["residue"]
            self.assertEqual(residue % modulus_a, witness % modulus_a)
            self.assertEqual(residue % modulus_b, witness % modulus_b)

        for n in range(2, 8):
            table = [[(a + b) % n for b in range(n)] for a in range(n)]
            classification = discrete_tools.check_operation_table(table)
            self.assertTrue(classification["abelian_group"])

        for n in range(2, 20):
            term = discrete_tools.linear_recurrence_term([1, 1], [0, 1], n)
            self.assertEqual(term, discrete_tools.fibonacci_number(n))

    def test_automata_and_exact_probability(self) -> None:
        transitions = {
            "even": {"0": "even", "1": "odd"},
            "odd": {"0": "odd", "1": "even"},
            "dead": {"0": "dead", "1": "dead"},
        }
        run = discrete_tools.dfa_accepts(transitions, "even", ["even"], "1010")
        self.assertTrue(run["accepted"])
        minimized = discrete_tools.minimize_dfa(transitions, "even", ["even"], ["0", "1"])
        self.assertTrue(minimized["applicable"])
        self.assertEqual(len(minimized["partitions"]), 2)
        probability = discrete_tools.probability_fraction(6, 18)
        self.assertEqual(probability["fraction"], "1/3")
        moments = discrete_tools.exact_discrete_expectation(
            [0, 1, 2],
            ["1/4", "1/2", "1/4"],
        )
        self.assertEqual(moments["expectation"], "1")
        self.assertEqual(moments["variance"], "1/2")
        self.assertEqual(Fraction(moments["variance"]), Fraction(1, 2))


if __name__ == "__main__":
    unittest.main()
