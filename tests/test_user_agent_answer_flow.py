from __future__ import annotations

from user_agent import AgentConfig, ParsedProblem, ProblemPart, ReasoningAgent, RouteDecision


class DummyClient:
    def chat(self, messages, **kwargs):  # noqa: ANN001
        return ""


def make_agent() -> ReasoningAgent:
    return ReasoningAgent(DummyClient(), AgentConfig())


def make_route(**overrides) -> RouteDecision:
    data = {
        "subject": "general",
        "subfield": "general",
        "difficulty": "easy",
        "rule_priority": [],
        "candidate_count": 1,
        "verifier_enabled": True,
        "verifier_profile": "llm_judge",
        "answer_format": "single",
        "part_count": 1,
        "is_multi_part": False,
        "part_formats": [],
        "subroutes": [],
        "need_tools": [],
        "fallback": [],
    }
    data.update(overrides)
    return RouteDecision(**data)


class TestAnswerExtraction:
    def test_single_part_protocol_answer(self) -> None:
        text = "[[ANSWER_BEGIN]]\n[[PART_1]]\n-1/8\n[[ANSWER_END]]"
        assert ReasoningAgent._extract_final_answer(text) == "-1/8"

    def test_multi_part_protocol_answer(self) -> None:
        route = make_route(answer_format="multi_part", part_count=2, is_multi_part=True)
        text = "[[ANSWER_BEGIN]]\n[[PART_1]]\n2\n[[PART_2]]\n-3\n[[ANSWER_END]]"
        _, answer = ReasoningAgent._extract_protocol_answer_details(text, route)
        assert ReasoningAgent._extract_final_answer(text) == "1. 2\n2. -3"
        assert answer == "1. 2\n2. -3"

    def test_latex_structure_preserved(self) -> None:
        text = "[[ANSWER_BEGIN]]\n[[PART_1]]\n" + r"\ln|\tan x|-\frac{1}{2\sin^2x}-\frac{1}{4\sin^4x}+C" + "\n[[ANSWER_END]]"
        assert ReasoningAgent._extract_final_answer(text) == r"\ln|\tan x|-\frac{1}{2\sin^2x}-\frac{1}{4\sin^4x}+C"

    def test_coordinates_preserved(self) -> None:
        text = "[[ANSWER_BEGIN]]\n[[PART_1]]\n(0,0), (2,2), (-2,2)\n[[ANSWER_END]]"
        assert ReasoningAgent._extract_final_answer(text) == "(0,0), (2,2), (-2,2)"

    def test_no_protocol_returns_empty(self) -> None:
        text = "这是推导过程，没有明确的最终结论。"
        assert ReasoningAgent._extract_final_answer(text) == ""

    def test_conclusion_fallback_is_not_used(self) -> None:
        text = "推导结束。Therefore, the final answer is: \\frac{5}{2} \\ln\\left(\\frac{5}{4}\\right)."
        assert ReasoningAgent._extract_final_answer(text) == ""


class TestPolicyArtifactCompilation:
    def test_policy_json_compiles_to_protocol(self) -> None:
        agent = make_agent()
        route = make_route(answer_format="multi_part", part_count=2, is_multi_part=True)
        policy_artifact = {
            "status": "complete",
            "method": "symbolic",
            "confidence": 0.91,
            "derived_conclusions": [
                {"part_id": 1, "status": "complete", "conclusion": "2", "evidence": "derived"},
                {"part_id": 2, "status": "complete", "conclusion": "-3", "evidence": "derived"},
            ],
            "open_questions": [],
            "notes": "",
        }
        compiled, _ = agent._compile_answer("problem", policy_artifact, 0, 0, route, None, 0)
        assert compiled["answer"] == "1. 2\n2. -3"
        assert compiled["protocol_valid"] is True
        assert compiled["needs_repair"] is False


class TestProblemParts:
    def test_heuristic_detects_chain_rule_two_parts(self) -> None:
        agent = make_agent()
        problem = "Given z = x*y*e^{x/y}, x = r cos(theta), y = r sin(theta), find dz/dr and dz/dtheta."
        parsed = agent._heuristic_extract_problem(problem)
        assert parsed.part_count == 2
        assert parsed.is_multi_part is True
        assert parsed.answer_format == "multi_part"

    def test_heuristic_detects_taylor_two_parts(self) -> None:
        agent = make_agent()
        problem = "Using the Taylor formula, expand ln(1+4x) on [0,1]. Then estimate the error after the first nine terms."
        parsed = agent._heuristic_extract_problem(problem)
        assert parsed.part_count == 2
        assert parsed.is_multi_part is True

    def test_route_preserves_multi_part_format(self) -> None:
        agent = make_agent()
        parsed = ParsedProblem(
            problem_type=["calculus"],
            variables=["x", "y"],
            conditions=[],
            target="find two derivatives",
            domain="real",
            difficulty="easy",
            possible_methods=["derivative"],
            parts=[
                ProblemPart(id=1, label="1", target="find dz/dr", answer_type="expression"),
                ProblemPart(id=2, label="2", target="find dz/dtheta", answer_type="expression"),
            ],
            part_count=2,
            is_multi_part=True,
            answer_format="multi_part",
        )
        route = agent._route_problem("find dz/dr and dz/dtheta", parsed)
        assert route.answer_format == "multi_part"
        assert route.part_count == 2
        assert route.is_multi_part is True


