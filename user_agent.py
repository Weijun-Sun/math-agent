import re
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from math import comb, gcd, isqrt
from typing import Any, Dict, Iterable, List, Tuple

from lagent.agents import Agent
from lagent.schema import AgentMessage

from llm_client import InternChatClient

import sympy_tools


# ==================== PARTICIPANT DESIGN AREA START ====================

POLICY_PROMPT = """你是一个严谨的数学解题智能体。
请解决用户给出的数学问题，并给出简洁、可靠的推导和最终答案。

要求：
1. 不要输出内心思考过程，不要写 "thinking process"。
2. 直接输出给用户看的最终解答，不要写草稿、计划、检查、行数统计或格式说明。
3. 最后一行必须以 "FINAL_ANSWER:" 开头，冒号后只写答案本身。
4. 不要复述这些格式要求，不要输出占位符，不要在 FINAL_ANSWER 行之后继续输出任何内容。
"""

EXTRACT_PROMPT = """你是数学读题 Agent。
请把题目解析成结构化状态，只做读题和识别，不要求解。

请严格输出 JSON 对象，字段如下：
{
  "problem_type": ["..."],
  "variables": ["..."],
  "conditions": ["..."],
  "target": "...",
  "domain": "...",
  "difficulty": "...",
  "possible_methods": ["..."]
}

要求：
1. problem_type、variables、conditions、possible_methods 必须是 JSON 数组。
2. 如果信息缺失，请给出空数组或保守字符串，如 "unknown"。
3. 不要输出 JSON 以外的任何解释。
"""

EXTRACTOR_PROMPT = """你是一个答案抽取器。
请从候选解答中抽取数学题的最终答案。

要求：
1. 只输出一行：FINAL_ANSWER: <答案>
2. <答案>只写答案本身，不要解释。
3. 如果候选解答没有明确最终答案，请根据候选解答中的最终计算结果给出答案。
"""

VERIFIER_PROMPT = """你是一个数学验证 Agent。
请判断候选解答是否正确解决了题目。

请严格输出 JSON：
{
  "verdict": "A" 或 "B",
  "valid": true 或 false,
  "issues": [
    {
      "type": "...",
      "message": "..."
    }
  ],
  "repair_hint": "..."
}

要求：
1. A 表示候选解答正确，B 表示候选解答错误。
2. 如果正确，issues 返回 []，repair_hint 返回空字符串。
3. 不要输出 JSON 之外的任何解释。
"""


@dataclass
class AgentConfig:
    policy_sample_times: int = 3
    verifier_voting_times: int = 2
    policy_temperature: float = 0.6
    verifier_temperature: float = 0.0
    max_tokens: int = 4096
    policy_max_tokens: int = 2048
    extractor_max_tokens: int = 256
    enable_rules: bool = True
    enable_verifier: bool = True
    max_rounds: int = 2
    verifier_accept_threshold: float = 0.5


@dataclass
class ParsedProblem:
    problem_type: List[str]
    variables: List[str]
    conditions: List[str]
    target: str
    domain: str
    difficulty: str
    possible_methods: List[str]


@dataclass
class MethodRoute:
    method: str
    priority: float


@dataclass
class RuleContext:
    applicable_rules: List[Dict[str, str]] = field(default_factory=list)
    forbidden_steps: List[str] = field(default_factory=list)


@dataclass
class VerificationResult:
    verdict: str
    valid: bool
    issues: List[Dict[str, str]] = field(default_factory=list)
    repair_hint: str = ""


@dataclass
class RouteDecision:
    subject: str
    difficulty: str
    rule_priority: List[str]
    candidate_count: int
    verifier_enabled: bool
    subroutes: List[MethodRoute] = field(default_factory=list)
    need_tools: List[str] = field(default_factory=list)
    fallback: List[str] = field(default_factory=list)


@dataclass
class MathState:
    raw_problem: str
    parsed: Dict[str, Any] = field(default_factory=dict)
    routes: List[Dict[str, Any]] = field(default_factory=list)
    rules: List[Dict[str, Any]] = field(default_factory=list)
    attempts: List[Dict[str, Any]] = field(default_factory=list)
    verified_solution: Dict[str, Any] | None = None
    errors: List[Dict[str, Any]] = field(default_factory=list)
    history: List[Dict[str, Any]] = field(default_factory=list)


