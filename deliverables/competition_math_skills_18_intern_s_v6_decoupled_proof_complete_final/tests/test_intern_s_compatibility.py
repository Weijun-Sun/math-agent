from __future__ import annotations

import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.bootstrap import OpenAIModelAgent
from math_agent.agent_algorithms.openai_math.nodes.finalize import finalize_answer_node
from math_agent.agent_algorithms.openai_math.nodes.format_answer import _failed_candidate
from math_agent.agent_algorithms.openai_math.nodes.context import build_rule_context_node
from math_agent.agent_algorithms.openai_math.reasoning import conversation
from math_agent.knowledge.skills import DEFAULT_SKILL_REGISTRY, resolve_skill_cards
from math_agent.schemas.model_response_adapter import (
    ModelResponse,
    ModelToolCall,
    normalize_model_response,
)


REPO_ROOT = Path(__file__).resolve().parents[1]
CARD_ROOT = REPO_ROOT / "math_agent" / "knowledge" / "skills" / "cards"


class MinimalCompetitionClient:
    def __init__(self) -> None:
        self.request = {}

    def chat(self, messages, *, temperature, max_tokens):
        self.request = {
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        return '"action":"submit_answer","tool_calls":[],"conclusions":[],"reroute":null}'


class InternOpenAIClient:
    def __init__(self) -> None:
        self.request = {}

    def chat(
        self,
        messages,
        *,
        temperature,
        max_tokens,
        tools=None,
        tool_choice=None,
        top_p=None,
        top_k=None,
        min_p=None,
        extra_body=None,
    ):
        self.request = locals().copy()
        return {
            "choices": [
                {
                    "message": {
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "type": "function",
                                "function": {"name": "submit_answer", "arguments": '{"final_answer":"42"}'},
                            }
                        ],
                    },
                    "finish_reason": "tool_calls",
                }
            ]
        }