class TestCandidatePool:
    def test_selects_best_observed_without_overwriting_accepted(self) -> None:
        agent = make_agent()
        route = make_route(subject="calculus", subfield="integrals_methods", answer_format="single")
        pool = [
            {
                "round": 0,
                "candidate_id": 0,
                "answer": "72",
                "answer_valid": True,
                "precheck_valid": True,
                "passed_threshold": True,
                "confidence_score": 0.81,
                "verifier_score": 1.0,
                "consensus_score": 1.0,
            },
            {
                "round": 1,
                "candidate_id": 0,
                "answer": "UNKNOWN",
                "answer_valid": False,
                "precheck_valid": False,
                "passed_threshold": False,
                "confidence_score": 0.0,
                "verifier_score": 0.0,
                "consensus_score": 0.0,
            },
        ]
        trace = []
        selected, best_observed = agent._select_candidate_from_pool(pool, trace, route)
        assert selected is not None
        assert selected["round"] == 0
        assert selected["answer"] == "72"
        assert best_observed is not None
        assert best_observed["round"] == 0
        assert any(event["step"] == "candidate_pool_summary" for event in trace)

    def test_finalize_uses_best_observed_when_verifier_rejects_all(self) -> None:
        agent = make_agent()
        route = make_route(subject="discrete_math", subfield="combinatorics")
        candidate = {
            "round": 0,
            "candidate_id": 0,
            "answer": "8",
            "answer_valid": True,
            "precheck_valid": True,
            "passed_threshold": False,
            "confidence_score": 0.4,
            "verifier_score": 0.0,
            "consensus_score": 1.0,
            "route_subject": route.subject,
            "route_subfield": route.subfield,
        }
        result = agent._graph_finalize(
            {
                "route": agent._route_to_dict(route),
                "routes": [agent._route_to_dict(route)],
                "candidate_pool": [candidate],
                "best_observed_candidate": candidate,
            }
        )
        assert result["final_response"] == "8"
        assert result["structured_result"]["metadata"]["unverified_fallback"] is True


class TestPolicyArtifactValidation:
    def test_rejects_prompt_example_as_placeholder(self) -> None:
        value = 'value (e.g., "-1", not "F\'(5) = -1")'
        assert ReasoningAgent._is_placeholder_answer(value) is True
        assert ReasoningAgent._is_plausible_conclusion_text(value) is False

    def test_conflicting_explicit_result_triggers_unknown(self) -> None:
        agent = make_agent()
        artifact = agent._parse_policy_artifact(
            '{"status":"complete","derived_conclusions":['
            '{"part_id":1,"status":"complete","conclusion":"12",'
            '"evidence":"The maximum value is 20 at (4,0)."}],'
            '"notes":"The optimal value is 20."}'
        )
        assert artifact["derived_conclusions"][0]["status"] == "unknown"
        assert artifact["derived_conclusions"][0]["conclusion"] == "UNKNOWN"

    def test_consistent_explicit_result_is_preserved(self) -> None:
        agent = make_agent()
        artifact = agent._parse_policy_artifact(
            '{"status":"complete","derived_conclusions":['
            '{"part_id":1,"status":"complete","conclusion":"20",'
            '"evidence":"The maximum value is 20 at (4,0)."}],"notes":""}'
        )
        assert artifact["derived_conclusions"][0]["conclusion"] == "20"


class TestStructureValidation:
    def test_rejects_placeholder_answer(self) -> None:
        agent = make_agent()
        route = make_route()
        result = agent._validate_answer_structure("[Fourier Series Expression]", route)
        assert result["valid"] is False
        assert any(issue["type"] == "placeholder_answer" for issue in result["issues"])

    def test_rejects_placeholder_stub_answer(self) -> None:
        agent = make_agent()
        route = make_route(answer_format="multi_part", part_count=2, is_multi_part=True)
        result = agent._validate_answer_structure("1. Answer for Sub-question 1\n2. Answer for Sub-question 2", route)
        assert result["valid"] is False
        assert any(issue["type"] == "incomplete_multi_part" for issue in result["issues"])

    def test_rejects_unbalanced_delimiters(self) -> None:
        agent = make_agent()
        route = make_route()
        result = agent._validate_answer_structure(r"1. 0\n2. \frac{4\pi^2}{m(", route)
        assert result["valid"] is False
        assert any(issue["type"] == "unbalanced_delimiters" for issue in result["issues"])

    def test_rejects_incomplete_latex(self) -> None:
        agent = make_agent()
        route = make_route()
        result = agent._validate_answer_structure(r"\frac{4\pi^2}{m(", route)
        assert result["valid"] is False
        assert any(issue["type"] == "incomplete_latex" for issue in result["issues"])

    def test_rejects_incomplete_multi_part(self) -> None:
        agent = make_agent()
        route = make_route(answer_format="multi_part", part_count=3, is_multi_part=True)
        result = agent._validate_answer_structure("1. 2\n2. 3", route)
        assert result["valid"] is False
        assert any(issue["type"] == "incomplete_multi_part" for issue in result["issues"])

    def test_allows_none_for_classification_parts(self) -> None:
        agent = make_agent()
        route = make_route(
            answer_format="multi_part",
            part_count=3,
            is_multi_part=True,
            part_formats=["classification_or_points", "classification_or_points", "classification_or_points"],
        )
        result = agent._validate_answer_structure("1. None\n2. None\n3. (0,0), (2,2), (-2,2)", route)
        assert result["valid"] is True
