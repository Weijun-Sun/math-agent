from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any, Dict, Iterable, List, Tuple

from llm_client import InternChatClient
from agent_core.math_types import StructuredResult
from agent_core import rule_solvers, router_taxonomy

POLICY_MAX_TOKENS_SINGLE = 2048
POLICY_MAX_TOKENS_MULTI = 4096
POLICY_MAX_TOKENS_COMPLEX = 6144
ANSWER_REPAIR_MAX_TOKENS = 1024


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
2. 正式输出必须先给出 FINAL_ANSWER 区块，再给出必要的简洁推导。
3. 不要写 "The user wants me"、"Analysis"、"Drafting"、"Let's check"、草稿、计划、检查、行数统计或格式说明。
4. 单题使用 `FINAL_ANSWER: <答案>`。
5. 多题或长表达式使用：
FINAL_ANSWER:
1. ...
2. ...
6. 多问必须按题目顺序完整编号，不能遗漏任何一问。
7. 不要复述这些格式要求，不要输出占位符，不要在 FINAL_ANSWER 区块之前输出任务分析。
"""

EXTRACT_PROMPT = """你是数学读题 Agent。
请把题目解析成结构化状态，只做读题和识别，不要求解。

请严格输出 JSON 对象，字段如下：
{
  "problem_type": ["..."],
  "variables": ["..."],
  "conditions": ["..."],
  "target": "...",
  "parts": [
    {
      "id": 1,
      "label": "1",
      "target": "...",
      "answer_type": "expression"
    }
  ],
  "part_count": 1,
  "is_multi_part": false,
  "answer_format": "single",
  "domain": "...",
  "difficulty": "...",
  "possible_methods": ["..."]
}

要求：
1. problem_type、variables、conditions、possible_methods 必须是 JSON 数组。
2. parts 必须是 JSON 数组；如果题目只有一个问题，也要返回长度为 1 的 parts。
3. 如果信息缺失，请给出空数组或保守字符串，如 "unknown"。
4. 如果题目明显包含多个小问，is_multi_part 必须为 true，answer_format 必须为 "multi_part"。
5. 不要输出 JSON 以外的任何解释。
"""

EXTRACTOR_PROMPT = """你是一个答案抽取器。
请从候选解答中整理数学题的最终答案。

要求：
1. 只输出 FINAL_ANSWER 答案块，不要解释。
2. 如果是单个短答案，输出：FINAL_ANSWER: <答案>
3. 如果是多个小问、坐标列表、级数、积分结果或长表达式，输出：
FINAL_ANSWER:
1. ...
2. ...
4. 不要重新解题，只根据候选解答已经推出的结论整理答案。
5. 不要改写数学结构，不要把 \frac{a}{b} 改成 a/b，不要删除分母括号，不要改写上下标结合关系。
6. 如果候选解答没有显式 FINAL_ANSWER，但正文中已经出现完整结论，必须把这个结论整理出来。
7. 如果候选解答被截断，但截断前已经出现完整最终表达式，也要抽取这个完整表达式。
8. 如果题目要求多个小问，必须尽量输出所有小问；不要只输出一个数字或一个系数。
9. 如果候选解答确实没有推出明确结论，输出：FINAL_ANSWER: UNKNOWN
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
    policy_max_tokens: int = POLICY_MAX_TOKENS_SINGLE
    extractor_max_tokens: int = ANSWER_REPAIR_MAX_TOKENS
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
    parts: List[ProblemPart] = field(default_factory=list)
    part_count: int = 1
    is_multi_part: bool = False
    answer_format: str = "single"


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
    subfield: str
    difficulty: str
    rule_priority: List[str]
    candidate_count: int
    verifier_enabled: bool
    verifier_profile: str = "llm_judge"
    answer_format: str = "auto"
    part_count: int = 1
    is_multi_part: bool = False
    part_formats: List[str] = field(default_factory=list)
    subroutes: List[MethodRoute] = field(default_factory=list)
    need_tools: List[str] = field(default_factory=list)
    fallback: List[str] = field(default_factory=list)


@dataclass
class ProblemPart:
    id: int
    label: str
    target: str
    answer_type: str = "expression"


