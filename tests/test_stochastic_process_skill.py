from __future__ import annotations

import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.nodes.context import build_rule_context_node
from math_agent.agent_algorithms.openai_math.nodes.reason import _build_reason_prompt
from math_agent.agent_algorithms.openai_math.nodes.route import build_route
from math_agent.knowledge.skills import DEFAULT_SKILL_REGISTRY, resolve_skill_cards
from math_agent.knowledge.taxonomy import router_taxonomy
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher
from math_agent.rule_tools.rule_solvers import get_rule_solver_registration
from math_agent.schemas import ParsedProblem, RouteDecision, RuleContext


REPO_ROOT = Path(__file__).resolve().parents[1]
REGRESSION_DATA = REPO_ROOT / "data" / "eval_datasets" / "stochastic_processes_skill_regression.jsonl"


class StochasticProcessSkillTests(unittest.TestCase):
    def test_skill_card_loads_and_martingale_is_first_class(self) -> None:
        self.assertIn("stochastic_processes", DEFAULT_SKILL_REGISTRY.list_skills())
        skill = DEFAULT_SKILL_REGISTRY.get("stochastic_processes")
        self.assertIsNotNone(skill)
        assert skill is not None
        joined = json.dumps(skill, ensure_ascii=False)
        for keyword in ("Poisson", "Markov", "Brown", "Itô", "鞅", "停时", "可选停止"):
            self.assertIn(keyword, joined)
        self.assertFalse(skill["upstream_provenance"]["runtime_dependency"])
        for reference in skill["repository_references"]:
            self.assertTrue(
                (REPO_ROOT / reference["path"]).is_file(),
                msg=reference["path"],
            )

    def test_route_resolution_returns_compact_skill(self) -> None:
        cards = resolve_skill_cards(
            subject="probability_statistics",
            subfield="stochastic_processes",
        )
        self.assertEqual([card["name"] for card in cards], ["stochastic_processes"])
        self.assertIn("decision_protocol", cards[0])
        self.assertNotIn("sources", cards[0])

    def test_representative_questions_route_to_stochastic_processes(self) -> None:
        questions = [
            "设N(t)为Poisson过程，求N(5)-N(2)的分布。",
            "For a Poisson process, compute an independent-increment probability.",
            "求这个马尔可夫链的平稳分布与首次到达概率。",
            "给定连续时间Markov链的生成矩阵Q，求P(t)。",
            "宽平稳过程的协方差函数如何得到功率谱密度？",
            "利用反射原理求Brown运动首次越过a的概率。",
            "对该随机微分方程使用Itô公式求解。",
            "证明B_t^2-t是鞅，并检查可选停止定理的条件。",
        ]
        for question in questions:
            with self.subTest(question=question):
                subject = router_taxonomy.classify_subject(question)
                subfield = router_taxonomy.classify_subfield(question, subject)
                self.assertEqual(subject, "probability_statistics")
                self.assertEqual(subfield, "stochastic_processes")

    def test_static_probability_is_not_over_routed(self) -> None:
        question = "连续抛两次公平硬币，两次都为正面的概率是多少？"
        subject = router_taxonomy.classify_subject(question)
        self.assertEqual(subject, "discrete_math")
        self.assertEqual(
            router_taxonomy.classify_subfield(question, subject),
            "discrete_probability",
        )

    def test_live_route_exposes_skill_relevant_tools(self) -> None:
        agent = SimpleNamespace(
            config=AgentConfig(),
            tool_dispatcher=MathToolDispatcher(),
        )
        route = build_route(
            agent,
            "证明B_t^2-t是鞅，并说明对首次到达时刻使用可选停止需要哪些条件。",
        )
        self.assertEqual(route.subject, "probability_statistics")
        self.assertEqual(route.subfield, "stochastic_processes")
        self.assertIn("stochastic_process_reasoning", route.rules)
        self.assertIn("poisson_pmf", route.tools)
        self.assertIn("solve_linear_system_matrix", route.tools)

    def test_context_node_loads_skill_and_safety_constraints(self) -> None:
        agent = SimpleNamespace(config=SimpleNamespace(enable_rules=True))
        state = {
            "solve_state": {
                "parsed": {
                    "problem_type": "随机过程",
                    "target": "证明鞅并使用停时",
                    "domain": "real",
                    "answer_type": "proof",
                },
                "route": {
                    "subject": "probability_statistics",
                    "subfield": "stochastic_processes",
                    "methods": ["martingale_reasoning"],
                    "fallback_methods": ["condition_on_first_event"],
                    "rules": ["stochastic_process_reasoning"],
                    "tools": [],
                },
            }
        }
        result = build_rule_context_node(agent, state)
        solve_state = result["solve_state"]
        self.assertEqual(solve_state["loaded_skills"], ["stochastic_processes"])
        context = solve_state["rule_context"]
        self.assertEqual(context["skills"][0]["name"], "stochastic_processes")
        forbidden = "\n".join(context["forbidden_steps"])
        self.assertIn("可选停止", forbidden)
        self.assertIn("条件期望", forbidden)

    def test_disabling_deterministic_rules_keeps_skill_knowledge(self) -> None:
        agent = SimpleNamespace(config=SimpleNamespace(enable_rules=False))
        state = {
            "solve_state": {
                "parsed": {"problem_type": "随机过程", "target": "证明鞅"},
                "route": {
                    "subject": "probability_statistics",
                    "subfield": "stochastic_processes",
                    "methods": ["martingale_reasoning"],
                    "rules": ["stochastic_process_reasoning"],
                },
            }
        }
        solve_state = build_rule_context_node(agent, state)["solve_state"]
        self.assertEqual(solve_state["loaded_skills"], ["stochastic_processes"])
        self.assertEqual(solve_state["rule_context"]["applicable_rules"], [])

    def test_reason_prompt_contains_compact_skill_contract(self) -> None:
        skills = resolve_skill_cards(
            subject="probability_statistics",
            subfield="stochastic_processes",
        )
        prompt = _build_reason_prompt(
            problem="证明B_t^2-t是鞅。",
            parsed=ParsedProblem(problem_type="随机过程", target="证明鞅", answer_type="proof"),
            route=RouteDecision(
                subject="probability_statistics",
                subfield="stochastic_processes",
                methods=["martingale_reasoning"],
                rules=["stochastic_process_reasoning"],
            ),
            rule_context=RuleContext(skills=skills),
            reasoning_context=SimpleNamespace(remaining_budget={"reasoning_rounds": 3}),
            is_first_round=True,
        )
        self.assertIn('"skills"', prompt)
        self.assertIn('"stochastic_processes"', prompt)
        self.assertIn("可选停止", prompt)
        self.assertNotIn('"sources"', prompt)

    def test_taxonomy_and_rule_registry_are_aligned(self) -> None:
        spec = router_taxonomy.get_subfield_spec("stochastic_processes")
        self.assertIsNotNone(spec)
        registration = get_rule_solver_registration("stochastic_processes")
        self.assertIsNotNone(registration)
        assert registration is not None
        self.assertEqual(registration.status, "skill_driven")
        self.assertIn("stochastic_process_reasoning", registration.primary_rules)

    def test_regression_dataset_schema_ids_and_coverage(self) -> None:
        rows = [
            json.loads(line)
            for line in REGRESSION_DATA.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertGreaterEqual(len(rows), 24)
        ids = [row["idx"] for row in rows]
        self.assertEqual(len(ids), len(set(ids)))
        required = {
            "idx",
            "problem",
            "answer",
            "solution",
            "subject",
            "subfield",
            "source",
            "difficulty",
            "tags",
        }
        for row in rows:
            self.assertTrue(required.issubset(row))
            self.assertEqual(row["subfield"], "stochastic_processes")
            self.assertTrue(row["problem"].strip())
            self.assertTrue(row["answer"].strip())
            self.assertTrue(row["solution"].strip())
            subject = router_taxonomy.classify_subject(row["problem"])
            self.assertEqual(subject, "probability_statistics", msg=f"idx={row['idx']}")
            self.assertEqual(
                router_taxonomy.classify_subfield(row["problem"], subject),
                "stochastic_processes",
                msg=f"idx={row['idx']}",
            )
        all_tags = {tag for row in rows for tag in row["tags"]}
        for expected in (
            "Poisson",
            "Markov_chain",
            "branching",
            "CTMC",
            "stationary_process",
            "Brownian_motion",
            "Ito_formula",
            "SDE",
            "martingale",
            "optional_stopping",
        ):
            self.assertIn(expected, all_tags)


if __name__ == "__main__":
    unittest.main()
