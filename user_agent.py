import re
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any, Dict, Iterable, List, Tuple

from llm_client import InternChatClient
from math_types import StructuredResult
import rule_solvers


class SimpleAgent:
    """Thin wrapper around InternChatClient for prompt management."""

    def __init__(self, client: InternChatClient, system_prompt: str, name: str = "") -> None:
        self.client = client
        self.system_prompt = system_prompt
        self.name = name

    def __call__(self, user_content: str, **kwargs) -> str:
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": user_content},
        ]
        return self.client.chat(messages, **kwargs)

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
        self.policy_agent = SimpleAgent(client, POLICY_PROMPT, "policy_agent")
        self.extract_agent = SimpleAgent(client, EXTRACT_PROMPT, "extract_agent")
        self.verifier_agent = SimpleAgent(client, VERIFIER_PROMPT, "verifier_agent")
        self.extractor_agent = SimpleAgent(client, EXTRACTOR_PROMPT, "extractor_agent")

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

        rule_result = self._try_rule_solve(problem, route) if self.config.enable_rules else None
        if rule_result:
            state.verified_solution = {
                "answer": rule_result.final_answer,
                "source": "rule_agent",
                "rule": rule_result.rule,
                "structured_result": rule_result.to_dict(),
            }
            trace.append(
                {
                    "step": "rule_solver",
                    "content": {
                        "rule": rule_result.rule,
                        "answer": rule_result.final_answer,
                        "engine": rule_result.engine,
                        "structured_result": rule_result.to_dict(),
                        "applicable_rules": rule_context.applicable_rules,
                        "forbidden_steps": rule_context.forbidden_steps,
                    },
                }
            )
            return self._finish(rule_result.final_answer, trace, state, rule_result)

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
                structured = self._structured_from_candidate(best, round_route)
                return self._finish(best["answer"], trace, state, structured)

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
            structured = self._structured_from_candidate(best, route)
            return self._finish(best["answer"], trace, state, structured)
        return self._finish("", trace, state)

    def _extract_problem(self, problem: str, idx: int) -> ParsedProblem:
        fallback = self._heuristic_extract_problem(problem)
        try:
            response = self.extract_agent(
                f"题目：\n{problem}\n\n请只输出结构化 JSON。",
                temperature=0.0,
                max_tokens=768,
            )
        except Exception:
            return fallback

        parsed_json = self._extract_json_object(response)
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
            "partial_differential_equations": ["separation_of_variables", "characteristics", "Fourier_series", "boundary_conditions"],
            "complex_analysis": ["residue", "Laurent expansion", "contour integral"],
            "topology": ["definition_check", "compactness", "connectedness", "continuity"],
            "operations_research": ["linear_programming", "duality", "simplex", "network_flow"],
            "probability_statistics": ["distribution", "expectation", "variance", "Bayes", "combinatorial_probability"],
            "calculus": ["derivative", "definite_integral", "limit", "monotonicity", "Taylor"],
            "real_analysis": ["epsilon_delta", "sequence_limit", "continuity", "uniform_convergence"],
            "linear_algebra": ["determinant", "rank", "trace", "eigenvalue", "row reduction"],
            "functional_analysis": ["normed_space", "operator", "inner_product", "fixed_point"],
            "number_theory": ["gcd", "mod_inverse", "CRT", "Euler_phi", "modular_power"],
            "abstract_algebra": ["finite_field", "cyclic_group", "unit_group"],
            "combinatorics": ["combination", "permutation", "expectation", "inclusion_exclusion"],
            "geometry": ["coordinate", "vector", "angle_chasing", "power_of_point"],
            "differential_geometry": ["curvature", "geodesic", "metric_tensor", "local_coordinates"],
            "ordinary_differential_equations": ["separation", "linear_ode", "characteristic_equation", "initial_value"],
            "optimization": ["convexity", "KKT", "gradient", "linear_programming"],
            "discrete_math": ["graph", "recurrence", "counting", "logic"],
            "numerical_analysis": ["error_estimate", "iteration", "interpolation", "linear_solver"],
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
            ("partial_differential_equations", r"partial|pde|heat|wave equation|laplace equation|偏微分|热方程|波动方程|拉普拉斯方程"),
            ("complex_analysis", r"complex|residue|contour|复分析|留数"),
            ("topology", r"topology|compact|connected|open set|closed set|homeomorphism|拓扑|紧致|连通|开集|闭集|同胚"),
            ("operations_research", r"operations research|linear programming|simplex|duality|network flow|运筹|线性规划|单纯形|对偶|网络流"),
            ("probability_statistics", r"statistics|distribution|variance|bayes|random variable|统计|分布|方差|贝叶斯|随机变量"),
            ("calculus", r"calculus|integral|derivative|limit|微积分|积分|导数|极限"),
            ("real_analysis", r"real analysis|uniform convergence|sequence|series|实分析|一致收敛|数列|级数"),
            ("linear_algebra", r"linear|matrix|determinant|rank|eigen|线性代数|矩阵"),
            ("functional_analysis", r"functional analysis|banach|hilbert|operator|泛函分析|巴拿赫|希尔伯特|算子"),
            ("number_theory", r"number|congruence|mod|gcd|数论|同余"),
            ("abstract_algebra", r"abstract|group|ring|field|抽象代数|群|环|域"),
            ("combinatorics", r"combinatorics|probability|counting|组合|概率"),
            ("differential_geometry", r"differential geometry|curvature|geodesic|manifold|微分几何|曲率|测地线|流形"),
            ("ordinary_differential_equations", r"ordinary differential|ode|initial value|常微分|微分方程|初值"),
            ("optimization", r"optimization|convex|kkt|gradient|最优化|优化|凸|梯度"),
            ("discrete_math", r"discrete|graph|recurrence|logic|离散|图论|递推|逻辑"),
            ("numerical_analysis", r"numerical|interpolation|iteration|error estimate|数值分析|插值|迭代|误差"),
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
            "partial_differential_equations": ["sympy_calculus"],
            "calculus": ["sympy_calculus"],
            "real_analysis": ["sympy_calculus"],
            "linear_algebra": ["sympy_matrix"],
            "functional_analysis": ["sympy_matrix"],
            "number_theory": ["sympy_number_theory"],
            "complex_analysis": ["sympy_residue"],
            "combinatorics": ["sympy_combinatorics"],
            "probability_statistics": ["sympy_combinatorics"],
            "operations_research": ["sympy_matrix"],
            "ordinary_differential_equations": ["sympy_calculus"],
            "optimization": ["sympy_calculus", "sympy_matrix"],
            "numerical_analysis": ["sympy_matrix", "sympy_calculus"],
            "geometry": ["coordinate_checker"],
            "inequality": ["numeric_search"],
        }
        return tools.get(subject, [])

    @staticmethod
    def _fallback_methods(subject: str) -> List[str]:
        fallback = {
            "partial_differential_equations": ["separation_of_variables", "characteristics", "boundary_condition_check"],
            "topology": ["definition_check", "counterexample_search"],
            "operations_research": ["duality", "graph_model", "simplex_tableau"],
            "probability_statistics": ["distribution_table", "law_of_total_probability"],
            "inequality": ["sos", "numeric_search"],
            "geometry": ["coordinate", "vector"],
            "number_theory": ["case_split", "bruteforce_small"],
            "linear_algebra": ["row_reduction"],
            "calculus": ["numeric_check", "Taylor"],
            "real_analysis": ["epsilon_delta", "counterexample_search"],
            "functional_analysis": ["operator_norm", "definition_check"],
            "ordinary_differential_equations": ["integrating_factor", "characteristic_equation"],
            "optimization": ["KKT", "convexity_check"],
            "discrete_math": ["invariant", "induction"],
            "numerical_analysis": ["error_bound", "iteration_table"],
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
        return rule_solvers.RULE_CATALOG

    @staticmethod
    def _classify_subject(problem: str) -> str:
        rules = [
            ("partial_differential_equations", r"偏微分|PDE|partial differential|heat equation|wave equation|Laplace equation|热方程|波动方程"),
            ("complex_analysis", r"留数|residue|pole|极点|Laurent|解析|围道|contour|Cauchy"),
            ("topology", r"拓扑|紧致|连通|开集|闭集|同胚|compact|connected|topology|homeomorphism"),
            ("operations_research", r"运筹|线性规划|单纯形|对偶|网络流|operations research|linear programming|simplex|duality|network flow"),
            ("probability_statistics", r"统计|分布|方差|贝叶斯|随机变量|statistics|distribution|variance|Bayes|random variable"),
            ("ordinary_differential_equations", r"常微分|微分方程|ODE|ordinary differential|initial value"),
            ("calculus", r"积分|导数|极限|反函数|derivative|integral|limit|inverse function"),
            ("real_analysis", r"实分析|一致收敛|数列|级数|real analysis|uniform convergence|sequence|series"),
            ("linear_algebra", r"矩阵|行列式|特征值|秩|matrix|determinant|eigenvalue|rank"),
            ("functional_analysis", r"泛函分析|巴拿赫|希尔伯特|算子|functional analysis|Banach|Hilbert|operator"),
            ("number_theory", r"同余|模|gcd|最大公约数|欧拉函数|CRT|congruence"),
            ("abstract_algebra", r"有限域|\\mathbb\{F\}|群|环|域|field|group|ring"),
            ("combinatorics", r"排列|组合|概率|期望|容斥|permutation|combination|probability"),
            ("differential_geometry", r"微分几何|曲率|测地线|流形|differential geometry|curvature|geodesic|manifold"),
            ("optimization", r"最优化|优化|凸|KKT|梯度|optimization|convex|gradient"),
            ("discrete_math", r"离散|图论|递推|逻辑|discrete|graph|recurrence|logic"),
            ("numerical_analysis", r"数值分析|插值|迭代|误差|numerical|interpolation|iteration|error"),
            ("geometry", r"几何|三角形|圆|geometry|triangle|circle"),
            ("inequality", r"不等式|inequality|Cauchy|Jensen|AM-GM"),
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
        return rule_solvers.rule_priority_for_subject(subject)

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
    def _finish(
        cls,
        answer: str,
        trace: List[Dict],
        state: MathState | None = None,
        structured_result: StructuredResult | None = None,
    ) -> Dict:
        final_answer = cls._clean_answer(answer)
        if not final_answer:
            final_answer = "UNKNOWN"
        if structured_result is None:
            structured_result = StructuredResult.llm(
                final_answer,
                subject=(state.routes[-1].get("subject", "general") if state and state.routes else "general"),
                confidence=0.0,
                summary="未获得可验证候选时返回兜底答案。",
                hint="优先检查路由、规则命中和最终答案抽取是否失败。",
                metadata={"state_summary": cls._state_summary(state) if state else {}},
            )
        else:
            structured_result.final_answer = final_answer
        trace.append(
            {
                "step": "finalize",
                "content": {
                    "final_response": final_answer,
                    "structured_result": structured_result.to_dict(),
                    "state_summary": cls._state_summary(state) if state else {},
                },
            }
        )
        return {
            "final_response": final_answer,
            "structured_result": structured_result.to_dict(),
            "trace": trace,
        }

    @staticmethod
    def _structured_from_candidate(candidate: Dict, route: RouteDecision) -> StructuredResult:
        return StructuredResult.llm(
            candidate.get("answer", ""),
            subject=route.subject,
            subfield=route.subroutes[0].method if route.subroutes else "general",
            confidence=float(candidate.get("confidence_score", 0.0)),
            summary="由生成 agent 给出候选解答，并经 verifier/consensus 评分后选出。",
            hint="LLM 路线适合规则未覆盖的问题；后续应把高频成功路线沉淀为规则或工具。",
            checks=[
                {"type": "verifier_score", "passed": candidate.get("verifier_score", 0.0) > 0, "value": candidate.get("verifier_score", 0.0)},
                {"type": "consensus_score", "passed": candidate.get("consensus_score", 0.0) > 0, "value": candidate.get("consensus_score", 0.0)},
            ],
            metadata={
                "candidate_id": candidate.get("candidate_id", 0),
                "round": candidate.get("round", 0),
            },
        )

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
            response = self.policy_agent(
                f"题目：\n{problem}\n\n"
                f"{route_summary}"
                f"{rule_summary}"
                f"当前轮次：{round_id}，候选编号：{sample_id}\n"
                "请按候选路线生成严谨解答。每个关键步骤要给出理由，避免未证明除零、平方变号、定理条件缺失。\n"
                "请简洁作答，最后一行必须以 FINAL_ANSWER: 开头，冒号后只写答案。",
                temperature=self.config.policy_temperature,
                max_tokens=self.config.policy_max_tokens,
            )
            answer = self._extract_final_answer(response)
            if self._needs_answer_repair(answer):
                repaired = self._repair_answer(problem, response, idx, sample_id)
                if repaired:
                    answer = repaired
            candidates.append(
                {
                    "round": round_id,
                    "candidate_id": sample_id,
                    "content": response,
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
                        "response_preview": self._preview(response),
                        "response_tail": self._preview(response[-800:]),
                    },
                }
            )
        return candidates, trace

    def _repair_answer(self, problem: str, candidate: str, idx: int, sample_id: int) -> str:
        response = self.extractor_agent(
            "题目：\n"
            f"{problem}\n\n"
            "候选解答：\n"
            f"{candidate}\n\n"
            "请抽取候选解答的最终答案。",
            temperature=0.0,
            max_tokens=self.config.extractor_max_tokens,
        )
        answer = self._extract_final_answer(response)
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
            response = self.verifier_agent(
                "题目：\n"
                f"{problem}\n\n"
                "候选最终答案：\n"
                f"{candidate_answer}\n\n"
                "候选解答：\n"
                f"{candidate}\n\n"
                "请重点判断候选最终答案是否正确，候选解答是否支持该答案。\n"
                "请严格输出 JSON，不要输出 JSON 外的解释。",
                temperature=self.config.verifier_temperature,
                max_tokens=1024,
            )
            verdict = response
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
    def _try_rule_solve(cls, problem: str, route: RouteDecision) -> StructuredResult | None:
        return rule_solvers.solve_by_rules(problem, route.subject, route.rule_priority)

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