@dataclass
class MathState:
    raw_problem: str
    parsed: Dict[str, Any] = field(default_factory=dict)
    routes: List[Dict[str, Any]] = field(default_factory=list)
    rules: List[Dict[str, Any]] = field(default_factory=list)
    attempts: List[Dict[str, Any]] = field(default_factory=list)
    candidate_pool: List[Dict[str, Any]] = field(default_factory=list)
    best_observed_candidate: Dict[str, Any] | None = None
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
                    "subfield": route.subfield,
                    "difficulty": route.difficulty,
                    "rule_priority": route.rule_priority,
                    "candidate_count": route.candidate_count,
                    "verifier_enabled": route.verifier_enabled,
                    "verifier_profile": route.verifier_profile,
                    "answer_format": route.answer_format,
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
            rule_candidate = {
                "round": 0,
                "candidate_id": 0,
                "source": "rule_agent",
                "raw_response": rule_result.solution_summary,
                "raw_answer": rule_result.final_answer,
                "raw_policy_answer": "",
                "content": rule_result.solution_summary,
                "answer": rule_result.final_answer,
                "answer_valid": True,
                "precheck_valid": True,
                "passed_threshold": True,
                "failure_type": "",
                "missing_parts": [],
                "confidence_score": 1.0,
                "verifier_score": 1.0,
                "consensus_score": 1.0,
                "route_subject": route.subject,
                "route_subfield": route.subfield,
                "verifier_profile": route.verifier_profile,
                "answer_format": route.answer_format,
            }
            state.candidate_pool.append(rule_candidate)
            state.best_observed_candidate = rule_candidate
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
                        "route_subfield": route.subfield,
                        "structured_result": rule_result.to_dict(),
                        "applicable_rules": rule_context.applicable_rules,
                        "forbidden_steps": rule_context.forbidden_steps,
                    },
                }
            )
            self._select_candidate_from_pool(state.candidate_pool, trace, route)
            return self._finish(rule_result.final_answer, trace, state, rule_result)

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

            candidates, generation_trace = self._generate_candidates(problem, idx, round_route, rule_context, parsed, round_id)
            trace.extend(generation_trace)
            state.attempts.extend(candidates)

            if not candidates:
                state.errors.append({"round": round_id, "type": "empty_generation", "message": "No candidates generated."})
                continue

            scored_candidates, scoring_trace = self._score_candidates(problem, candidates, idx, round_route)
            trace.extend(scoring_trace)
            state.candidate_pool.extend(scored_candidates)

            best = self._select_final_candidate(scored_candidates, trace, round_id=round_id)
            accepted = [candidate for candidate in scored_candidates if self._candidate_is_acceptable(candidate, round_route)]
            if accepted:
                repair_hint = ""
                continue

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

        selected, best_observed = self._select_candidate_from_pool(state.candidate_pool, trace, route)
        state.best_observed_candidate = best_observed
        if selected:
            state.verified_solution = selected
            structured = self._structured_from_candidate(selected, route)
            return self._finish(selected["answer"], trace, state, structured)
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

        parts = self._parts_from_json(parsed_json.get("parts"))
        if not parts:
            parts = fallback.parts
        if not parts:
            parts = [ProblemPart(id=1, label="", target=str(parsed_json.get("target") or fallback.target), answer_type="expression")]
        part_count = self._safe_int(parsed_json.get("part_count"), len(parts))
        part_count = max(1, part_count)
        is_multi_part = bool(parsed_json.get("is_multi_part", part_count > 1)) or part_count > 1
        answer_format = str(parsed_json.get("answer_format") or fallback.answer_format or "single")
        if is_multi_part:
            answer_format = "multi_part"

        return ParsedProblem(
            problem_type=self._string_list(parsed_json.get("problem_type")) or fallback.problem_type,
            variables=self._string_list(parsed_json.get("variables")) or fallback.variables,
            conditions=self._string_list(parsed_json.get("conditions")) or fallback.conditions,
            target=str(parsed_json.get("target") or fallback.target),
            domain=str(parsed_json.get("domain") or fallback.domain),
            difficulty=str(parsed_json.get("difficulty") or fallback.difficulty),
            possible_methods=self._string_list(parsed_json.get("possible_methods")) or fallback.possible_methods,
            parts=parts,
            part_count=part_count,
            is_multi_part=is_multi_part,
            answer_format=answer_format,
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
        parts = self._heuristic_parts(problem, target)
        is_multi_part = len(parts) > 1
        return ParsedProblem(
            problem_type=[subject],
            variables=variables[:12],
            conditions=list(dict.fromkeys(conditions))[:12],
            target=target,
            domain=self._infer_domain(problem),
            difficulty=self._estimate_difficulty(problem, subject),
            possible_methods=self._methods_for_subject(subject),
            parts=parts,
            part_count=len(parts),
            is_multi_part=is_multi_part,
            answer_format="multi_part" if is_multi_part else "single",
        )

    @staticmethod
    def _safe_int(value: Any, default: int = 1) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    @classmethod
    def _parts_from_json(cls, value: Any) -> List[ProblemPart]:
        if not isinstance(value, list):
            return []
        parts: List[ProblemPart] = []
        for index, item in enumerate(value, start=1):
            if not isinstance(item, dict):
                continue
            target = str(item.get("target") or "").strip()
            if not target:
                continue
            part_id = cls._safe_int(item.get("id"), index)
            label = str(item.get("label") or (str(part_id) if len(value) > 1 else "")).strip()
            answer_type = str(item.get("answer_type") or cls._infer_answer_type(target)).strip() or "expression"
            parts.append(ProblemPart(id=part_id, label=label, target=target, answer_type=answer_type))
        return parts

    @classmethod
    def _heuristic_parts(cls, problem: str, fallback_target: str = "unknown") -> List[ProblemPart]:
        markers = list(re.finditer(r"(?<!\d)(\d+)[\.\)]\s+", problem))
        parts: List[ProblemPart] = []
        for index, marker in enumerate(markers):
            start = marker.end()
            end = markers[index + 1].start() if index + 1 < len(markers) else len(problem)
            chunk = problem[start:end].strip(" \n\r\t;；。")
            if not chunk:
                continue
            label = marker.group(1)
            parts.append(
                ProblemPart(
                    id=cls._safe_int(label, index + 1),
                    label=label,
                    target=chunk,
                    answer_type=cls._infer_answer_type(chunk),
                )
            )
        if parts:
            return parts
        derivative_r = re.search(r"d\s*z\s*/\s*d\s*r|\\frac\s*\{\s*d\s*z\s*\}\s*\{\s*d\s*r\s*\}", problem, flags=re.IGNORECASE)
        derivative_theta = re.search(
            r"d\s*z\s*/\s*d\s*\\?theta|\\frac\s*\{\s*d\s*z\s*\}\s*\{\s*d\s*\\theta\s*\}",
            problem,
            flags=re.IGNORECASE,
        )
        if derivative_r and derivative_theta:
            return [
                ProblemPart(id=1, label="1", target="find dz/dr", answer_type="expression"),
                ProblemPart(id=2, label="2", target="find dz/dtheta", answer_type="expression"),
            ]
        if re.search(r"taylor|泰勒", problem, flags=re.IGNORECASE) and re.search(
            r"accuracy|error|remainder|estimate|误差|余项|估计",
            problem,
            flags=re.IGNORECASE,
        ):
            return [
                ProblemPart(id=1, label="1", target="write the Taylor expansion", answer_type="series"),
                ProblemPart(id=2, label="2", target="estimate the error or remainder", answer_type="bound"),
            ]
        return [ProblemPart(id=1, label="", target=fallback_target, answer_type=cls._infer_answer_type(fallback_target))]

    @staticmethod
    def _infer_answer_type(text: str) -> str:
        lowered = text.lower()
        if re.search(r"fourier|series|sum|级数|求和", lowered):
            return "series"
        if re.search(r"derivative|partial|dz|d\\theta|d r|导数|偏导", lowered):
            return "expression"
        if re.search(r"coordinate|point|saddle|maximum|minimum|坐标|极值|鞍点", lowered):
            return "classification_or_points"
        if re.search(r"error|accuracy|remainder|误差|余项", lowered):
            return "bound"
        if re.search(r"limit|integral|evaluate|compute|find|计算|求", lowered):
            return "expression"
        return "expression"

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
        return router_taxonomy.methods_for_subject(subject)

    @staticmethod
    def _methods_for_subfield(subfield: str) -> List[str]:
        return router_taxonomy.methods_for_subfield(subfield)

    def _route_problem(self, problem: str, parsed: ParsedProblem | None = None) -> RouteDecision:
        subject = self._classify_subject(problem)
        if parsed and parsed.problem_type:
            normalized_types = [self._normalize_problem_type(item) for item in parsed.problem_type]
            subject = next((item for item in normalized_types if item != "general"), subject)
        subfield = self._classify_subfield(problem, subject)
        difficulty = self._estimate_difficulty(problem, subject)
        if parsed and parsed.difficulty in {"easy", "medium", "hard"}:
            difficulty = parsed.difficulty
        candidate_count = self._decide_candidate_count(subject, difficulty)
        subroutes = self._build_subroutes(subject, subfield, parsed)
        rule_priority = self._rule_priority_for_subfield(subfield) or self._rule_priority_for_subject(subject)
        need_tools = self._tools_for_subfield(subfield) or self._tools_for_subject(subject)
        fallback = self._fallback_methods_for_subfield(subfield) or self._fallback_methods(subject)
        verifier_profile = self._verifier_profile_for_subfield(subfield)
        answer_format = "multi_part" if parsed and parsed.is_multi_part else self._answer_format_for_subfield(subfield)
        part_count = parsed.part_count if parsed else 1
        part_formats = [part.answer_type for part in parsed.parts] if parsed and parsed.parts else []
        return RouteDecision(
            subject=subject,
            subfield=subfield,
            difficulty=difficulty,
            rule_priority=rule_priority,
            candidate_count=candidate_count,
            verifier_enabled=self.config.enable_verifier,
            verifier_profile=verifier_profile,
            answer_format=answer_format,
            part_count=part_count,
            is_multi_part=bool(parsed.is_multi_part) if parsed else False,
            part_formats=part_formats,
            subroutes=subroutes,
            need_tools=need_tools,
            fallback=fallback,
        )

    @staticmethod
    def _normalize_problem_type(value: str) -> str:
        return router_taxonomy.normalize_problem_type(value)

    @staticmethod
    def _classify_subfield(problem: str, subject: str) -> str:
        return router_taxonomy.classify_subfield(problem, subject)

    def _build_subroutes(self, subject: str, subfield: str, parsed: ParsedProblem | None = None) -> List[MethodRoute]:
        methods = parsed.possible_methods if parsed and parsed.possible_methods else self._methods_for_subfield(subfield)
        if not methods:
            methods = self._methods_for_subject(subject)
        priorities = []
        for rank, method in enumerate(methods[:4]):
            priorities.append(MethodRoute(method=method, priority=round(max(0.35, 0.9 - rank * 0.15), 2)))
        return priorities

    @staticmethod
    def _tools_for_subject(subject: str) -> List[str]:
        return router_taxonomy.tools_for_subject(subject)

    @staticmethod
    def _tools_for_subfield(subfield: str) -> List[str]:
        return router_taxonomy.tools_for_subfield(subfield)

    @staticmethod
    def _fallback_methods(subject: str) -> List[str]:
        return router_taxonomy.fallback_methods(subject)

    @staticmethod
    def _fallback_methods_for_subfield(subfield: str) -> List[str]:
        return router_taxonomy.fallback_methods_for_subfield(subfield)

    @staticmethod
    def _verifier_profile_for_subfield(subfield: str) -> str:
        spec = router_taxonomy.get_subfield_spec(subfield)
        return spec.verifier_profile if spec else "llm_judge"

    @staticmethod
    def _answer_format_for_subfield(subfield: str) -> str:
        spec = router_taxonomy.get_subfield_spec(subfield)
        return spec.answer_format if spec else "auto"

    @staticmethod
    def _route_to_dict(route: RouteDecision) -> Dict[str, Any]:
        return {
            "subject": route.subject,
            "subfield": route.subfield,
            "difficulty": route.difficulty,
            "rule_priority": route.rule_priority,
            "candidate_count": route.candidate_count,
            "verifier_enabled": route.verifier_enabled,
            "verifier_profile": route.verifier_profile,
            "answer_format": route.answer_format,
            "part_count": route.part_count,
            "is_multi_part": route.is_multi_part,
            "part_formats": route.part_formats,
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
        return router_taxonomy.classify_subject(problem)

    @staticmethod
    def _estimate_difficulty(problem: str, subject: str) -> str:
        if len(problem) > 600:
            return "hard"
        if router_taxonomy.is_medium_by_default(subject):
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
        return router_taxonomy.rule_priority_for_subject(subject)

    @staticmethod
    def _rule_priority_for_subfield(subfield: str) -> List[str]:
        return router_taxonomy.rule_priority_for_subfield(subfield)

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
            round_id = int(candidate.get("round", 0))
            stable_candidate_id = int(candidate.get("candidate_id", candidate_id))
            verifier_score = 0.0
            verify_trace = []
            answer = str(candidate.get("answer", ""))
            structure = self._validate_answer_structure(answer, route)
            answer_valid = bool(answer) and not self._is_bad_short_answer(answer)
            precheck_valid = structure["valid"]
            failure_type = str(structure["issues"][0]["type"]) if structure["issues"] else ""
            verifier_votes: List[bool] = []
            verifier_disagreement = False

            if not precheck_valid:
                verify_trace.append(
                    {
                        "step": f"verifier_precheck_{round_id}_{stable_candidate_id}",
                        "content": {
                            "round": round_id,
                            "candidate_id": stable_candidate_id,
                            "candidate_answer": answer,
                            "valid": False,
                            "failure_type": failure_type,
                            "missing_parts": structure["missing_parts"],
                            "issues": structure["issues"],
                            "repair_hint": "重新抽取或重新生成完整 FINAL_ANSWER。",
                        },
                    }
                )
            elif route.verifier_enabled:
                verifier_score, verify_trace = self._verify_candidate(
                    problem,
                    candidate["content"],
                    answer,
                    idx,
                    stable_candidate_id,
                    round_id,
                    route,
                )
                verifier_votes = [
                    bool(event.get("content", {}).get("valid"))
                    for event in verify_trace
                    if str(event.get("step", "")).startswith("verifier_call_")
                ]
                verifier_disagreement = bool(verifier_votes) and any(verifier_votes) and not all(verifier_votes)
            confidence = 0.65 * verifier_score + 0.35 * consensus_scores.get(candidate["answer"], 0.0)
            if not route.verifier_enabled:
                confidence = consensus_scores.get(candidate["answer"], 0.0)
            if not route.verifier_enabled:
                passed_threshold = bool(precheck_valid)
            else:
                required_score = 1.0 if self.config.verifier_voting_times > 1 else self.config.verifier_accept_threshold
                passed_threshold = bool(precheck_valid) and verifier_score >= required_score and not verifier_disagreement
            scored_candidates.append(
                {
                    "round": round_id,
                    "candidate_id": stable_candidate_id,
                    "source": candidate.get("source", "policy_agent"),
                    "raw_response": candidate.get("raw_response", candidate.get("content", "")),
                    "raw_answer": candidate.get("raw_answer", ""),
                    "raw_policy_answer": candidate.get("raw_policy_answer", ""),
                    "content": candidate["content"],
                    "answer": answer,
                    "answer_valid": answer_valid,
                    "precheck_valid": precheck_valid,
                    "passed_threshold": passed_threshold,
                    "failure_type": failure_type,
                    "missing_parts": structure["missing_parts"],
                    "structure_issues": structure["issues"],
                    "verifier_votes": verifier_votes,
                    "verifier_disagreement": verifier_disagreement,
                    "confidence_score": confidence,
                    "verifier_score": verifier_score,
                    "consensus_score": consensus_scores.get(candidate["answer"], 0.0),
                    "route_subject": candidate.get("route_subject", route.subject),
                    "route_subfield": candidate.get("route_subfield", route.subfield),
                    "verifier_profile": route.verifier_profile,
                    "answer_format": route.answer_format,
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
                "step": f"select_final_response_{round_id}",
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

    @staticmethod
    def _candidate_rank(candidate: Dict) -> Tuple[int, int, float, float, int]:
        return (
            int(bool(candidate.get("passed_threshold"))),
            int(bool(candidate.get("precheck_valid"))),
            float(candidate.get("confidence_score", 0.0)),
            float(candidate.get("verifier_score", 0.0)),
            -int(candidate.get("round", 0)),
        )

    def _select_candidate_from_pool(
        self,
        candidate_pool: List[Dict],
        trace: List[Dict],
        route: RouteDecision,
    ) -> Tuple[Dict | None, Dict | None]:
        if not candidate_pool:
            trace.append(
                {
                    "step": "candidate_pool_summary",
                    "content": {
                        "candidate_count": 0,
                        "accepted_count": 0,
                        "selected_round": None,
                        "selected_candidate_id": None,
                        "selected_answer": None,
                        "best_observed_round": None,
                        "best_observed_candidate_id": None,
                        "best_observed_answer": None,
                    },
                }
            )
            return None, None

        observed_candidates = [
            candidate
            for candidate in candidate_pool
            if candidate.get("answer_valid") and candidate.get("precheck_valid")
        ]
        accepted_candidates = [candidate for candidate in observed_candidates if candidate.get("passed_threshold")]

        best_observed = max(observed_candidates, key=self._candidate_rank, default=None)
        selected = max(accepted_candidates, key=self._candidate_rank, default=None)

        trace.append(
            {
                "step": "candidate_pool_summary",
                "content": {
                    "candidate_count": len(candidate_pool),
                    "observed_count": len(observed_candidates),
                    "accepted_count": len(accepted_candidates),
                    "selected_round": selected.get("round") if selected else None,
                    "selected_candidate_id": selected.get("candidate_id") if selected else None,
                    "selected_answer": selected.get("answer") if selected else None,
                    "best_observed_round": best_observed.get("round") if best_observed else None,
                    "best_observed_candidate_id": best_observed.get("candidate_id") if best_observed else None,
                    "best_observed_answer": best_observed.get("answer") if best_observed else None,
                    "route_subject": route.subject,
                    "route_subfield": route.subfield,
                },
            }
        )

        if selected:
            return selected, best_observed
        return None, best_observed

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
                subfield=(state.routes[-1].get("subfield", "general") if state and state.routes else "general"),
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
            subject=candidate.get("route_subject", route.subject),
            subfield=candidate.get("route_subfield", route.subfield),
            confidence=float(candidate.get("confidence_score", 0.0)),
            summary="由生成 agent 给出候选解答，并经 verifier/consensus 评分后选出。",
            hint="LLM 路线适合规则未覆盖的问题；后续应把高频成功路线沉淀为规则或工具。",
            checks=[
                {"type": "verifier_score", "passed": bool(candidate.get("passed_threshold", False)), "value": candidate.get("verifier_score", 0.0)},
                {"type": "consensus_score", "passed": candidate.get("consensus_score", 0.0) > 0, "value": candidate.get("consensus_score", 0.0)},
            ],
            metadata={
                "candidate_id": candidate.get("candidate_id", 0),
                "round": candidate.get("round", 0),
                "verifier_profile": candidate.get("verifier_profile", route.verifier_profile),
                "answer_format": candidate.get("answer_format", route.answer_format),
                "raw_answer": candidate.get("raw_answer", ""),
                "raw_policy_answer": candidate.get("raw_policy_answer", ""),
            },
        )

    def _generate_candidates(
        self,
        problem: str,
        idx: int,
        route: RouteDecision | None = None,
        rule_context: RuleContext | None = None,
        parsed: ParsedProblem | None = None,
        round_id: int = 0,
    ) -> Tuple[List[Dict], List[Dict]]:
        candidates = []
        trace = []
        sample_times = route.candidate_count if route else self.config.policy_sample_times
        for sample_id in range(sample_times):
            route_summary = ""
            if route:
                part_text = ""
                if parsed and parsed.parts:
                    part_lines = [f"{part.label or part.id}. {part.target}" for part in parsed.parts]
                    part_text = "题目子问题：\n" + "\n".join(part_lines) + "\n"
                route_summary = (
                    f"题型判断：{route.subject}\n"
                    f"子领域判断：{route.subfield}\n"
                    f"小问数量：{route.part_count}\n"
                    f"多问题格式：{route.answer_format}\n"
                    f"候选路线：{', '.join(subroute.method for subroute in route.subroutes) or 'direct_reasoning'}\n"
                    f"可用工具：{', '.join(route.need_tools) or 'none'}\n"
                    f"验证画像：{route.verifier_profile}\n"
                    f"答案格式：{route.answer_format}\n"
                    f"{part_text}"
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
                "请先输出完整 FINAL_ANSWER 区块，再给出必要的简洁推导。\n"
                "多问题目必须按顺序完整编号，不能遗漏任何一问。\n"
                "不要输出任务分析、思考过程、计划、检查、元解释或格式说明。",
                temperature=self.config.policy_temperature,
                max_tokens=self._policy_max_tokens_for_route(route),
            )
            raw_answer, answer = self._extract_final_answer_details(response)
            raw_policy_answer = raw_answer
            repair_event = None
            precheck_valid = not self._needs_answer_repair(answer)
            if not precheck_valid:
                repaired, repair_event = self._repair_answer(problem, response, idx, sample_id, route, parsed, round_id)
                if repaired and repaired[1]:
                    raw_answer = repaired[0]
                    answer = repaired[1]
                    precheck_valid = not self._needs_answer_repair(answer)
            candidates.append(
                {
                    "round": round_id,
                    "candidate_id": sample_id,
                    "source": "policy_agent",
                    "raw_response": response,
                    "raw_policy_answer": raw_policy_answer,
                    "raw_answer": raw_answer,
                    "content": response,
                    "answer": answer,
                    "answer_valid": bool(answer) and not self._is_bad_short_answer(answer),
                    "precheck_valid": precheck_valid,
                    "failure_type": "" if precheck_valid else "invalid_final_answer",
                    "route_subject": route.subject if route else "general",
                    "route_subfield": route.subfield if route else "general",
                }
            )
            if repair_event:
                trace.append(repair_event)
            trace.append(
                {
                    "step": f"policy_call_{round_id}_{sample_id}",
                    "content": {
                        "round": round_id,
                        "candidate_id": sample_id,
                        "raw_answer": raw_answer,
                        "answer": answer,
                        "precheck_valid": precheck_valid,
                        "route_subject": route.subject if route else "general",
                        "route_subfield": route.subfield if route else "general",
                        "answer_format": route.answer_format if route else "auto",
                        "response_preview": self._preview(response),
                        "response_tail": self._preview(response[-800:]),
                    },
                }
            )
        return candidates, trace

    @staticmethod
    def _policy_max_tokens_for_route(route: RouteDecision | None) -> int:
        if not route:
            return POLICY_MAX_TOKENS_SINGLE
        if route.part_count >= 3:
            return POLICY_MAX_TOKENS_COMPLEX
        if route.is_multi_part or route.part_count == 2:
            return POLICY_MAX_TOKENS_MULTI
        return POLICY_MAX_TOKENS_SINGLE

    def _repair_answer(
        self,
        problem: str,
        candidate: str,
        idx: int,
        sample_id: int,
        route: RouteDecision | None = None,
        parsed: ParsedProblem | None = None,
        round_id: int = 0,
    ) -> Tuple[Tuple[str, str], Dict]:
        route_summary = ""
        if route:
            route_summary = (
                f"题型：{route.subject}\n"
                f"子领域：{route.subfield}\n"
                f"期望答案格式：{route.answer_format}\n"
            )
        part_summary = ""
        if parsed and parsed.parts:
            part_summary = "子问题：\n" + "\n".join(f"{part.label or part.id}. {part.target}" for part in parsed.parts) + "\n"
        response = self.extractor_agent(
            "题目：\n"
            f"{problem}\n\n"
            f"{route_summary}"
            f"{part_summary}"
            "候选解答：\n"
            f"{candidate}\n\n"
            "请只根据候选解答中已经完成的推导和计算整理最终答案。"
            "如果候选解答已经得到完整表达式但没有写 FINAL_ANSWER，也必须整理出来。",
            temperature=0.0,
            max_tokens=max(self.config.extractor_max_tokens, ANSWER_REPAIR_MAX_TOKENS),
        )
        raw_answer, answer = self._extract_final_answer_details(response)
        event = {
            "step": f"answer_repair_{round_id}_{sample_id}",
            "content": {
                "round": round_id,
                "candidate_id": sample_id,
                "raw_answer": raw_answer,
                "answer": answer,
                "answer_valid": bool(answer) and not self._is_bad_short_answer(answer),
                "needs_repair": self._needs_answer_repair(answer),
                "response_preview": self._preview(response, limit=600),
            },
        }
        if self._needs_answer_repair(answer):
            return ("", ""), event
        return (raw_answer, answer), event

    def _verify_candidate(
        self,
        problem: str,
        candidate: str,
        candidate_answer: str,
        idx: int,
        candidate_id: int,
        round_id: int,
        route: RouteDecision | None = None,
    ) -> Tuple[float, List[Dict]]:
        votes = []
        trace = []
        if self._needs_answer_repair(candidate_answer):
            return 0.0, [
                {
                    "step": f"verifier_precheck_{round_id}_{candidate_id}",
                    "content": {
                        "round": round_id,
                        "candidate_id": candidate_id,
                        "candidate_answer": candidate_answer,
                        "valid": False,
                        "issues": [
                            {
                                "type": "invalid_final_answer",
                                "message": "Candidate final answer is empty, incomplete, or a process word.",
                            }
                        ],
                        "repair_hint": "重新抽取或重新生成明确的 FINAL_ANSWER。",
                    },
                }
            ]
        for vote_id in range(self.config.verifier_voting_times):
            response = self.verifier_agent(
                "题目：\n"
                f"{problem}\n\n"
                "候选最终答案：\n"
                f"{candidate_answer}\n\n"
                "候选解答：\n"
                f"{candidate}\n\n"
                f"题型：{route.subject if route else 'general'}\n"
                f"子领域：{route.subfield if route else 'general'}\n"
                f"验证画像：{route.verifier_profile if route else 'llm_judge'}\n"
                f"期望答案格式：{route.answer_format if route else 'auto'}\n\n"
                "请重点判断候选最终答案本身是否正确、完整，并且候选解答是否支持该答案。\n"
                "如果候选最终答案只是符号、过程词、截断片段，或没有回答题目所有小问，必须判 B。\n"
                "请严格输出 JSON，不要输出 JSON 外的解释。",
                temperature=self.config.verifier_temperature,
                max_tokens=1024,
            )
            verdict = response
            parsed = self._parse_verifier_response(verdict)
            votes.append(parsed.valid)
            trace.append(
                {
                    "step": f"verifier_call_{round_id}_{candidate_id}_{vote_id}",
                    "content": {
                        "round": round_id,
                        "candidate_id": candidate_id,
                        "candidate_answer": candidate_answer,
                        "route_subject": route.subject if route else "general",
                        "route_subfield": route.subfield if route else "general",
                        "verifier_profile": route.verifier_profile if route else "llm_judge",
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
        if not candidate.get("precheck_valid", False):
            return False
        if not route.verifier_enabled:
            return True
        return candidate.get("passed_threshold", False)

    @staticmethod
    def _check_answer_completeness(answer: str, route: RouteDecision) -> Dict[str, Any]:
        if not route.is_multi_part or route.part_count <= 1:
            return {"complete": bool(answer.strip()), "missing_parts": []}
        missing_parts = []
        for part_id in range(1, route.part_count + 1):
            patterns = [
                rf"(?m)(?:^|\n)\s*{part_id}\s*[\.\)、:：]\s*\S+",
                rf"\b{part_id}\s*[\.\)、:：]\s*\S+",
            ]
            if not any(re.search(pattern, answer) for pattern in patterns):
                missing_parts.append(part_id)
        return {"complete": not missing_parts and bool(answer.strip()), "missing_parts": missing_parts}

    @classmethod
    def _validate_answer_structure(cls, answer: str, route: RouteDecision) -> Dict[str, Any]:
        issues = []
        missing_parts: List[int] = []
        text = answer.strip()

        if not text:
            issues.append({"type": "empty_answer", "message": "Final answer is empty."})
        if cls._is_placeholder_answer(text):
            issues.append({"type": "placeholder_answer", "message": "Final answer contains a placeholder."})
        if cls._is_bad_short_answer(text):
            issues.append({"type": "process_word_answer", "message": "Final answer is a process word, not a result."})
        if text and not cls._delimiters_balanced(text):
            issues.append({"type": "unbalanced_delimiters", "message": "Final answer has unbalanced (), [] or {}."})
        if text and cls._has_incomplete_latex(text):
            issues.append({"type": "incomplete_latex", "message": "Final answer has incomplete LaTeX syntax."})
        if text and cls._has_dangling_ending(text):
            issues.append({"type": "truncated_answer", "message": "Final answer appears truncated."})

        completeness = cls._check_answer_completeness(text, route)
        missing_parts = completeness["missing_parts"]
        if not completeness["complete"]:
            issues.append(
                {
                    "type": "incomplete_multi_part",
                    "message": "Final answer does not answer all required parts.",
                }
            )

        return {"valid": not issues, "issues": issues, "missing_parts": missing_parts}

    @staticmethod
    def _delimiters_balanced(text: str) -> bool:
        pairs = {")": "(", "]": "[", "}": "{"}
        stack = []
        escaped = False
        for char in text:
            if escaped:
                escaped = False
                continue
            if char == "\\":
                escaped = True
                continue
            if char in "([{":
                stack.append(char)
            elif char in pairs:
                if not stack or stack[-1] != pairs[char]:
                    return False
                stack.pop()
        return not stack

    @staticmethod
    def _has_incomplete_latex(text: str) -> bool:
        stripped = text.strip()
        if re.search(r"\\(?:frac|sqrt|sum|int|left|right)\s*$", stripped):
            return True
        if re.search(r"\\(?:frac|sqrt)\s*\{[^{}]*$", stripped):
            return True
        if re.search(r"\\frac\s*\{[^{}]*\}\s*\{[^{}]*$", stripped):
            return True
        if re.search(r"\\sum\s*_\s*\{[^{}]*$", stripped):
            return True
        if stripped.count("$$") % 2 != 0:
            return True
        single_dollars = len(re.findall(r"(?<!\\)\$(?!\$)", stripped))
        return single_dollars % 2 != 0

    @staticmethod
    def _has_dangling_ending(text: str) -> bool:
        stripped = text.strip()
        if re.search(r"(?:[+\-=*/^_]|\\frac|\\sqrt|\\sum|\\int)\s*$", stripped):
            return True
        if re.search(r"[A-Za-z0-9]\\\s*$", stripped):
            return True
        if re.search(r"[A-Za-z]\s*\(\s*$", stripped):
            return True
        return False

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
            subfield=route.subfield,
            difficulty=route.difficulty,
            rule_priority=route.rule_priority,
            candidate_count=route.candidate_count,
            verifier_enabled=route.verifier_enabled,
            verifier_profile=route.verifier_profile,
            answer_format=route.answer_format,
            part_count=route.part_count,
            is_multi_part=route.is_multi_part,
            part_formats=route.part_formats,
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
            "latest_subject": state.routes[-1].get("subject", "general") if state.routes else "general",
            "latest_subfield": state.routes[-1].get("subfield", "general") if state.routes else "general",
            "route_count": len(state.routes),
            "rule_context_count": len(state.rules),
            "attempt_count": len(state.attempts),
            "candidate_pool_count": len(state.candidate_pool),
            "error_count": len(state.errors),
            "has_verified_solution": state.verified_solution is not None,
            "best_observed_candidate_id": state.best_observed_candidate.get("candidate_id") if state.best_observed_candidate else None,
            "best_observed_round": state.best_observed_candidate.get("round") if state.best_observed_candidate else None,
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
        _, answer = cls._extract_final_answer_details(text)
        return answer

    @classmethod
    def _extract_final_answer_details(cls, text: str) -> Tuple[str, str]:
        candidates: List[Tuple[str, str]] = []

        final_block = cls._final_answer_block(text)
        if final_block:
            answer = cls._answer_from_explicit_fragment(final_block)
            candidates.append((final_block.strip(), answer))

        inline_patterns = [
            r"^\s*FINAL ANSWER\s+(?:IS|SEEMS TO BE)\s+(.+?)\s*$",
            r"^\s*最终答案\s*[:：为是]\s*(.+?)\s*$",
        ]
        for pattern in inline_patterns:
            for match in re.finditer(pattern, text, flags=re.IGNORECASE | re.MULTILINE):
                raw = match.group(1).strip()
                answer = cls._answer_from_explicit_fragment(raw)
                candidates.append((raw, answer))

        for raw in cls._conclusion_answer_candidates(text):
            answer = cls._answer_from_explicit_fragment(raw)
            candidates.append((raw, answer))

        for raw, candidate in candidates:
            cleaned = cls._clean_answer(candidate)
            if cleaned:
                return raw, cleaned
        return "", ""

    @classmethod
    def _conclusion_answer_candidates(cls, text: str) -> List[str]:
        candidates: List[str] = []
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        markers = (
            "therefore",
            "thus",
            "hence",
            "so ",
            "result",
            "conclusion",
            "final result",
            "最终答案",
            "因此",
            "所以",
            "故",
            "结论",
            "结果",
            "答案为",
            "得到",
            "可得",
            "于是",
        )
        strong_markers = (
            "final answer",
            "final result",
            "result",
            "最终答案",
            "答案为",
        )
        for index, line in enumerate(lines):
            lower = line.lower()
            if any(marker in lower for marker in markers):
                strong = any(marker in lower for marker in strong_markers)
                tail = line
                if ":" in tail:
                    tail = tail.split(":", 1)[1].strip()
                elif "：" in tail:
                    tail = tail.split("：", 1)[1].strip()
                if tail and cls._is_reliable_fallback_answer(tail, allow_plain_number=strong):
                    candidates.append(tail)
                    continue
                if index + 1 < len(lines) and cls._is_reliable_fallback_answer(lines[index + 1], allow_plain_number=strong):
                    candidates.append(lines[index + 1])

        display_blocks = cls._display_math_blocks(text)
        if display_blocks:
            candidates.extend(
                block
                for block in display_blocks[-3:]
                if cls._is_reliable_fallback_answer(block, allow_plain_number=False)
            )

        inline_blocks = cls._inline_math_blocks(text)
        if inline_blocks:
            candidates.extend(
                block
                for block in inline_blocks[-5:]
                if cls._is_reliable_fallback_answer(block, allow_plain_number=False)
            )

        equation_lines = [
            line
            for line in lines
            if re.search(r"[=:：]\s*(?:\$|\\|\(|\[|[-+]?\d|[A-Za-z])", line)
        ]
        if equation_lines:
            candidates.extend(
                line
                for line in equation_lines[-3:]
                if cls._is_reliable_fallback_answer(line, allow_plain_number=False)
            )

        return cls._dedupe_preserve_order(candidates)

    @classmethod
    def _is_reliable_fallback_answer(cls, value: str, allow_plain_number: bool = False) -> bool:
        cleaned = cls._clean_answer(value)
        if not cleaned or cls._needs_answer_repair(cleaned):
            return False
        if not allow_plain_number and cls._parse_number(cleaned) is not None:
            return False
        if len(cleaned.split()) > 40 and not re.search(r"\\|=|\\sum|\\int|\\frac|\\ln|\\cos|\\sin", cleaned):
            return False
        math_markers = [
            "\\",
            "=",
            "^",
            "_",
            "sum",
            "ln",
            "sin",
            "cos",
            "tan",
            "pi",
            "(",
            ")",
        ]
        return allow_plain_number or any(marker in cleaned for marker in math_markers)

    @staticmethod
    def _display_math_blocks(text: str) -> List[str]:
        blocks = []
        for pattern in (r"\$\$(.+?)\$\$", r"\\\[(.+?)\\\]"):
            blocks.extend(match.group(1).strip() for match in re.finditer(pattern, text, flags=re.DOTALL))
        return blocks

    @staticmethod
    def _inline_math_blocks(text: str) -> List[str]:
        blocks = []
        for match in re.finditer(r"(?<!\\)\$(?!\$)(.+?)(?<!\\)\$(?!\$)", text, flags=re.DOTALL):
            content = match.group(1).strip()
            if content:
                blocks.append(content)
        return blocks

    @staticmethod
    def _dedupe_preserve_order(items: List[str]) -> List[str]:
        seen = set()
        result = []
        for item in items:
            key = re.sub(r"\s+", " ", item).strip()
            if not key or key in seen:
                continue
            seen.add(key)
            result.append(item)
        return result

    @classmethod
    def _final_answer_block(cls, text: str) -> str:
        pattern = re.compile(r"^[ \t]*FINAL[_ ]ANSWER[ \t]*[:：][ \t]*(.*)$", flags=re.IGNORECASE | re.MULTILINE)
        matches = list(pattern.finditer(text))
        if not matches:
            return ""
        match = matches[-1]
        first_line = match.group(1).strip()
        rest = text[match.end() :]
        block_lines = [first_line] if first_line else []
        for raw_line in rest.splitlines():
            line = raw_line.rstrip()
            stripped = line.strip()
            if not stripped:
                if block_lines:
                    break
                continue
            if re.match(
                r"^(?:SOLUTION|EXPLANATION|VERIFICATION|REASONING|CHECK|解答|解释|验证|推导|步骤|step)\b",
                stripped,
                flags=re.IGNORECASE,
            ):
                break
            block_lines.append(stripped)
        return "\n".join(block_lines).strip()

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
        if len(answer) > 3000:
            return True
        return (
            cls._is_placeholder_answer(answer)
            or cls._is_bad_short_answer(answer)
            or not cls._delimiters_balanced(answer)
            or cls._has_incomplete_latex(answer)
            or cls._has_dangling_ending(answer)
        )

    @classmethod
    def _answer_from_explicit_fragment(cls, value: str) -> str:
        value = value.strip()
        if cls._is_placeholder_answer(value):
            return ""
        value = re.split(
            r"\s+(?:Wait,|Let me|I should|The format requires|Double check|Check:)",
            value,
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0].strip()
        value = re.sub(r"^(?:the\s+)?(?:final\s+)?answer\s*(?:is|=)\s*", "", value, flags=re.IGNORECASE).strip()
        value = re.sub(r"^(?:最终)?答案\s*[:：为是]?\s*", "", value).strip()
        return cls._clean_answer(value)

    @classmethod
    def _answer_from_fragment(cls, value: str) -> str:
        value = value.strip()
        value = re.split(r"[\n\r]", value, maxsplit=1)[0]
        if cls._is_placeholder_answer(value):
            return ""
        if cls._looks_like_structured_answer(value):
            return cls._clean_answer(value)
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
        return re.findall(
            r"[+\-]?\d+(?:\.\d+)?\s*/\s*[+\-]?\d+(?:\.\d+)?|[+\-]?\d+(?:\.\d+)?",
            text,
        )

    @classmethod
    def _clean_answer(cls, value: str) -> str:
        value = value.replace("\r\n", "\n").replace("\r", "\n").strip()
        if ReasoningAgent._is_placeholder_answer(value):
            return ""
        if value.startswith("```"):
            value = re.sub(r"^```(?:[a-zA-Z0-9_-]+)?\s*", "", value)
            value = re.sub(r"\s*```$", "", value).strip()
        value = value.replace("\\,", "")
        value = value.strip("`*_：:，,。.;；!！?？ ")
        if value.startswith("$$") and value.endswith("$$") and len(value) >= 4:
            value = value[2:-2].strip()
        elif value.startswith("$") and value.endswith("$") and len(value) >= 2:
            value = value[1:-1].strip()
        value = re.sub(r"^\\\(|\\\)$", "", value).strip()
        value = re.sub(r"^\\\[|\\\]$", "", value).strip()
        value = value.strip("`*_：:，,。.;；!！?？ ")
        if cls._looks_like_structured_answer(value):
            return value.replace("，", ",")
        if ReasoningAgent._is_placeholder_answer(value):
            return ""
        return value

    @staticmethod
    def _is_bad_short_answer(value: str) -> bool:
        text = value.strip().lower()
        bad_values = {
            "expand",
            "expanded",
            "substitute",
            "substitution",
            "numerator",
            "denominator",
            "simplify",
            "compute",
            "unknown",
            "unk",
            "n/a",
            "-",
            "+",
            "=",
            "代入",
            "展开",
            "分子",
            "分母",
            "化简",
            "计算",
            "未知",
            "k=",
        }
        if text in bad_values:
            return True
        if re.fullmatch(r"[a-z]\s*=", text):
            return True
        return False

    @staticmethod
    def _is_placeholder_answer(value: str) -> bool:
        lowered = value.lower()
        compact = re.sub(r"\s+", " ", lowered).strip()
        placeholder_markers = [
            "<最终答案>",
            "<final answer>",
            "<final_answer>",
            "<answer>",
            "<answer 1>",
            "<answer 2>",
            "[answer]",
            "[answer 1]",
            "[answer 2]",
            "[derivation text]",
            "<derivation text>",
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
        if any(marker in lowered for marker in placeholder_markers):
            return True
        if re.fullmatch(r"[\[\<]\s*answer(?:\s*\d+)?\s*[\]\>]", compact):
            return True
        if re.fullmatch(r"[\[\<]\s*derivation(?:\s+text)?\s*[\]\>]", compact):
            return True
        if re.search(r"\[[^\]]*(?:answer|final answer|derivation|derivation text|expression|value|sum value)[^\]]*\]", lowered):
            return True
        return False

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