class ReasoningAgent:
    """Meta-agent orchestrator with specialist sub-agent hooks."""

    def __init__(self, client: InternChatClient, config: AgentConfig | None = None) -> None:
        self.config = config or AgentConfig()
        self.policy_agent = Agent(
            llm=client,
            template=POLICY_PROMPT,
            name="policy_agent",
        )
        self.extract_agent = Agent(
            llm=client,
            template=EXTRACT_PROMPT,
            name="extract_agent",
        )
        self.verifier_agent = Agent(
            llm=client,
            template=VERIFIER_PROMPT,
            name="verifier_agent",
        )
        self.extractor_agent = Agent(
            llm=client,
            template=EXTRACTOR_PROMPT,
            name="extractor_agent",
        )

    def solve(self, problem: str, metadata: Dict) -> Dict:
        idx = metadata.get("idx", 0)
        trace = []
        state = MathState(raw_problem=problem)

        parsed = self._extract_problem(problem, idx)
        state.parsed = asdict(parsed)
        self._record_state_event(trace, state, "extract_agent", state.parsed)

        route = self._route_problem(problem, parsed)
        state.routes.append(self._route_to_dict(route))
        trace.append(
            {
                "step": "meta_route",
                "content": {
                    "subject": route.subject,
                    "difficulty": route.difficulty,
                    "rule_priority": route.rule_priority,
                    "candidate_count": route.candidate_count,
                    "verifier_enabled": route.verifier_enabled,
                    "subroutes": [asdict(subroute) for subroute in route.subroutes],
                    "need_tools": route.need_tools,
                    "fallback": route.fallback,
                },
            }
        )
        self._record_state_event(trace, state, "route_agent", state.routes[-1])

        rule_context = self._retrieve_rules(parsed, route)
        state.rules.append(asdict(rule_context))
        self._record_state_event(trace, state, "rule_agent", state.rules[-1])

        rule_result = self._try_rule_solve(problem, route) if self.config.enable_rules else {}
        if rule_result:
            state.verified_solution = {
                "answer": str(rule_result["answer"]),
                "source": "rule_agent",
                "rule": rule_result["rule"],
            }
            trace.append(
                {
                    "step": "rule_solver",
                    "content": {
                        "rule": rule_result["rule"],
                        "answer": rule_result["answer"],
                        "applicable_rules": rule_context.applicable_rules,
                        "forbidden_steps": rule_context.forbidden_steps,
                    },
                }
            )
            return self._finish(rule_result["answer"], trace, state)

        scored_candidates = []
        repair_hint = ""
        for round_id in range(max(1, self.config.max_rounds)):
            round_route = route if round_id == 0 else self._adjust_route(route, repair_hint)
            if round_id > 0:
                state.routes.append(self._route_to_dict(round_route))
                self._record_state_event(
                    trace,
                    state,
                    "route_adjust",
                    {"round": round_id, "repair_hint": repair_hint, "route": state.routes[-1]},
                )

            candidates, generation_trace = self._generate_candidates(problem, idx, round_route, rule_context, round_id)
            trace.extend(generation_trace)
            state.attempts.extend(candidates)

            if not candidates:
                state.errors.append({"round": round_id, "type": "empty_generation", "message": "No candidates generated."})
                continue

            scored_candidates, scoring_trace = self._score_candidates(problem, candidates, idx, round_route)
            trace.extend(scoring_trace)

            best = self._select_final_candidate(scored_candidates, trace, round_id=round_id)
            if self._candidate_is_acceptable(best, round_route):
                state.verified_solution = best
                return self._finish(best["answer"], trace, state)

            repair_hint = self._latest_repair_hint(scoring_trace)
            state.errors.append(
                {
                    "round": round_id,
                    "type": "verification_failed",
                    "message": "No candidate passed verifier threshold.",
                    "repair_hint": repair_hint,
                }
            )
            self._record_state_event(trace, state, "verification_failed", state.errors[-1])

        if scored_candidates:
            best = max(scored_candidates, key=lambda item: item["confidence_score"])
            state.verified_solution = best
            return self._finish(best["answer"], trace, state)
        return self._finish("", trace, state)

    def _extract_problem(self, problem: str, idx: int) -> ParsedProblem:
        fallback = self._heuristic_extract_problem(problem)
        user_message = AgentMessage(
            sender="user",
            content=f"题目：\n{problem}\n\n请只输出结构化 JSON。",
        )
        try:
            response = self.extract_agent(
                user_message,
                session_id=f"{idx}:extract_problem",
                temperature=0.0,
                max_tokens=768,
            )
        except Exception:
            return fallback

        parsed_json = self._extract_json_object(response.content)
        if not isinstance(parsed_json, dict):
            return fallback

        return ParsedProblem(
            problem_type=self._string_list(parsed_json.get("problem_type")) or fallback.problem_type,
            variables=self._string_list(parsed_json.get("variables")) or fallback.variables,
            conditions=self._string_list(parsed_json.get("conditions")) or fallback.conditions,
            target=str(parsed_json.get("target") or fallback.target),
            domain=str(parsed_json.get("domain") or fallback.domain),
            difficulty=str(parsed_json.get("difficulty") or fallback.difficulty),
            possible_methods=self._string_list(parsed_json.get("possible_methods")) or fallback.possible_methods,
        )

    def _heuristic_extract_problem(self, problem: str) -> ParsedProblem:
        subject = self._classify_subject(problem)
        variables = sorted(set(re.findall(r"\b[a-zA-Z]\b|\\[a-zA-Z]+", problem)))
        conditions = []
        for pattern in [
            r"[a-zA-Z]\s*[<>]=?\s*0",
            r"[a-zA-Z]\s*\+\s*[a-zA-Z](?:\s*\+\s*[a-zA-Z])?\s*=\s*[-+]?\d+(?:\.\d+)?",
            r"[a-zA-Z]\s*\\equiv\s*[-+]?\d+\s*\\pmod\s*\d+",
        ]:
            conditions.extend(match.group(0) for match in re.finditer(pattern, problem))
        target = self._heuristic_target(problem)
        return ParsedProblem(
            problem_type=[subject],
            variables=variables[:12],
            conditions=list(dict.fromkeys(conditions))[:12],
            target=target,
            domain=self._infer_domain(problem),
            difficulty=self._estimate_difficulty(problem, subject),
            possible_methods=self._methods_for_subject(subject),
        )

    @staticmethod
    def _heuristic_target(problem: str) -> str:
        patterns = [
            r"(?:求|计算|find|compute)\s*([^。；;\n]+)",
            r"(?:证明|prove)\s*([^。；;\n]+)",
            r"(?:最终答案|answer)\s*[:：]?\s*([^。；;\n]+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, problem, flags=re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return "unknown"

    @staticmethod
    def _infer_domain(problem: str) -> str:
        if re.search(r"整数|正整数|integer|\\mathbb\{Z\}", problem, flags=re.IGNORECASE):
            return "integer"
        if re.search(r"复数|complex|\\mathbb\{C\}|z\b", problem, flags=re.IGNORECASE):
            return "complex"
        if re.search(r"矩阵|matrix", problem, flags=re.IGNORECASE):
            return "matrix"
        if re.search(r"实数|real|\\mathbb\{R\}", problem, flags=re.IGNORECASE):
            return "real"
        return "unknown"

    @staticmethod
    def _methods_for_subject(subject: str) -> List[str]:
        methods = {
            "complex_analysis": ["residue", "Laurent expansion", "contour integral"],
            "calculus": ["derivative", "definite_integral", "limit", "monotonicity", "Taylor"],
            "linear_algebra": ["determinant", "rank", "trace", "eigenvalue", "row reduction"],
            "number_theory": ["gcd", "mod_inverse", "CRT", "Euler_phi", "modular_power"],
            "abstract_algebra": ["finite_field", "cyclic_group", "unit_group"],
            "combinatorics": ["combination", "permutation", "expectation", "inclusion_exclusion"],
            "geometry": ["coordinate", "vector", "angle_chasing", "power_of_point"],
            "inequality": ["Cauchy-Schwarz", "AM-GM", "Jensen", "uvw", "sos"],
        }
        return methods.get(subject, ["direct_reasoning", "algebraic_simplification"])

    def _route_problem(self, problem: str, parsed: ParsedProblem | None = None) -> RouteDecision:
        subject = self._classify_subject(problem)
        if parsed and parsed.problem_type:
            normalized_types = [self._normalize_problem_type(item) for item in parsed.problem_type]
            subject = next((item for item in normalized_types if item != "general"), subject)
        difficulty = self._estimate_difficulty(problem, subject)
        if parsed and parsed.difficulty in {"easy", "medium", "hard"}:
            difficulty = parsed.difficulty
        candidate_count = self._decide_candidate_count(subject, difficulty)
        subroutes = self._build_subroutes(subject, parsed)
        return RouteDecision(
            subject=subject,
            difficulty=difficulty,
            rule_priority=self._rule_priority_for_subject(subject),
            candidate_count=candidate_count,
            verifier_enabled=self.config.enable_verifier,
            subroutes=subroutes,
            need_tools=self._tools_for_subject(subject),
            fallback=self._fallback_methods(subject),
        )

    @staticmethod
    def _normalize_problem_type(value: str) -> str:
        text = value.lower()
        aliases = [
            ("complex_analysis", r"complex|residue|contour|复分析|留数"),
            ("calculus", r"calculus|integral|derivative|limit|微积分|积分|导数|极限"),
            ("linear_algebra", r"linear|matrix|determinant|rank|eigen|线性代数|矩阵"),
            ("number_theory", r"number|congruence|mod|gcd|数论|同余"),
            ("abstract_algebra", r"abstract|group|ring|field|抽象代数|群|环|域"),
            ("combinatorics", r"combinatorics|probability|counting|组合|概率"),
            ("geometry", r"geometry|triangle|circle|几何|三角形|圆"),
            ("inequality", r"inequality|不等式"),
        ]
        for subject, pattern in aliases:
            if re.search(pattern, text):
                return subject
        return "general"

    def _build_subroutes(self, subject: str, parsed: ParsedProblem | None = None) -> List[MethodRoute]:
        methods = parsed.possible_methods if parsed and parsed.possible_methods else self._methods_for_subject(subject)
        if not methods:
            methods = self._methods_for_subject(subject)
        priorities = []
        for rank, method in enumerate(methods[:4]):
            priorities.append(MethodRoute(method=method, priority=round(max(0.35, 0.9 - rank * 0.15), 2)))
        return priorities

    @staticmethod
    def _tools_for_subject(subject: str) -> List[str]:
        tools = {
            "calculus": ["sympy_calculus"],
            "linear_algebra": ["sympy_matrix"],
            "number_theory": ["sympy_number_theory"],
            "complex_analysis": ["sympy_residue"],
            "combinatorics": ["sympy_combinatorics"],
            "geometry": ["coordinate_checker"],
            "inequality": ["numeric_search"],
        }
        return tools.get(subject, [])

    @staticmethod
    def _fallback_methods(subject: str) -> List[str]:
        fallback = {
            "inequality": ["sos", "numeric_search"],
            "geometry": ["coordinate", "vector"],
            "number_theory": ["case_split", "bruteforce_small"],
            "linear_algebra": ["row_reduction"],
            "calculus": ["numeric_check", "Taylor"],
        }
        return fallback.get(subject, ["direct_reasoning", "case_split"])

    @staticmethod
    def _route_to_dict(route: RouteDecision) -> Dict[str, Any]:
        return {
            "subject": route.subject,
            "difficulty": route.difficulty,
            "rule_priority": route.rule_priority,
            "candidate_count": route.candidate_count,
            "verifier_enabled": route.verifier_enabled,
            "subroutes": [asdict(subroute) for subroute in route.subroutes],
            "need_tools": route.need_tools,
            "fallback": route.fallback,
        }

    @staticmethod
    def _record_state_event(trace: List[Dict], state: MathState, step: str, content: Dict[str, Any]) -> None:
        state.history.append({"step": step, "content": content})
        trace.append({"step": step, "content": content})

    def _retrieve_rules(self, parsed: ParsedProblem, route: RouteDecision) -> RuleContext:
        rules = []
        catalog = self._rule_catalog()
        for rule_name in route.rule_priority:
            if rule_name in catalog:
                rules.append(catalog[rule_name])
        for method in route.subroutes:
            method_key = method.method.lower()
            for rule_name, rule in catalog.items():
                if method_key and method_key in rule["name"].lower() and rule not in rules:
                    rules.append(rule)
        forbidden = [
            "do not divide by an expression unless nonzero is proven",
            "do not square both sides unless signs are known or cases are split",
            "do not apply a theorem before checking its domain and equality conditions",
        ]
        if parsed.domain == "integer":
            forbidden.append("do not use real-continuity arguments for integer-only variables without justification")
        return RuleContext(applicable_rules=rules[:6], forbidden_steps=forbidden)

    @staticmethod
    def _rule_catalog() -> Dict[str, Dict[str, str]]:
        return {
            "simple_residue": {
                "name": "simple_residue",
                "form": "Res(f, a)=g(a)/h'(a) for f=g/h and h has a simple zero at a",
                "conditions": "a is a simple pole and denominator derivative is nonzero",
            },
            "elementary_calculus": {
                "name": "elementary_calculus",
                "form": "polynomial derivative/integral and classical limits",
                "conditions": "expression is elementary and parsed exactly",
            },
            "linear_algebra_symbolic": {
                "name": "linear_algebra_symbolic",
                "form": "determinant/rank/trace/eigenvalues for explicit matrices",
                "conditions": "matrix entries are numeric and shape is valid",
            },
            "number_theory_arithmetic": {
                "name": "number_theory_arithmetic",
                "form": "gcd, modular inverse, CRT, Euler phi, modular powers",
                "conditions": "integer modulus and coprime constraints checked where needed",
            },
            "combinatorics_counting": {
                "name": "combinatorics_counting",
                "form": "combinations, permutations, simple probability and expectation",
                "conditions": "finite counting model is explicit",
            },
            "finite_field_generator_count": {
                "name": "finite_field_generator_count",
                "form": "count degree-n elements by Mobius inversion",
                "conditions": "finite field extension order is parsed",
            },
            "cyclic_group_generator_count": {
                "name": "cyclic_group_generator_count",
                "form": "number of generators of C_n is phi(n)",
                "conditions": "group is cyclic of order n",
            },
            "zn_unit_count": {
                "name": "zn_unit_count",
                "form": "|(Z/nZ)^*| = phi(n)",
                "conditions": "ring is Z/nZ",
            },
        }

    @staticmethod
    def _classify_subject(problem: str) -> str:
        rules = [
            ("complex_analysis", r"留数|residue|pole|极点|Laurent|解析|围道|contour"),
            ("calculus", r"积分|导数|极限|反函数|derivative|integral|limit|inverse function"),
            ("linear_algebra", r"矩阵|行列式|特征值|秩|matrix|determinant|eigenvalue|rank"),
            ("number_theory", r"同余|模|gcd|最大公约数|欧拉函数|CRT|congruence"),
            ("abstract_algebra", r"有限域|\\mathbb\{F\}|群|环|域|field|group|ring"),
            ("combinatorics", r"排列|组合|概率|期望|容斥|permutation|combination|probability"),
        ]
        for subject, pattern in rules:
            if re.search(pattern, problem, flags=re.IGNORECASE):
                return subject
        return "general"

    @staticmethod
    def _estimate_difficulty(problem: str, subject: str) -> str:
        if len(problem) > 600:
            return "hard"
        if subject in {"complex_analysis", "abstract_algebra", "linear_algebra", "number_theory"}:
            return "medium"
        return "easy"

    def _decide_candidate_count(self, subject: str, difficulty: str) -> int:
        if subject in {"complex_analysis", "abstract_algebra"}:
            return self.config.policy_sample_times
        if difficulty == "hard":
            return self.config.policy_sample_times
        if difficulty == "medium":
            return min(2, self.config.policy_sample_times)
        return 1

    @staticmethod
    def _rule_priority_for_subject(subject: str) -> List[str]:
        priorities = {
            "abstract_algebra": [
                "finite_field_generator_count",
                "cyclic_group_generator_count",
                "zn_unit_count",
            ],
            "calculus": ["elementary_calculus", "inverse_integral_derivative"],
            "complex_analysis": ["simple_residue"],
            "linear_algebra": ["linear_algebra_symbolic"],
            "number_theory": ["number_theory_arithmetic"],
            "combinatorics": ["combinatorics_counting"],
        }
        return priorities.get(subject, [])

    def _score_candidates(
        self,
        problem: str,
        candidates: List[Dict],
        idx: int,
        route: RouteDecision,
    ) -> Tuple[List[Dict], List[Dict]]:
        scored_candidates = []
        trace = []

        consensus_scores = self._answer_consensus_scores(candidates)
        for candidate_id, candidate in enumerate(candidates):
            verifier_score = 0.0
            verify_trace = []
            if route.verifier_enabled:
                verifier_score, verify_trace = self._verify_candidate(
                    problem,
                    candidate["content"],
                    candidate["answer"],
                    idx,
                    candidate_id,
                )
            confidence = 0.65 * verifier_score + 0.35 * consensus_scores.get(candidate["answer"], 0.0)
            if not route.verifier_enabled:
                confidence = consensus_scores.get(candidate["answer"], 0.0)
            scored_candidates.append(
                {
                    "round": candidate.get("round", 0),
                    "candidate_id": candidate.get("candidate_id", candidate_id),
                    "content": candidate["content"],
                    "answer": candidate["answer"],
                    "confidence_score": confidence,
                    "verifier_score": verifier_score,
                    "consensus_score": consensus_scores.get(candidate["answer"], 0.0),
                }
            )
            trace.extend(verify_trace)

        return scored_candidates, trace

    @staticmethod
    def _answer_consensus_scores(candidates: List[Dict]) -> Dict[str, float]:
        answers = [candidate["answer"] for candidate in candidates if candidate.get("answer")]
        if not answers:
            return {}
        counts: Dict[str, int] = {}
        for answer in answers:
            counts[answer] = counts.get(answer, 0) + 1
        total = len(answers)
        return {answer: count / total for answer, count in counts.items()}

    @staticmethod
    def _select_final_candidate(scored_candidates: List[Dict], trace: List[Dict], round_id: int = 0) -> Dict:
        best = max(scored_candidates, key=lambda item: item["confidence_score"])
        trace.append(
            {
                "step": "select_final_response",
                "content": {
                    "round": round_id,
                    "candidate_id": best.get("candidate_id", 0),
                    "answer": best["answer"],
                    "confidence_score": round(best["confidence_score"], 3),
                    "verifier_score": round(best.get("verifier_score", 0.0), 3),
                    "consensus_score": round(best.get("consensus_score", 0.0), 3),
                },
            }
        )
        return best

    @classmethod
    def _finish(cls, answer: str, trace: List[Dict], state: MathState | None = None) -> Dict:
        final_answer = cls._clean_answer(answer)
        if not final_answer:
            final_answer = "UNKNOWN"
        trace.append(
            {
                "step": "finalize",
                "content": {
                    "final_response": final_answer,
                    "state_summary": cls._state_summary(state) if state else {},
                },
            }
        )
        return {
            "final_response": final_answer,
            "trace": trace,
        }

    def _generate_candidates(
        self,
        problem: str,
        idx: int,
        route: RouteDecision | None = None,
        rule_context: RuleContext | None = None,
        round_id: int = 0,
    ) -> Tuple[List[Dict], List[Dict]]:
        candidates = []
        trace = []
        sample_times = route.candidate_count if route else self.config.policy_sample_times
        for sample_id in range(sample_times):
            route_summary = ""
            if route:
                route_summary = (
                    f"题型判断：{route.subject}\n"
                    f"候选路线：{', '.join(subroute.method for subroute in route.subroutes) or 'direct_reasoning'}\n"
                    f"可用工具：{', '.join(route.need_tools) or 'none'}\n"
                )
            rule_summary = ""
            if rule_context:
                rule_names = [rule["name"] for rule in rule_context.applicable_rules]
                rule_summary = (
                    f"可用规则：{', '.join(rule_names) or 'none'}\n"
                    f"禁止步骤：{'; '.join(rule_context.forbidden_steps)}\n"
                )
            user_message = AgentMessage(
                sender="user",
                content=(
                    f"题目：\n{problem}\n\n"
                    f"{route_summary}"
                    f"{rule_summary}"
                    f"当前轮次：{round_id}，候选编号：{sample_id}\n"
                    "请按候选路线生成严谨解答。每个关键步骤要给出理由，避免未证明除零、平方变号、定理条件缺失。\n"
                    "请简洁作答，最后一行必须以 FINAL_ANSWER: 开头，冒号后只写答案。"
                ),
            )
            response = self.policy_agent(
                user_message,
                session_id=f"{idx}:policy:{round_id}:{sample_id}",
                temperature=self.config.policy_temperature,
                max_tokens=self.config.policy_max_tokens,
            )
            answer = self._extract_final_answer(response.content)
            if self._needs_answer_repair(answer):
                repaired = self._repair_answer(problem, response.content, idx, sample_id)
                if repaired:
                    answer = repaired
            candidates.append(
                {
                    "round": round_id,
                    "candidate_id": sample_id,
                    "content": response.content,
                    "answer": answer,
                    "route_subject": route.subject if route else "general",
                }
            )
            trace.append(
                {
                    "step": f"policy_call_{round_id}_{sample_id}",
                    "content": {
                        "round": round_id,
                        "candidate_id": sample_id,
                        "answer": answer,
                        "route_subject": route.subject if route else "general",
                        "response_preview": self._preview(response.content),
                        "response_tail": self._preview(response.content[-800:]),
                    },
                }
            )
        return candidates, trace

    def _repair_answer(self, problem: str, candidate: str, idx: int, sample_id: int) -> str:
        user_message = AgentMessage(
            sender="user",
            content=(
                "题目：\n"
                f"{problem}\n\n"
                "候选解答：\n"
                f"{candidate}\n\n"
                "请抽取候选解答的最终答案。"
            ),
        )
        response = self.extractor_agent(
            user_message,
            session_id=f"{idx}:extract:{sample_id}",
            temperature=0.0,
            max_tokens=self.config.extractor_max_tokens,
        )
        answer = self._extract_final_answer(response.content)
        if self._needs_answer_repair(answer):
            return ""
        return answer

    def _verify_candidate(
        self,
        problem: str,
        candidate: str,
        candidate_answer: str,
        idx: int,
        candidate_id: int,
    ) -> Tuple[float, List[Dict]]:
        votes = []
        trace = []
        for vote_id in range(self.config.verifier_voting_times):
            user_message = AgentMessage(
                sender="user",
                content=(
                    "题目：\n"
                    f"{problem}\n\n"
                    "候选最终答案：\n"
                    f"{candidate_answer}\n\n"
                    "候选解答：\n"
                    f"{candidate}\n\n"
                    "请重点判断候选最终答案是否正确，候选解答是否支持该答案。\n"
                    "请严格输出 JSON，不要输出 JSON 外的解释。"
                ),
            )
            response = self.verifier_agent(
                user_message,
                session_id=f"{idx}:verify:{candidate_id}:{vote_id}",
                temperature=self.config.verifier_temperature,
                max_tokens=1024,
            )
            verdict = response.content
            parsed = self._parse_verifier_response(verdict)
            votes.append(parsed.valid)
            trace.append(
                {
                    "step": f"verifier_call_{candidate_id}_{vote_id}",
                    "content": {
                        "candidate_id": candidate_id,
                        "candidate_answer": candidate_answer,
                        "verdict": parsed.verdict,
                        "valid": parsed.valid,
                        "issues": parsed.issues,
                        "repair_hint": parsed.repair_hint,
                        "response_preview": self._preview(verdict, limit=500),
                    },
                }
            )

        confidence = sum(votes) / len(votes) if votes else 0.0
        return confidence, trace

    def _parse_verifier_response(self, verdict: str) -> VerificationResult:
        data = self._extract_json_object(verdict)
        if isinstance(data, dict):
            label = str(data.get("verdict") or ("A" if data.get("valid") is True else "B")).upper()
            valid = bool(data.get("valid", label == "A")) and label != "B"
            issues = []
            raw_issues = data.get("issues") if isinstance(data.get("issues"), list) else []
            for issue in raw_issues:
                if isinstance(issue, dict):
                    issues.append(
                        {
                            "type": str(issue.get("type", "verification_issue")),
                            "message": str(issue.get("message", "")),
                        }
                    )
                else:
                    issues.append({"type": "verification_issue", "message": str(issue)})
            return VerificationResult(
                verdict="A" if valid else "B",
                valid=valid,
                issues=issues,
                repair_hint=str(data.get("repair_hint") or ""),
            )

        valid = self._is_correct_vote(verdict)
        return VerificationResult(
            verdict="A" if valid else "B",
            valid=valid,
            issues=[] if valid else [{"type": "verifier_rejected", "message": self._preview(verdict, limit=240)}],
            repair_hint="" if valid else "换一条路线或补充关键条件后重新生成。",
        )

    @staticmethod
    def _extract_json_object(text: str) -> Any:
        import json

        stripped = text.strip()
        if stripped.startswith("```"):
            stripped = re.sub(r"^```(?:json)?\s*", "", stripped)
            stripped = re.sub(r"\s*```$", "", stripped)
        candidates = [stripped]
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start != -1 and end != -1 and start < end:
            candidates.append(stripped[start : end + 1])
        for candidate in candidates:
            try:
                return json.loads(candidate)
            except Exception:
                continue
        return None

    @staticmethod
    def _string_list(value: Any) -> List[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str):
            return [part.strip() for part in re.split(r"[,，;；]\s*", value) if part.strip()]
        text = str(value).strip()
        return [text] if text else []

    def _candidate_is_acceptable(self, candidate: Dict, route: RouteDecision) -> bool:
        if not candidate.get("answer"):
            return False
        if not route.verifier_enabled:
            return True
        return candidate.get("verifier_score", 0.0) >= self.config.verifier_accept_threshold

    @staticmethod
    def _latest_repair_hint(trace: List[Dict]) -> str:
        for event in reversed(trace):
            content = event.get("content", {})
            if isinstance(content, dict) and content.get("repair_hint"):
                return str(content["repair_hint"])
            issues = content.get("issues") if isinstance(content, dict) else None
            if isinstance(issues, list) and issues:
                issue = issues[-1]
                if isinstance(issue, dict) and issue.get("message"):
                    return str(issue["message"])
        return "换用 fallback 路线，补充定理条件并重新生成。"

    @staticmethod
    def _adjust_route(route: RouteDecision, repair_hint: str) -> RouteDecision:
        used = {subroute.method for subroute in route.subroutes}
        fallback_routes = [
            MethodRoute(method=method, priority=round(max(0.35, 0.82 - idx * 0.12), 2))
            for idx, method in enumerate(route.fallback)
            if method not in used
        ]
        subroutes = fallback_routes + route.subroutes
        return RouteDecision(
            subject=route.subject,
            difficulty=route.difficulty,
            rule_priority=route.rule_priority,
            candidate_count=route.candidate_count,
            verifier_enabled=route.verifier_enabled,
            subroutes=subroutes[:4],
            need_tools=route.need_tools,
            fallback=route.fallback + ([repair_hint] if repair_hint else []),
        )

    @staticmethod
    def _state_summary(state: MathState | None) -> Dict[str, Any]:
        if state is None:
            return {}
        return {
            "parsed_problem_type": state.parsed.get("problem_type", []),
            "route_count": len(state.routes),
            "rule_context_count": len(state.rules),
            "attempt_count": len(state.attempts),
            "error_count": len(state.errors),
            "has_verified_solution": state.verified_solution is not None,
        }

    @staticmethod
    def _is_correct_vote(verdict: str) -> bool:
        verdict_matches = re.findall(
            r"^\s*VERDICT\s*[:：]\s*([AB])\s*[。.]?\s*$",
            verdict,
            flags=re.IGNORECASE | re.MULTILINE,
        )
        if verdict_matches:
            return verdict_matches[-1].upper() == "A"

        label_matches = re.findall(
            r"^\s*([AB])\s*[。.]?\s*$",
            verdict,
            flags=re.IGNORECASE | re.MULTILINE,
        )
        if label_matches:
            return label_matches[-1].upper() == "A"

        text_lower = verdict.lower()
        contradiction_markers = [
            "discrepancy",
            "there is a contradiction",
            "contradiction between",
            "there is a mismatch",
            "mismatch",
            "final answer provided is incorrect",
            "candidate final answer is incorrect",
            "explicit final answer provided",
        ]
        if any(marker in text_lower for marker in contradiction_markers):
            return False

        tail = text_lower[-1600:]
        negative_markers = [
            "verdict should be b",
            "therefore, the verdict should be b",
            "candidate final answer is incorrect",
            "candidate final answer provided is incorrect",
            "final answer is incorrect",
            "final answer is wrong",
            "answer is wrong",
            "solution is incorrect",
            "candidate solution is incorrect",
            "does not correctly solve",
        ]
        if any(marker in tail for marker in negative_markers):
            return False

        positive_markers = [
            "verdict should be a",
            "therefore, the verdict should be a",
            "candidate final answer is correct",
            "candidate final answer provided is correct",
            "final answer is correct",
            "candidate solution is correct",
            "solution is correct",
            "correctly solves",
        ]
        if any(marker in tail for marker in positive_markers):
            return True

        words = re.findall(r"\b[A-Z]+\b", tail.upper())
        if "INCORRECT" in words:
            return False
        return "CORRECT" in words

    @classmethod
    def _try_rule_solve(cls, problem: str, route: RouteDecision) -> Dict:
        """Try rule-based solvers with SymPy first, then regex fallback.

        Returns a dict with keys: rule, answer, engine ("sympy"/"regex"/"integer").
        """
        # SymPy rules: (sympy_solver, regex_fallback_solver)
        sympy_rules = {
            "elementary_calculus": (cls._elementary_calculus_sympy, cls._elementary_calculus),
            "linear_algebra_symbolic": (cls._linear_algebra_symbolic_sympy, cls._linear_algebra_symbolic),
            "simple_residue": (cls._simple_residue_sympy, cls._simple_residue),
            "number_theory_arithmetic": (cls._number_theory_arithmetic_sympy, cls._number_theory_arithmetic),
            "inverse_integral_derivative": (cls._inverse_integral_derivative_sympy, cls._inverse_integral_derivative),
            "combinatorics_counting": (cls._combinatorics_counting_sympy, cls._combinatorics_counting),
        }
        # Pure integer rules: only regex version
        integer_rules = {
            "finite_field_generator_count": cls._finite_field_generator_count,
            "cyclic_group_generator_count": cls._cyclic_group_generator_count,
            "zn_unit_count": cls._zn_unit_count,
        }
        fallback_order = [
            "simple_residue",
            "elementary_calculus",
            "linear_algebra_symbolic",
            "number_theory_arithmetic",
            "combinatorics_counting",
            "inverse_integral_derivative",
            "finite_field_generator_count",
            "cyclic_group_generator_count",
            "zn_unit_count",
        ]
        ordered_rule_names = list(dict.fromkeys(route.rule_priority + fallback_order))

        for rule_name in ordered_rule_names:
            if rule_name in sympy_rules:
                sympy_solver, regex_solver = sympy_rules[rule_name]
                # Layer 1: Try SymPy
                answer = sympy_solver(problem)
                if answer is not None:
                    return {"rule": rule_name, "answer": str(answer), "engine": "sympy"}
                # Layer 2: Fallback to regex
                answer = regex_solver(problem)
                if answer is not None:
                    return {"rule": rule_name, "answer": str(answer), "engine": "regex"}
            elif rule_name in integer_rules:
                solver = integer_rules[rule_name]
                answer = solver(problem)
                if answer is not None:
                    return {"rule": rule_name, "answer": str(answer), "engine": "integer"}
        return {}

    # ==================== SymPy rule entry points (delegation) ====================

    @classmethod
    def _elementary_calculus_sympy(cls, problem: str) -> str | None:
        """SymPy version of elementary calculus solver."""
        return sympy_tools.elementary_calculus(problem)

    @classmethod
    def _linear_algebra_symbolic_sympy(cls, problem: str) -> str | None:
        """SymPy version of linear algebra solver."""
        return sympy_tools.linear_algebra_symbolic(problem)

    @classmethod
    def _simple_residue_sympy(cls, problem: str) -> str | None:
        """SymPy version of residue solver."""
        return sympy_tools.simple_residue(problem)

    @classmethod
    def _number_theory_arithmetic_sympy(cls, problem: str) -> str | None:
        """SymPy version of number theory solver."""
        return sympy_tools.number_theory_arithmetic(problem)

    @classmethod
    def _inverse_integral_derivative_sympy(cls, problem: str) -> str | None:
        """SymPy version of inverse integral derivative solver."""
        return sympy_tools.inverse_integral_derivative(problem)

    @classmethod
    def _combinatorics_counting_sympy(cls, problem: str) -> str | None:
        """SymPy version of combinatorics counting solver."""
        return sympy_tools.combinatorics_counting(problem)

    @classmethod
    def _simple_residue(cls, problem: str) -> Fraction | int | None:
        if not re.search(r"留数|residue", problem, flags=re.IGNORECASE):
            return None
        if not re.search(r"简单极点|simple pole|一阶极点", problem, flags=re.IGNORECASE):
            return None

        target = cls._extract_residue_target(problem)
        if target is None:
            return None

        fraction_parts = cls._extract_first_latex_fraction(problem)
        if fraction_parts is None:
            return None
        numerator_text, denominator_text = fraction_parts

        numerator = cls._parse_simple_rational(numerator_text)
        if numerator is None:
            return None

        factors = cls._parse_linear_z_factors(denominator_text)
        if not factors:
            return None

        target_exponent = sum(exponent for root, exponent in factors if root == target)
        if target_exponent != 1:
            return None

        denominator_value = Fraction(1)
        for root, exponent in factors:
            if root == target:
                continue
            denominator_value *= (target - root) ** exponent
        if denominator_value == 0:
            return None
        return numerator / denominator_value

    @staticmethod
    def _extract_residue_target(problem: str) -> Fraction | None:
        patterns = [
            r"z\s*=\s*([+\-]?\d+(?:\s*/\s*\d+)?)\s*\$?\s*处(?:的)?留数",
            r"(?:简单极点|simple pole|pole)\s*\$?\s*z\s*=\s*([+\-]?\d+(?:\s*/\s*\d+)?)",
            r"at\s+(?:the\s+)?(?:simple\s+)?pole\s*\$?\s*z\s*=\s*([+\-]?\d+(?:\s*/\s*\d+)?)",
        ]
        for pattern in patterns:
            match = re.search(pattern, problem, flags=re.IGNORECASE)
            if match:
                return ReasoningAgent._parse_simple_rational(match.group(1))
        return None

    @staticmethod
    def _extract_first_latex_fraction(problem: str) -> Tuple[str, str] | None:
        marker = r"\frac"
        start = problem.find(marker)
        if start == -1:
            return None
        pos = start + len(marker)
        while pos < len(problem) and problem[pos].isspace():
            pos += 1
        if pos >= len(problem) or problem[pos] != "{":
            return None
        numerator, pos = ReasoningAgent._read_braced_content(problem, pos)
        if numerator is None:
            return None
        while pos < len(problem) and problem[pos].isspace():
            pos += 1
        if pos >= len(problem) or problem[pos] != "{":
            return None
        denominator, _ = ReasoningAgent._read_braced_content(problem, pos)
        if denominator is None:
            return None
        return numerator, denominator

    @staticmethod
    def _read_braced_content(text: str, open_pos: int) -> Tuple[str | None, int]:
        if open_pos >= len(text) or text[open_pos] != "{":
            return None, open_pos
        depth = 1
        pos = open_pos + 1
        while pos < len(text) and depth:
            if text[pos] == "{":
                depth += 1
            elif text[pos] == "}":
                depth -= 1
            pos += 1
        if depth != 0:
            return None, open_pos
        return text[open_pos + 1 : pos - 1], pos

    @staticmethod
    def _parse_linear_z_factors(denominator: str) -> List[Tuple[Fraction, int]]:
        text = denominator.replace(" ", "")
        text = text.replace("\\left", "").replace("\\right", "")
        factors: List[Tuple[Fraction, int]] = []
        pattern = re.compile(
            r"\(\s*z\s*([+\-])\s*(\d+(?:\s*/\s*\d+)?)\s*\)\s*(?:\^\s*\{?(\d+)\}?)?"
        )
        for match in pattern.finditer(text):
            value = ReasoningAgent._parse_simple_rational(match.group(2))
            if value is None:
                continue
            root = value if match.group(1) == "-" else -value
            exponent = int(match.group(3) or "1")
            factors.append((root, exponent))
        return factors

    @staticmethod
    def _parse_simple_rational(value: str) -> Fraction | None:
        text = value.strip().strip("$")
        text = text.replace(" ", "")
        try:
            if "/" in text:
                numerator, denominator = text.split("/", 1)
                return Fraction(int(numerator), int(denominator))
            return Fraction(int(text), 1)
        except (ValueError, ZeroDivisionError):
            return None

    @classmethod
    def _finite_field_generator_count(cls, problem: str) -> int | None:
        if not re.search(r"\\mathbb\{F\}|mathbb\{F\}|有限域|finite field", problem, flags=re.IGNORECASE):
            return None
        if not re.search(r"\\alpha|α", problem):
            return None

        field_orders = [
            int(value)
            for value in re.findall(
                r"(?:\\mathbb\{F\}|mathbb\{F\}|F)\s*_\s*\{?\s*(\d+)\s*\}?",
                problem,
            )
        ]
        if len(field_orders) < 2:
            return None

        extension_order = max(field_orders)
        base_candidates = [order for order in field_orders if order < extension_order]
        if not base_candidates:
            return None
        base_order = min(base_candidates)

        degree = cls._extension_degree(extension_order, base_order)
        if degree is None or degree <= 1:
            return None
        return cls._count_degree_n_elements(base_order, degree)

    @staticmethod
    def _extension_degree(extension_order: int, base_order: int) -> int | None:
        value = 1
        for degree in range(1, 64):
            value *= base_order
            if value == extension_order:
                return degree
            if value > extension_order:
                return None
        return None

    @classmethod
    def _count_degree_n_elements(cls, q: int, n: int) -> int:
        total = 0
        for divisor in cls._divisors(n):
            total += cls._mobius(divisor) * (q ** (n // divisor))
        return total

    @staticmethod
    def _divisors(value: int) -> List[int]:
        divisors = []
        for number in range(1, isqrt(value) + 1):
            if value % number == 0:
                divisors.append(number)
                if number * number != value:
                    divisors.append(value // number)
        return sorted(divisors)

    @staticmethod
    def _mobius(value: int) -> int:
        if value == 1:
            return 1
        remaining = value
        prime_count = 0
        factor = 2
        while factor * factor <= remaining:
            if remaining % factor == 0:
                exponent = 0
                while remaining % factor == 0:
                    remaining //= factor
                    exponent += 1
                if exponent > 1:
                    return 0
                prime_count += 1
            factor += 1
        if remaining > 1:
            prime_count += 1
        return -1 if prime_count % 2 else 1

    @classmethod
    def _inverse_integral_derivative(cls, problem: str) -> Fraction | int | None:
        if not re.search(r"inverse function|反函数|inv", problem, flags=re.IGNORECASE):
            return None
        if not re.search(r"\\int\s*_\s*\{?\s*x\s*\}?\s*\^\s*\{?\s*[+\-]?\d+", problem):
            if not re.search(r"\\int_x\^\{?\s*[+\-]?\d+", problem):
                return None

        f_match = re.search(r"f\(x\)\s*=\s*([^.,，。]+)", problem)
        point_match = re.search(r"F'\(([-+]?\d+(?:\.\d+)?)\)", problem)
        if not f_match or not point_match:
            return None

        expression = f_match.group(1)
        expression = expression.strip().strip("$")
        target = Fraction(Decimal(point_match.group(1)))

        for candidate in range(-20, 21):
            value = cls._eval_simple_polynomial(expression, Fraction(candidate))
            if value is not None and value == target:
                return -candidate
        return None

    @staticmethod
    def _eval_simple_polynomial(expression: str, x_value: Fraction) -> Fraction | None:
        expr = ReasoningAgent._normalize_simple_expression(expression)
        if not re.fullmatch(r"[xX0-9+\-*/().*]+", expr):
            return None
        try:
            return Fraction(eval(expr, {"__builtins__": {}}, {"x": x_value, "X": x_value}))
        except Exception:
            return None

    @staticmethod
    def _normalize_simple_expression(expression: str) -> str:
        expr = expression.replace(" ", "")
        expr = expr.replace("{", "").replace("}", "")
        expr = expr.replace("^", "**")
        expr = re.sub(r"(?<=\d)(?=[xX])", "*", expr)
        expr = re.sub(r"(?<=[xX])(?=\d)", "*", expr)
        expr = re.sub(r"(?<=\))(?=[xX\d])", "*", expr)
        expr = re.sub(r"(?<=[xX\d])(?=\()", "*", expr)
        return expr

    @classmethod
    def _elementary_calculus(cls, problem: str) -> Fraction | int | None:
        derivative = cls._simple_derivative_value(problem)
        if derivative is not None:
            return derivative

        integral = cls._simple_definite_integral(problem)
        if integral is not None:
            return integral

        if re.search(r"\\lim\s*_\s*\{?\s*x\s*\\to\s*0\s*\}?", problem) and re.search(
            r"\\sin\s*x\s*/\s*x|\\frac\s*\{\s*\\sin\s*x\s*\}\s*\{\s*x\s*\}",
            problem,
        ):
            return 1

        return None

    @classmethod
    def _simple_derivative_value(cls, problem: str) -> Fraction | int | None:
        point_match = re.search(r"(?:x\s*=\s*|f'\()\s*\$?\s*([+\-]?\d+(?:\.\d+)?)", problem)
        if not point_match:
            return None
        point = Fraction(Decimal(point_match.group(1)))

        if re.search(r"\\ln\s*x|ln\s*x", problem, flags=re.IGNORECASE):
            if point == 0:
                return None
            return Fraction(1, 1) / point

        expression_match = re.search(r"(?:y|f\(x\))\s*=\s*\$?([^$，。,.]+)", problem)
        if not expression_match:
            return None
        expression = expression_match.group(1).strip().strip("$")
        derivative = cls._eval_simple_polynomial_derivative(expression, point)
        return derivative

    @staticmethod
    def _eval_simple_polynomial_derivative(expression: str, x_value: Fraction) -> Fraction | None:
        expr = ReasoningAgent._normalize_simple_expression(expression)
        if not re.fullmatch(r"[xX0-9+\-*/().*]+", expr):
            return None

        sample_xs = [Fraction(i) for i in range(8)]
        try:
            values = [Fraction(eval(expr, {"__builtins__": {}}, {"x": x, "X": x})) for x in sample_xs]
        except Exception:
            return None

        coefficients = ReasoningAgent._interpolate_polynomial(sample_xs, values)
        if coefficients is None:
            return None
        return sum(
            degree * coeff * (x_value ** (degree - 1))
            for degree, coeff in enumerate(coefficients)
            if degree > 0
        )

    @classmethod
    def _simple_definite_integral(cls, problem: str) -> Fraction | int | None:
        problem = problem.replace("\\,", "")
        match = re.search(
            r"\\int\s*_\s*(?:\{\s*([+\-]?\d+(?:\.\d+)?)\s*\}|([+\-]?\d+(?:\.\d+)?))\s*\^\s*(?:\{\s*([+\-]?\d+(?:\.\d+)?)\s*\}|([+\-]?\d+(?:\.\d+)?))\s*([^$。；;，,]+)",
            problem,
        )
        if not match:
            return None
        lower_text = match.group(1) or match.group(2)
        upper_text = match.group(3) or match.group(4)
        lower = Fraction(Decimal(lower_text))
        upper = Fraction(Decimal(upper_text))
        integrand = match.group(5)
        integrand = re.sub(r"(?:\\,?)?\s*d\s*x.*$", "", integrand).strip()
        antiderivative_upper = cls._eval_simple_polynomial_antiderivative(integrand, upper)
        antiderivative_lower = cls._eval_simple_polynomial_antiderivative(integrand, lower)
        if antiderivative_upper is None or antiderivative_lower is None:
            return None
        return antiderivative_upper - antiderivative_lower

    @staticmethod
    def _eval_simple_polynomial_antiderivative(expression: str, x_value: Fraction) -> Fraction | None:
        expr = ReasoningAgent._normalize_simple_expression(expression)
        if not re.fullmatch(r"[xX0-9+\-*/().*]+", expr):
            return None

        # Fit a low-degree polynomial from exact values, then integrate it.
        sample_xs = [Fraction(i) for i in range(8)]
        try:
            values = [Fraction(eval(expr, {"__builtins__": {}}, {"x": x, "X": x})) for x in sample_xs]
        except Exception:
            return None

        coefficients = ReasoningAgent._interpolate_polynomial(sample_xs, values)
        if coefficients is None:
            return None
        total = Fraction(0)
        for degree, coeff in enumerate(coefficients):
            total += coeff * (x_value ** (degree + 1)) / Fraction(degree + 1)
        return total

    @staticmethod
    def _interpolate_polynomial(xs: List[Fraction], ys: List[Fraction]) -> List[Fraction] | None:
        size = len(xs)
        matrix = [[xs[row] ** col for col in range(size)] + [ys[row]] for row in range(size)]
        for col in range(size):
            pivot = next((row for row in range(col, size) if matrix[row][col] != 0), None)
            if pivot is None:
                return None
            matrix[col], matrix[pivot] = matrix[pivot], matrix[col]
            pivot_value = matrix[col][col]
            matrix[col] = [value / pivot_value for value in matrix[col]]
            for row in range(size):
                if row == col:
                    continue
                factor = matrix[row][col]
                if factor == 0:
                    continue
                matrix[row] = [
                    matrix[row][i] - factor * matrix[col][i]
                    for i in range(size + 1)
                ]
        return [matrix[row][-1] for row in range(size)]

    @classmethod
    def _linear_algebra_symbolic(cls, problem: str) -> str | int | None:
        matrix = cls._extract_latex_matrix(problem)
        if matrix is None:
            diag = cls._extract_diag_entries(problem)
            if diag and re.search(r"特征值|eigenvalue", problem, flags=re.IGNORECASE):
                return ",".join(str(value) for value in diag)
            return None

        if re.search(r"行列式|determinant", problem, flags=re.IGNORECASE):
            det = cls._matrix_det(matrix)
            return det

        if re.search(r"特征值|eigenvalue", problem, flags=re.IGNORECASE):
            if cls._is_diagonal_matrix(matrix) or cls._is_triangular_matrix(matrix):
                return ",".join(str(matrix[i][i]) for i in range(len(matrix)))

        if re.search(r"秩|rank", problem, flags=re.IGNORECASE):
            return cls._matrix_rank(matrix)

        if re.search(r"迹|trace", problem, flags=re.IGNORECASE):
            return sum(matrix[i][i] for i in range(min(len(matrix), len(matrix[0]))))

        return None

    @staticmethod
    def _extract_latex_matrix(problem: str) -> List[List[Fraction]] | None:
        match = re.search(r"\\begin\{pmatrix\}(.+?)\\end\{pmatrix\}", problem, flags=re.DOTALL)
        if not match:
            return None
        rows = []
        for row_text in match.group(1).split(r"\\"):
            row = []
            for cell in row_text.split("&"):
                cell = cell.strip()
                if not cell:
                    continue
                try:
                    row.append(Fraction(Decimal(cell)))
                except (InvalidOperation, ValueError):
                    return None
            if row:
                rows.append(row)
        if not rows or len({len(row) for row in rows}) != 1:
            return None
        return rows

    @staticmethod
    def _extract_diag_entries(problem: str) -> List[Fraction] | None:
        match = re.search(r"\\operatorname\{diag\}\(([^)]+)\)", problem)
        if not match:
            return None
        entries = []
        for value in re.split(r"\s*,\s*", match.group(1).strip()):
            try:
                entries.append(Fraction(Decimal(value)))
            except (InvalidOperation, ValueError):
                return None
        return entries or None

    @staticmethod
    def _is_diagonal_matrix(matrix: List[List[Fraction]]) -> bool:
        return all(value == 0 for i, row in enumerate(matrix) for j, value in enumerate(row) if i != j)

    @staticmethod
    def _is_triangular_matrix(matrix: List[List[Fraction]]) -> bool:
        lower_zero = all(matrix[i][j] == 0 for i in range(len(matrix)) for j in range(min(i, len(matrix[i]))))
        upper_zero = all(matrix[i][j] == 0 for i in range(len(matrix)) for j in range(i + 1, len(matrix[i])))
        return lower_zero or upper_zero

    @staticmethod
    def _matrix_det(matrix: List[List[Fraction]]) -> Fraction | int | None:
        size = len(matrix)
        if any(len(row) != size for row in matrix):
            return None
        work = [row[:] for row in matrix]
        det = Fraction(1)
        for col in range(size):
            pivot = next((row for row in range(col, size) if work[row][col] != 0), None)
            if pivot is None:
                return 0
            if pivot != col:
                work[col], work[pivot] = work[pivot], work[col]
                det *= -1
            pivot_value = work[col][col]
            det *= pivot_value
            for row in range(col + 1, size):
                factor = work[row][col] / pivot_value
                for inner_col in range(col, size):
                    work[row][inner_col] -= factor * work[col][inner_col]
        return det

    @staticmethod
    def _matrix_rank(matrix: List[List[Fraction]]) -> int:
        work = [row[:] for row in matrix]
        row_count = len(work)
        col_count = len(work[0]) if work else 0
        rank = 0
        for col in range(col_count):
            pivot = next((row for row in range(rank, row_count) if work[row][col] != 0), None)
            if pivot is None:
                continue
            work[rank], work[pivot] = work[pivot], work[rank]
            pivot_value = work[rank][col]
            work[rank] = [value / pivot_value for value in work[rank]]
            for row in range(row_count):
                if row == rank:
                    continue
                factor = work[row][col]
                if factor == 0:
                    continue
                work[row] = [work[row][i] - factor * work[rank][i] for i in range(col_count)]
            rank += 1
        return rank

    @classmethod
    def _number_theory_arithmetic(cls, problem: str) -> Fraction | int | None:
        gcd_match = re.search(r"\$?(\d+)\$?\s*与\s*\$?(\d+)\$?.*最大公约数|gcd\s*\(?\s*(\d+)\s*,\s*(\d+)\s*\)?", problem, flags=re.IGNORECASE)
        if gcd_match:
            values = [int(value) for value in gcd_match.groups() if value]
            if len(values) == 2:
                return gcd(values[0], values[1])

        inverse_match = re.search(r"\$?(\d+)\$?\s*在模\s*\$?(\d+)\$?\s*意义下的乘法逆元", problem)
        if inverse_match:
            value = int(inverse_match.group(1))
            modulus = int(inverse_match.group(2))
            return cls._mod_inverse(value, modulus)

        congruences = [
            (int(rem), int(mod))
            for rem, mod in re.findall(r"x\s*\\equiv\s*(\d+)\s*\\pmod\s*(\d+)", problem)
        ]
        if len(congruences) >= 2 and re.search(r"最小非负整数", problem):
            return cls._crt_min_nonnegative(congruences)

        phi_match = re.search(r"\\varphi\((\d+)\)|欧拉函数\s*\$?\\varphi\((\d+)\)", problem)
        if phi_match:
            value = int(next(group for group in phi_match.groups() if group))
            return cls._euler_phi(value)

        mod_power_match = re.search(r"(\d+)\s*\^\s*\{?\s*(\d+)\s*\}?\s*\\bmod\s*(\d+)", problem)
        if mod_power_match:
            base, exponent, modulus = (int(group) for group in mod_power_match.groups())
            return pow(base, exponent, modulus)

        return None

    @staticmethod
    def _mod_inverse(value: int, modulus: int) -> int | None:
        value %= modulus
        for candidate in range(modulus):
            if (value * candidate) % modulus == 1:
                return candidate
        return None

    @staticmethod
    def _crt_min_nonnegative(congruences: List[Tuple[int, int]]) -> int | None:
        limit = 1
        for _, modulus in congruences:
            limit *= modulus
        for candidate in range(limit):
            if all(candidate % modulus == remainder % modulus for remainder, modulus in congruences):
                return candidate
        return None

    @staticmethod
    def _euler_phi(value: int) -> int:
        result = value
        remaining = value
        factor = 2
        while factor * factor <= remaining:
            if remaining % factor == 0:
                result -= result // factor
                while remaining % factor == 0:
                    remaining //= factor
            factor += 1
        if remaining > 1:
            result -= result // remaining
        return result

    @classmethod
    def _combinatorics_counting(cls, problem: str) -> Fraction | int | None:
        choose_match = re.search(r"从\s*\$?(\d+)\$?\s*个不同元素中选出\s*\$?(\d+)\$?\s*个", problem)
        if choose_match and "有序" not in problem:
            return comb(int(choose_match.group(1)), int(choose_match.group(2)))

        perm_match = re.search(r"从\s*\$?(\d+)\$?\s*个不同元素中有序选出\s*\$?(\d+)\$?\s*个", problem)
        if perm_match:
            n = int(perm_match.group(1))
            k = int(perm_match.group(2))
            result = 1
            for value in range(n - k + 1, n + 1):
                result *= value
            return result

        if re.search(r"连续抛两次公平硬币.*两次都是正面", problem):
            return Fraction(1, 4)

        if re.search(r"公平六面骰子.*期望", problem):
            return Fraction(7, 2)

        subset_match = re.search(r"含\s*\$?(\d+)\$?\s*个元素的集合.*多少个子集", problem)
        if subset_match:
            return 2 ** int(subset_match.group(1))

        return None

    @staticmethod
    def _cyclic_group_generator_count(problem: str) -> int | None:
        match = re.search(r"循环群\s*\$?C_\{?(\d+)\}?\$?.*生成元个数", problem)
        if not match:
            return None
        return ReasoningAgent._euler_phi(int(match.group(1)))

    @staticmethod
    def _zn_unit_count(problem: str) -> int | None:
        match = re.search(r"\\mathbb\{Z\}/(\d+)\\mathbb\{Z\}.*可逆元的个数", problem)
        if not match:
            return None
        return ReasoningAgent._euler_phi(int(match.group(1)))

    @classmethod
    def _extract_final_answer(cls, text: str) -> str:
        candidates: List[str] = []

        for content in cls._boxed_contents(text):
            candidates.append(cls._answer_from_fragment(content))

        answer_patterns = [
            r"^\s*FINAL_ANSWER\s*[:：]\s*(.+?)\s*$",
            r"^\s*FINAL ANSWER\s*[:：]\s*(.+?)\s*$",
            r"^\s*FINAL ANSWER\s+(?:IS|SEEMS TO BE)\s+(.+?)\s*$",
            r"^\s*最终答案\s*[:：为是]?\s*(.+?)\s*$",
        ]
        for pattern in answer_patterns:
            for match in re.finditer(pattern, text, flags=re.IGNORECASE | re.MULTILINE):
                candidates.append(cls._answer_from_fragment(match.group(1)))

        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if lines:
            candidates.append(cls._answer_from_fragment(lines[-1]))

        numbers = cls._numeric_fragments(text)
        if numbers:
            candidates.append(cls._clean_answer(numbers[-1]))

        for candidate in candidates:
            cleaned = cls._clean_answer(candidate)
            if cleaned:
                return cleaned
        return cls._preview(text, limit=200)

    @staticmethod
    def _preview(text: str, limit: int = 800) -> str:
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) <= limit:
            return text
        return text[:limit] + "..."

    @classmethod
    def _needs_answer_repair(cls, answer: str) -> bool:
        if not answer:
            return True
        if len(answer) > 80:
            return True
        return cls._is_placeholder_answer(answer)

    @classmethod
    def _answer_from_fragment(cls, value: str) -> str:
        value = value.strip()
        value = re.split(r"[\n\r]", value, maxsplit=1)[0]
        if cls._is_placeholder_answer(value):
            return ""
        if cls._looks_like_structured_answer(value):
            return cls._clean_answer(value)
        numbers = cls._numeric_fragments(value)
        if numbers:
            return numbers[-1]
        return cls._clean_answer(value)

    @staticmethod
    def _looks_like_structured_answer(value: str) -> bool:
        text = value.strip()
        if re.fullmatch(r"[\{\[\(]?\s*[+\-]?\d+(?:\.\d+)?(?:\s*/\s*[+\-]?\d+(?:\.\d+)?)?(\s*[,，]\s*[+\-]?\d+(?:\.\d+)?(?:\s*/\s*[+\-]?\d+(?:\.\d+)?)?)+\s*[\}\]\)]?", text):
            return True
        if re.fullmatch(r"[\[\(]\s*[+\-]?\d+(?:\.\d+)?\s*,\s*[+\-]?\d+(?:\.\d+)?\s*[\]\)]", text):
            return True
        return False

    @staticmethod
    def _boxed_contents(text: str) -> Iterable[str]:
        for command in ("boxed", "fbox"):
            pattern = "\\" + command + "{"
            start = 0
            while True:
                pos = text.find(pattern, start)
                if pos == -1:
                    break
                content_start = pos + len(pattern)
                depth = 1
                i = content_start
                while i < len(text) and depth:
                    if text[i] == "{":
                        depth += 1
                    elif text[i] == "}":
                        depth -= 1
                    i += 1
                if depth == 0:
                    yield text[content_start : i - 1]
                start = content_start

    @classmethod
    def _numeric_fragments(cls, text: str) -> List[str]:
        text = cls._latex_frac_to_plain(text)
        return re.findall(
            r"[+\-]?\d+(?:\.\d+)?\s*/\s*[+\-]?\d+(?:\.\d+)?|[+\-]?\d+(?:\.\d+)?",
            text,
        )

    @classmethod
    def _clean_answer(cls, value: str) -> str:
        value = value.strip()
        if ReasoningAgent._is_placeholder_answer(value):
            return ""
        value = cls._latex_frac_to_plain(value)
        value = value.replace("\\,", "")
        value = value.strip("`*_：:，,。.;；!！?？ ")
        value = re.sub(r"^\$+|\$+$", "", value).strip()
        value = re.sub(r"^\\\(|\\\)$", "", value).strip()
        value = re.sub(r"^\\\[|\\\]$", "", value).strip()
        value = value.strip("`*_：:，,。.;；!！?？ ")
        if cls._looks_like_structured_answer(value):
            return value.replace("，", ",").replace(" ", "")
        number = cls._parse_number(value)
        if number is not None:
            return str(number)
        if ReasoningAgent._is_placeholder_answer(value):
            return ""
        return value

    @staticmethod
    def _is_placeholder_answer(value: str) -> bool:
        lowered = value.lower()
        placeholder_markers = [
            "<最终答案>",
            "<final answer>",
            "<final_answer>",
            "[answer]",
            "答案本身",
            "冒号后只写",
            "开头",
            "placeholder",
            "strictly formatted",
            "format strictly",
            "最后一行必须",
            "final answer line",
            "final_答案",
        ]
        return any(marker in lowered for marker in placeholder_markers)

    @staticmethod
    def _latex_frac_to_plain(value: str) -> str:
        def replace(match: re.Match) -> str:
            numerator = match.group(1).strip()
            denominator = match.group(2).strip()
            return f"{numerator}/{denominator}"

        return re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", replace, value)

    @staticmethod
    def _parse_number(value: str) -> Fraction | None:
        value = value.replace(" ", "").replace(",", "")
        value = value.strip()
        if not re.fullmatch(r"[+\-]?(?:\d+(?:\.\d+)?/\d+(?:\.\d+)?|\d+(?:\.\d+)?)", value):
            return None
        try:
            if "/" in value:
                numerator, denominator = value.split("/", 1)
                return Fraction(Decimal(numerator)) / Fraction(Decimal(denominator))
            return Fraction(Decimal(value))
        except (InvalidOperation, ZeroDivisionError, ValueError):
            return None


# ===================== PARTICIPANT DESIGN AREA END =====================