class InternSCompatibilityTests(unittest.TestCase):
    def test_minimal_client_uses_compact_json_fallback_without_unknown_kwargs(self) -> None:
        client = MinimalCompetitionClient()
        agent = OpenAIModelAgent(client, "system", stage="tool_policy")
        response = agent(
            "problem",
            tools=[
                {
                    "type": "function",
                    "function": {
                        "name": "submit_answer",
                        "description": "submit",
                        "parameters": {"type": "object"},
                    },
                }
            ],
            tool_choice="required",
            assistant_prefix="{\n",
            enable_thinking=False,
            temperature=0.2,
            max_tokens=512,
        )
        messages = client.request["messages"]
        self.assertEqual([item["role"] for item in messages], ["system", "user", "assistant"])
        self.assertIn("MathMCP", messages[1]["content"])
        self.assertEqual(messages[-1]["content"], "{\n")
        self.assertFalse(response.has_tool_calls)

    def test_openai_compatible_client_gets_native_tools_and_thinking_disabled(self) -> None:
        client = InternOpenAIClient()
        agent = OpenAIModelAgent(client, "system", stage="tool_policy")
        response = agent(
            "problem",
            tools=[{"type": "function", "function": {"name": "submit_answer", "parameters": {}}}],
            tool_choice="required",
            top_p=1.0,
            top_k=50,
            min_p=0.0,
            enable_thinking=False,
            max_tokens=512,
        )
        self.assertTrue(agent.supports_native_tools())
        self.assertEqual(client.request["tool_choice"], "required")
        self.assertFalse(client.request["extra_body"]["enable_thinking"])
        self.assertFalse(client.request["extra_body"]["spaces_between_special_tokens"])
        self.assertEqual(response.tool_calls[0].parsed_arguments["final_answer"], "42")

    def test_claude_like_intern_response_preserves_thinking_text_tools_and_usage(self) -> None:
        response = normalize_model_response(
            {
                "content": [
                    {"type": "thinking", "thinking": "internal derivation"},
                    {"type": "text", "text": "final"},
                    {"type": "tool_use", "id": "t1", "name": "calc", "input": {"x": 2}},
                ],
                "stop_reason": "max_tokens",
                "usage": {"input_tokens": 10, "output_tokens": 20},
            }
        )
        self.assertEqual(response.content, "final")
        self.assertEqual(response.reasoning_content, "internal derivation")
        self.assertEqual(response.tool_calls[0].parsed_arguments, {"x": 2})
        self.assertEqual(response.usage.total_tokens, 30)
        self.assertTrue(response.was_truncated)

    def test_native_tool_lifecycle_retains_matching_tool_call_id(self) -> None:
        history = conversation.append_turn(
            [],
            user_content="advance",
            response=ModelResponse(
                tool_calls=[
                    ModelToolCall(
                        call_id="call_7",
                        name="calc",
                        parsed_arguments={"x": 2},
                        raw_arguments='{"x":2}',
                    )
                ]
            ),
            max_messages=6,
            max_chars=16000,
        )
        history = conversation.append_tool_results(
            history,
            [{"request_id": "call_7", "tool_name": "calc", "status": "success", "result": 4}],
            max_messages=6,
            max_chars=16000,
        )
        self.assertEqual([message["role"] for message in history], ["user", "assistant", "tool"])
        self.assertEqual(history[-1]["tool_call_id"], "call_7")

    def test_all_runtime_cards_have_intern_s_and_quality_contracts(self) -> None:
        card_paths = list(CARD_ROOT.rglob("skill.json"))
        self.assertEqual(len(card_paths), 29)
        for path in card_paths:
            with self.subTest(path=str(path)):
                card = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(card["version"], "1.1.0")
                self.assertEqual(card["intern_s_profile"]["model_family"], "Intern-S")
                self.assertEqual(card["intern_s_profile"]["max_active_topics"], 1)
                self.assertGreaterEqual(len(card["quality_gates"]), 8)

    def test_skills_can_be_disabled_for_a_formal_ab_baseline(self) -> None:
        result = build_rule_context_node(
            SimpleNamespace(
                config=SimpleNamespace(
                    enable_rules=False,
                    enable_skills=False,
                    skill_prompt_budget_chars=6500,
                )
            ),
            {
                "problem": "Let M_n be a martingale.",
                "solve_state": {
                    "parsed": {"problem_type": "随机过程", "target": "prove", "answer_type": "proof"},
                    "route": {"subject": "probability_statistics", "subfield": "stochastic_processes"},
                },
            },
        )
        self.assertEqual(result["solve_state"]["loaded_skills"], [])
        self.assertEqual(result["solve_state"]["rule_context"]["skills"], [])

    def test_skill_prompt_is_budgeted_and_selects_martingale_topic(self) -> None:
        problem = "Let M_n be a martingale. Verify optional stopping for the stopping time."
        cards = resolve_skill_cards(
            "probability_statistics",
            "stochastic_processes",
            "随机过程",
            problem=problem,
            prompt_budget_chars=6500,
        )
        serialized = json.dumps(cards, ensure_ascii=False)
        self.assertLessEqual(len(serialized), 6500)
        self.assertEqual(cards[0]["active_topics"][0]["topic"], "martingales_and_stopping")
        self.assertNotIn("upstream_provenance", serialized)
        self.assertIn("intern_s_profile", cards[0])
        self.assertIn("stochastic_processes", DEFAULT_SKILL_REGISTRY.list_skills())

    def test_formatter_failure_cannot_be_reported_as_format_valid(self) -> None:
        original = {
            "answer": "42",
            "content": "42",
            "answer_valid": True,
            "compiled_artifact": {"answer": "42", "answer_valid": True},
            "policy_artifact": {"conclusions": [{"content": "42"}]},
        }
        failed = _failed_candidate(original, "answer_markers_missing")
        state = {
            "problem": "Compute 6*7",
            "solve_state": {
                "route": {"subject": "general", "subfield": "general"},
                "compiled_candidates": [failed],
            },
        }
        result = finalize_answer_node(
            SimpleNamespace(config=SimpleNamespace(enable_answer_formatter=True, enable_verifier=False)),
            state,
        )
        metadata = result["structured_result"]["metadata"]
        self.assertEqual(result["final_response"], "42")
        self.assertFalse(metadata["format_valid"])
        self.assertEqual(metadata["formatter_error"], "answer_markers_missing")


if __name__ == "__main__":
    unittest.main()
