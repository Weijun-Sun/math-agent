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
    def test_single_line_answer(self) -> None:
        text = "推导内容\nFINAL_ANSWER: -1/8"
        assert ReasoningAgent._extract_final_answer(text) == "-1/8"

    def test_multi_line_answer(self) -> None:
        text = "FINAL_ANSWER:\n1. 2\n2. -3"
        assert ReasoningAgent._extract_final_answer(text) == "1. 2\n2. -3"

    def test_latex_structure_preserved(self) -> None:
        text = "FINAL_ANSWER:\n" + r"\ln|\tan x|-\frac{1}{2\sin^2x}-\frac{1}{4\sin^4x}+C"
        assert ReasoningAgent._extract_final_answer(text) == r"\ln|\tan x|-\frac{1}{2\sin^2x}-\frac{1}{4\sin^4x}+C"

    def test_coordinates_preserved(self) -> None:
        text = "FINAL_ANSWER:\n(0,0), (2,2), (-2,2)"
        assert ReasoningAgent._extract_final_answer(text) == "(0,0), (2,2), (-2,2)"

    def test_no_final_answer_returns_empty(self) -> None:
        text = "这是推导过程，没有明确的最终结论。"
        assert ReasoningAgent._extract_final_answer(text) == ""

    def test_conclusion_fallback_extracts_final_expression(self) -> None:
        text = "推导结束。Therefore, the final answer is: \\frac{5}{2} \\ln\\left(\\frac{5}{4}\\right)."
        assert ReasoningAgent._extract_final_answer(text) == r"\frac{5}{2} \ln\left(\frac{5}{4}\right)"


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


class TestStructureValidation:
    def test_rejects_placeholder_answer(self) -> None:
        agent = make_agent()
        route = make_route()
        result = agent._validate_answer_structure("[Fourier Series Expression]", route)
        assert result["valid"] is False
        assert any(issue["type"] == "placeholder_answer" for issue in result["issues"])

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
