# OpenAI-Math 环境装配模块：创建 LLM 子代理、工具调度器和节点复用的辅助能力。
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any, Dict, List, Tuple

from llm_client import InternChatClient
from math_agent.answering import answer_extractor, compiler as answer_compiler
from math_agent.verification import answer_check
from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.schemas import StructuredResult
from math_agent.schemas.model_response_adapter import ModelResponse, normalize_chat_completion
import math_agent.rule_tools as rule_solvers
from math_agent.knowledge.taxonomy import subjects as router_taxonomy
from math_agent.mathmcp.tool_executor import MathToolDispatcher
from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.constants import (
    ANSWER_REPAIR_MAX_TOKENS,
    CLAIM_TYPES_REQUIRING_EVIDENCE,
    POLICY_MAX_TOKENS_COMPLEX,
    POLICY_MAX_TOKENS_MULTI,
    POLICY_MAX_TOKENS_SINGLE,
    ROUTE_CLAIM_TYPE_HINTS,
)
from math_agent.agent_algorithms.openai_math.prompts import (
    ANSWER_COMPILER_PROMPT,
    EXTRACT_PROMPT,
    POLICY_PROMPT,
    POLICY_REPAIR_PROMPT,
    VERIFIER_PROMPT,
)
from math_agent.schemas import (
    MathState,
    MethodRoute,
    ParsedProblem,
    ProblemPart,
    RouteDecision,
    RuleContext,
    VerificationResult,
)
from math_agent.agent_algorithms.openai_math.state import OpenAIMathGraphState


class OpenAIModelAgent:
    """Build one model request and normalize the native SDK response."""

    def __init__(self, client: InternChatClient, system_prompt: str, name: str = "") -> None:
        self.client = client
        self.system_prompt = system_prompt
        self.name = name

    def __call__(self, user_content: str, **kwargs: Any) -> ModelResponse:
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": user_content},
        ]
        return normalize_chat_completion(self.client.chat(messages, **kwargs))


class OpenAIMathEnvironment:
    """Assembled components and helper operations for the OpenAI-Math workflow."""

    def __init__(self, client: InternChatClient, config: AgentConfig | None = None) -> None:
        self.config = config or AgentConfig()
        self.openai_reason_llm = OpenAIModelAgent(client, POLICY_PROMPT, "openai_reason_llm")
        self.openai_repair_llm = OpenAIModelAgent(client, POLICY_REPAIR_PROMPT, "openai_repair_llm")
        self.openai_extract_llm = OpenAIModelAgent(client, EXTRACT_PROMPT, "openai_extract_llm")
        self.openai_verifier_agent = OpenAIModelAgent(client, VERIFIER_PROMPT, "openai_verifier_agent")
        self.tool_dispatcher = MathToolDispatcher()

    @staticmethod
    def _initial_solve_state(problem: str, metadata: Dict[str, Any], session_id: str = "") -> Dict[str, Any]:
        max_tool_calls = int(metadata.get("max_tool_calls", 0) or 0)
        max_reasoning_rounds = int(metadata.get("max_reasoning_rounds", 0) or 0)
        max_reroutes = int(metadata.get("max_reroutes", 0) or 0)
        solve_state = {
            "protocol_version": mathmcp_protocol.PROTOCOL_VERSION,
            "session_id": session_id or str(metadata.get("session_id") or ""),
            "current_phase": "initialize",
            "problem_spec": {
                "idx": metadata.get("idx", 0),
                "raw_problem": problem,
            },
            "route": {},
            "active_capabilities": [],
            "active_tools": [],
            "loaded_tools": [],
            "loaded_skills": [],
            "observations": {},
            "claims": {},
            "verified_claims": {},
            "failed_claims": {},
            "unresolved_claims": {},
            "max_tool_calls": max_tool_calls,
            "used_tool_calls": 0,
            "max_reasoning_rounds": max_reasoning_rounds,
            "used_reasoning_rounds": 0,
            "max_reroutes": max_reroutes,
            "used_reroutes": 0,
            "verification_status": "pending",
            "_observation_seq": 0,
            "_claim_seq": 0,
            "remaining_budget": {
                "tool_calls": max_tool_calls,
                "reasoning_rounds": max_reasoning_rounds,
                "reroutes": max_reroutes,
            },
        }
        return {
            **solve_state,
            "subproblems": [],
            "required_evidence": [],
        }

    @staticmethod
    def _state_scope(state: OpenAIMathGraphState) -> Dict[str, Any]:
        solve_state = state.get("solve_state", {})
        return solve_state if isinstance(solve_state, dict) else {}

    @classmethod
    def _state_value(cls, state: OpenAIMathGraphState, key: str, default: Any = None) -> Any:
        if isinstance(state, dict) and key in state:
            value = state.get(key)
            if value not in (None, "", [], {}):
                return value
        scope = cls._state_scope(state)
        value = scope.get(key, default)
        if value in (None, "", [], {}):
            return default
        return value

    @staticmethod
    def _math_state_from_graph_state(state: OpenAIMathGraphState) -> MathState:
        routes = list(OpenAIMathEnvironment._state_value(state, "routes", []) or [])
        rules = list(OpenAIMathEnvironment._state_value(state, "rules", []) or [])
        attempts = list(OpenAIMathEnvironment._state_value(state, "attempts", []) or [])
        candidate_pool = list(OpenAIMathEnvironment._state_value(state, "candidate_pool", []) or [])
        errors = list(OpenAIMathEnvironment._state_value(state, "errors", []) or [])
        best_observed_candidate = OpenAIMathEnvironment._state_value(state, "best_observed_candidate") or None
        verified_solution = OpenAIMathEnvironment._state_value(state, "verified_solution") or None
        return MathState(
            parsed=dict(OpenAIMathEnvironment._state_value(state, "parsed", {}) or {}),
            routes=list(routes),
            rules=list(rules),
            active_tools=list(OpenAIMathEnvironment._state_value(state, "active_tools", []) or []),
            capabilities=list(OpenAIMathEnvironment._state_value(state, "capabilities", []) or []),
            loaded_tools=list(OpenAIMathEnvironment._state_value(state, "loaded_tools", []) or []),
            required_evidence=list(OpenAIMathEnvironment._state_value(state, "required_evidence", []) or []),
            verified_facts=list(OpenAIMathEnvironment._state_value(state, "verified_facts", []) or []),
            claims=list(OpenAIMathEnvironment._state_value(state, "claims", []) or []),
            verified_claims=list(OpenAIMathEnvironment._state_value(state, "verified_claims", []) or []),
            failed_claims=list(OpenAIMathEnvironment._state_value(state, "failed_claims", []) or []),
            latest_observations=list(OpenAIMathEnvironment._state_value(state, "latest_observations", []) or []),
            attempts=list(attempts),
            candidate_pool=list(candidate_pool),
            best_observed_candidate=best_observed_candidate,
            verified_solution=verified_solution,
            verification_report=dict(OpenAIMathEnvironment._state_value(state, "verification_report", {}) or {}),
            budgets=dict(OpenAIMathEnvironment._state_value(state, "budgets", {}) or {}),
            solve_state=dict(OpenAIMathEnvironment._state_value(state, "solve_state", {}) or {}),
            policy_action=str(OpenAIMathEnvironment._state_value(state, "policy_action", "") or ""),
            policy_plan=list(OpenAIMathEnvironment._state_value(state, "policy_plan", []) or []),
            policy_current_step=OpenAIMathEnvironment._safe_int(OpenAIMathEnvironment._state_value(state, "policy_current_step"), 0),
            policy_decision_summary=str(OpenAIMathEnvironment._state_value(state, "policy_decision_summary", "") or ""),
            tool_feedback=list(OpenAIMathEnvironment._state_value(state, "tool_feedback", []) or []),
            errors=list(errors),
        )

    @staticmethod
    def _route_from_dict(data: Dict[str, Any]) -> RouteDecision:
        subroutes = [
            MethodRoute(method=str(item.get("method", "")), priority=float(item.get("priority", 0.0)))
            for item in data.get("subroutes", [])
            if isinstance(item, dict) and item.get("method")
        ]
        return RouteDecision(
            subject=str(data.get("subject", "general")),
            subfield=str(data.get("subfield", "general")),
            difficulty=str(data.get("difficulty", "easy")),
            rule_priority=list(data.get("rule_priority", [])),
            candidate_count=int(data.get("candidate_count", 1)),
            verifier_enabled=bool(data.get("verifier_enabled", True)),
            verifier_profile=str(data.get("verifier_profile", "llm_judge")),
            answer_format=str(data.get("answer_format", "auto")),
            part_count=int(data.get("part_count", 1)),
            is_multi_part=bool(data.get("is_multi_part", False)),
            part_formats=list(data.get("part_formats", [])),
            subroutes=subroutes,
            need_tools=list(data.get("need_tools", [])),
            fallback=list(data.get("fallback", [])),
            subject_candidates=list(data.get("subject_candidates", [])),
            method_candidates=list(data.get("method_candidates", [])),
            skills=list(data.get("skills", [])),
            knowledge_cards=list(data.get("knowledge_cards", [])),
            verifiers=list(data.get("verifiers", [])),
            budgets=dict(data.get("budgets", {})),
            capabilities=list(data.get("capabilities", [])),
            required_evidence=list(data.get("required_evidence", [])),
        )

    def _route_from_graph_state(self, state: OpenAIMathGraphState) -> RouteDecision:
        route_data = self._state_value(state, "route", {}) or {}
        if not isinstance(route_data, dict):
            route_data = {}
        return self._route_from_dict(route_data)

    def _parsed_problem_from_graph_state(self, state: OpenAIMathGraphState) -> ParsedProblem:
        data = self._state_value(state, "parsed", {}) or {}
        if not isinstance(data, dict):
            data = {}
        parts = self._parts_from_json(data.get("parts"))
        if not parts:
            parts = [ProblemPart(id=1, label="", target=str(data.get("target", "unknown")), answer_type="expression")]
        return ParsedProblem(
            problem_type=self._string_list(data.get("problem_type")),
            variables=self._string_list(data.get("variables")),
            conditions=self._string_list(data.get("conditions")),
            target=str(data.get("target", "unknown")),
            domain=str(data.get("domain", "unknown")),
            difficulty=str(data.get("difficulty", "easy")),
            possible_methods=self._string_list(data.get("possible_methods")),
            parts=parts,
            part_count=int(data.get("part_count", len(parts) or 1)),
            is_multi_part=bool(data.get("is_multi_part", len(parts) > 1)),
            answer_format=str(data.get("answer_format", "multi_part" if len(parts) > 1 else "single")),
        )

    @staticmethod
    def _facts_from_parsed(parsed: ParsedProblem) -> List[str]:
        facts: List[str] = []
        if parsed.problem_type:
            facts.append(f"problem_type={','.join(parsed.problem_type[:5])}")
        if parsed.variables:
            facts.append(f"variables={','.join(parsed.variables[:8])}")
        if parsed.conditions:
            facts.extend(f"condition={condition}" for condition in parsed.conditions[:6])
        if parsed.target:
            facts.append(f"target={parsed.target}")
        if parsed.part_count > 1:
            facts.append(f"part_count={parsed.part_count}")
        return facts

    def _rule_context_from_graph_state(self, state: OpenAIMathGraphState) -> RuleContext:
        data = self._state_value(state, "rule_context", {}) or {}
        if not isinstance(data, dict):
            data = {}
        return RuleContext(
            applicable_rules=list(data.get("applicable_rules", [])),
            forbidden_steps=list(data.get("forbidden_steps", [])),
        )

    def _extract_problem(self, problem: str, idx: int) -> Tuple[ParsedProblem, Dict[str, Any]]:
        fallback = self._heuristic_extract_problem(problem)
        try:
            model_response = self.openai_extract_llm(
                f"题目：\n{problem}\n\n请只输出结构化 JSON。",
                temperature=0.0,
                max_tokens=768,
            )
        except Exception as exc:
            return fallback, {
                "model": {},
                "parse_ok": False,
                "fallback_used": True,
                "parse_error": f"model_request_failed: {type(exc).__name__}",
            }

        response = model_response.content or ""
        parsed_json = self._extract_json_object(response)
        if not isinstance(parsed_json, dict):
            return fallback, {
                "model": self._model_response_trace(model_response),
                "parse_ok": False,
                "fallback_used": True,
                "parse_error": "no_valid_problem_json",
            }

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

        parsed = ParsedProblem(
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
        return parsed, {
            "model": self._model_response_trace(model_response),
            "parse_ok": True,
            "fallback_used": False,
            "parse_error": "",
        }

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

    @staticmethod
    def _safe_float(value: Any, default: float = 0.0) -> float:
        try:
            return float(value)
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
        base_tools = self._tools_for_subfield(subfield) or self._tools_for_subject(subject)
        need_tools = list(dict.fromkeys(base_tools + self._rule_tool_names(rule_priority)))
        fallback = self._fallback_methods_for_subfield(subfield) or self._fallback_methods(subject)
        verifier_profile = self._verifier_profile_for_subfield(subfield)
        answer_format = "multi_part" if parsed and parsed.is_multi_part else self._answer_format_for_subfield(subfield)
        part_count = parsed.part_count if parsed else 1
        part_formats = [part.answer_type for part in parsed.parts] if parsed and parsed.parts else []
        method_candidates = [subroute.method for subroute in subroutes]
        capabilities = self._route_capabilities(
            RouteDecision(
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
                subject_candidates=[],
                method_candidates=method_candidates,
                skills=[],
                knowledge_cards=[],
                verifiers=[],
                budgets=self._budgets_for_route(difficulty),
                capabilities=[],
                required_evidence=[],
            ),
            parsed,
        )
        required_evidence = self._required_evidence_for_route(
            RouteDecision(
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
                subject_candidates=[],
                method_candidates=method_candidates,
                skills=[],
                knowledge_cards=[],
                verifiers=[],
                budgets=self._budgets_for_route(difficulty),
                capabilities=capabilities,
                required_evidence=[],
            )
        )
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
            subject_candidates=self._subject_candidates(subject, parsed),
            method_candidates=method_candidates,
            skills=self._skills_for_route(subject, subfield, method_candidates),
            knowledge_cards=self._knowledge_cards_for_route(subfield, method_candidates),
            verifiers=self._verifiers_for_route(verifier_profile, answer_format, need_tools),
            budgets=self._budgets_for_route(difficulty),
            capabilities=capabilities,
            required_evidence=required_evidence,
        )

    @staticmethod
    def _rule_tool_names(rule_priority: List[str]) -> List[str]:
        names = {
            "simple_residue": "rule_simple_residue",
            "elementary_calculus": "rule_elementary_calculus",
            "linear_algebra_symbolic": "rule_linear_algebra_symbolic",
            "number_theory_arithmetic": "rule_number_theory_arithmetic",
            "combinatorics_counting": "rule_combinatorics_counting",
            "finite_field_generator_count": "rule_finite_field_generator_count",
            "cyclic_group_generator_count": "rule_cyclic_group_generator_count",
            "zn_unit_count": "rule_zn_unit_count",
        }
        return [names[name] for name in rule_priority if name in names]

    @staticmethod
    def _route_capabilities(route: RouteDecision, parsed: ParsedProblem | None = None) -> List[str]:
        capabilities = [route.subject]
        if route.subfield and route.subfield != "general":
            capabilities.append(f"{route.subject}.{route.subfield}")
        if parsed and parsed.is_multi_part:
            capabilities.append("problem.multi_part")
        if route.need_tools:
            capabilities.append("tools.reasoning")
        if any(tool in route.need_tools for tool in {"critical_points", "hessian_matrix", "hessian_determinant"}):
            capabilities.append("calculus.multivariable")
        if any("integral" in tool for tool in route.need_tools):
            capabilities.append("calculus.integration")
        if any("limit" in tool for tool in route.need_tools):
            capabilities.append("calculus.limit")
        if any("matrix" in tool or "eigen" in tool or "determinant" in tool for tool in route.need_tools):
            capabilities.append("linear_algebra.symbolic")
        return list(dict.fromkeys(item for item in capabilities if item))

    @staticmethod
    def _required_evidence_for_route(route: RouteDecision) -> List[str]:
        required: List[str] = []
        tool_names = set(route.need_tools)
        if route.subfield == "derivatives_extrema":
            required.extend(["critical_points", "hessian_matrix"])
        for name in [
            "limit_expr",
            "indefinite_integral",
            "definite_integral",
            "derivative",
            "partial_derivative",
            "solve_equation",
            "matrix_determinant",
            "eigenvalues",
            "series_sum",
            "taylor_expand",
        ]:
            if name in tool_names:
                required.append(name)
        return list(dict.fromkeys(required))

    @staticmethod
    def _subject_candidates(subject: str, parsed: ParsedProblem | None = None) -> List[Dict[str, Any]]:
        candidates = [{"name": subject, "confidence": 0.82}]
        if parsed:
            for item in parsed.problem_type:
                normalized = router_taxonomy.normalize_problem_type(item)
                if normalized != "general" and normalized != subject and all(row["name"] != normalized for row in candidates):
                    candidates.append({"name": normalized, "confidence": 0.45})
        return candidates[:3]

    @staticmethod
    def _skills_for_route(subject: str, subfield: str, method_candidates: List[str]) -> List[str]:
        skills = [f"{subject}_reasoning"]
        if subfield != "general":
            skills.append(f"{subfield}_skill")
        skills.extend(f"{method}_skill" for method in method_candidates[:3] if method)
        return list(dict.fromkeys(skills))

    @staticmethod
    def _knowledge_cards_for_route(subfield: str, method_candidates: List[str]) -> List[str]:
        cards = []
        if subfield != "general":
            cards.append(f"{subfield}:definitions_and_conditions")
            cards.append(f"{subfield}:common_pitfalls")
        cards.extend(f"{method}:applicability" for method in method_candidates[:3] if method)
        return list(dict.fromkeys(cards))

    def _budgets_for_route(self, difficulty: str) -> Dict[str, int]:
        if not self.config.enable_dynamic_tools and not self.config.enable_verifier:
            return {"tool_calls": 0, "reasoning_rounds": 0, "reroutes": 0}
        if difficulty == "hard":
            return {"tool_calls": 8, "reasoning_rounds": self.config.max_tool_rounds + 1, "reroutes": 1}
        if difficulty == "medium":
            return {"tool_calls": 5, "reasoning_rounds": self.config.max_tool_rounds + 1, "reroutes": 1}
        return {"tool_calls": 3, "reasoning_rounds": max(1, self.config.max_tool_rounds), "reroutes": 1}

    @staticmethod
    def _verifiers_for_route(verifier_profile: str, answer_format: str, need_tools: List[str]) -> List[str]:
        verifiers = ["structure_check", verifier_profile]
        if any("sympy" in tool or "rule_" in tool for tool in need_tools):
            verifiers.append("symbolic_or_rule_feedback_check")
        if answer_format in {"number_or_expression", "integer", "number_or_fraction"}:
            verifiers.append("numeric_sampling")
        return list(dict.fromkeys(verifiers))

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
            "subject_candidates": route.subject_candidates,
            "method_candidates": route.method_candidates,
            "skills": route.skills,
            "knowledge_cards": route.knowledge_cards,
            "verifiers": route.verifiers,
            "budgets": route.budgets,
            "capabilities": route.capabilities,
            "required_evidence": route.required_evidence,
        }

    @staticmethod
    def _merge_solve_state(solve_state: Dict[str, Any] | None, **updates: Any) -> Dict[str, Any]:
        merged = dict(solve_state or {})
        for key, value in updates.items():
            if value is None:
                continue
            if key in {"observations", "claims", "verified_claims", "failed_claims", "unresolved_claims"}:
                current = dict(merged.get(key, {}) or {})
                if isinstance(value, dict):
                    current.update(value)
                merged[key] = current
            else:
                merged[key] = value
        merged.setdefault("observations", {})
        merged.setdefault("claims", {})
        merged.setdefault("verified_claims", {})
        merged.setdefault("failed_claims", {})
        merged.setdefault("unresolved_claims", {})
        merged.setdefault("remaining_budget", {})
        merged.setdefault("_observation_seq", 0)
        merged.setdefault("_claim_seq", 0)
        return merged

    @staticmethod
    def _refresh_remaining_budget(solve_state: Dict[str, Any]) -> Dict[str, Any]:
        refreshed = dict(solve_state or {})
        remaining = dict(refreshed.get("remaining_budget", {}) or {})
        for key, max_key, used_key in [
            ("tool_calls", "max_tool_calls", "used_tool_calls"),
            ("reasoning_rounds", "max_reasoning_rounds", "used_reasoning_rounds"),
            ("reroutes", "max_reroutes", "used_reroutes"),
        ]:
            if max_key in refreshed:
                remaining[key] = max(0, int(refreshed.get(max_key, 0) or 0) - int(refreshed.get(used_key, 0) or 0))
        refreshed["remaining_budget"] = remaining
        return refreshed

    def _commit_observation(
        self,
        solve_state: Dict[str, Any] | None,
        *,
        request_id: str,
        source: Dict[str, Any],
        status: str,
        result: Any,
        result_type: str = "",
        verified: bool = False,
        error: str = "",
        phase: str = "",
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        updated = self._merge_solve_state(solve_state or {})
        seq = int(updated.get("_observation_seq", 0) or 0) + 1
        updated["_observation_seq"] = seq
        observation_id = f"obs_{seq:03d}"
        observation = {
            "observation_id": observation_id,
            "request_id": request_id,
            "source": source,
            "status": status,
            "result": result,
            "result_type": result_type,
            "verified": bool(verified),
            "error": error,
            "phase": phase,
        }
        observations = dict(updated.get("observations", {}) or {})
        observations[observation_id] = observation
        updated["observations"] = observations
        if status == "success":
            updated["used_tool_calls"] = int(updated.get("used_tool_calls", 0) or 0) + (1 if source.get("type") == "tool" else 0)
            updated = self._refresh_remaining_budget(updated)
        return updated, observation

    @staticmethod
    def _normalize_claim_type(value: Any) -> str:
        normalized = str(value or "logical").strip().lower()
        aliases = {
            "number": "numeric",
            "calculus": "calculus_computation",
            "matrix": "matrix_computation",
            "equation": "equation_solution",
        }
        return aliases.get(normalized, normalized or "logical")

    def _commit_claim(
        self,
        solve_state: Dict[str, Any] | None,
        *,
        part_id: int,
        content: str,
        role: str,
        claim_type: str,
        evidence_refs: List[str] | None = None,
        depends_on: List[str] | None = None,
        status: str = "unresolved",
        verification_kind: str = "",
        claim_id: str = "",
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        updated = self._merge_solve_state(solve_state or {})
        if not claim_id:
            seq = int(updated.get("_claim_seq", 0) or 0) + 1
            updated["_claim_seq"] = seq
            claim_id = f"claim_{seq:03d}"
        evidence_refs = [str(item) for item in (evidence_refs or []) if str(item)]
        observations = dict(updated.get("observations", {}) or {})
        normalized_type = self._normalize_claim_type(claim_type)
        computed = role == "computed" or normalized_type in CLAIM_TYPES_REQUIRING_EVIDENCE
        evidence_valid = (not computed) or any(
            isinstance(observations.get(ref), dict)
            and observations[ref].get("status") == "success"
            and observations[ref].get("verified")
            for ref in evidence_refs
        )
        final_status = status if evidence_valid else "unresolved"
        claim = {
            "claim_id": claim_id,
            "part_id": part_id,
            "conclusion": content,
            "content": content,
            "role": role,
            "claim_type": normalized_type,
            "evidence_refs": evidence_refs,
            "depends_on": list(depends_on or []),
            "status": final_status,
            "verification_kind": verification_kind or normalized_type,
        }
        claims = dict(updated.get("claims", {}) or {})
        claims[claim_id] = claim
        updated["claims"] = claims
        bucket_name = {
            "verified": "verified_claims",
            "failed": "failed_claims",
        }.get(final_status, "unresolved_claims")
        bucket = dict(updated.get(bucket_name, {}) or {})
        bucket[claim_id] = claim
        updated[bucket_name] = bucket
        return updated, claim

    @staticmethod
    def _tool_satisfies_requirement(tool_name: str, requirement: str) -> bool:
        if tool_name == requirement:
            return True
        families = {
            "calculus_computation": {"derivative", "partial_derivative", "critical_points", "hessian_matrix", "hessian_determinant", "indefinite_integral", "definite_integral", "limit_expr"},
            "matrix_computation": {"matrix_determinant", "matrix_rank", "eigenvalues", "eigenvectors", "hessian_matrix"},
            "equation_solution": {"solve_equation", "solve_system"},
            "symbolic": {"simplify_expr", "expand_expr", "factor_expr", "series_expand", "taylor_expand"},
            "numeric": {"numeric_substitute", "numeric_eval"},
            "indefinite_integral": {"indefinite_integral", "definite_integral"},
            "definite_integral": {"definite_integral", "indefinite_integral"},
            "critical_points": {"critical_points"},
            "hessian_matrix": {"hessian_matrix", "hessian_determinant"},
        }
        return tool_name in families.get(requirement, set())

    def _evidence_gate(
        self,
        route: RouteDecision | None,
        tool_feedback: List[Dict[str, Any]] | None,
        policy_artifact: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        required = list(route.required_evidence if route else [])
        successful_feedback = [
            item
            for item in (tool_feedback or [])
            if isinstance(item, dict) and str(item.get("status") or "").lower() == "success"
        ]
        successful_tools = [str(item.get("tool_name") or "") for item in successful_feedback]
        successful_request_ids = {
            str(item.get("request_id") or item.get("id") or "").strip()
            for item in successful_feedback
            if str(item.get("request_id") or item.get("id") or "").strip()
        }
        satisfied = [
            requirement
            for requirement in required
            if any(self._tool_satisfies_requirement(tool_name, requirement) for tool_name in successful_tools)
        ]
        raw_claims = (policy_artifact or {}).get("derived_conclusions", []) if isinstance(policy_artifact, dict) else []
        has_claims = any(isinstance(claim, dict) for claim in raw_claims)
        missing = [] if has_claims else [item for item in required if item not in satisfied]
        claim_reports: List[Dict[str, Any]] = []
        for claim in raw_claims:
            if not isinstance(claim, dict):
                continue
            claim_type = self._normalize_claim_type(claim.get("claim_type"))
            needs_evidence = claim_type in CLAIM_TYPES_REQUIRING_EVIDENCE
            evidence_refs = [
                str(ref).strip()
                for ref in claim.get("evidence_refs", [])
                if str(ref).strip()
            ] if isinstance(claim.get("evidence_refs"), list) else []
            claim_missing = [
                ref for ref in evidence_refs if ref not in successful_request_ids
            ]
            if needs_evidence and not evidence_refs:
                claim_missing.append(claim_type)
            if claim_missing:
                missing.extend(item for item in claim_missing if item not in missing)
            claim_reports.append(
                {
                    "part_id": self._safe_int(claim.get("part_id"), 1),
                    "claim_type": claim_type,
                    "evidence_refs": evidence_refs,
                    "missing": claim_missing,
                    "requires_evidence": needs_evidence,
                }
            )
        missing = list(dict.fromkeys(missing))
        return {
            "blocked": bool(missing),
            "required": required,
            "satisfied": satisfied,
            "missing": missing,
            "claims": claim_reports,
        }

    def _enrich_policy_conclusions(
        self,
        conclusions: List[Dict[str, Any]],
        route: RouteDecision | None = None,
        parsed: ParsedProblem | None = None,
    ) -> List[Dict[str, Any]]:
        enriched: List[Dict[str, Any]] = []
        part_formats = route.part_formats if route else []
        for index, item in enumerate(conclusions, start=1):
            if not isinstance(item, dict):
                continue
            part_id = self._safe_int(item.get("part_id"), index)
            claim_type = self._normalize_claim_type(item.get("claim_type"))
            if not item.get("claim_type") and route and route.required_evidence:
                claim_type = "calculus_computation" if any("integral" in req or "hessian" in req or "critical" in req or "limit" in req for req in route.required_evidence) else claim_type
            answer_type = str(item.get("answer_type") or "").strip()
            if not answer_type and 0 < part_id <= len(part_formats):
                answer_type = str(part_formats[part_id - 1])
            enriched_item = dict(item)
            enriched_item["part_id"] = part_id
            enriched_item["claim_type"] = claim_type
            enriched_item["role"] = str(item.get("role") or ("computed" if claim_type in CLAIM_TYPES_REQUIRING_EVIDENCE else "inferred"))
            enriched_item["answer_type"] = answer_type
            enriched_item.setdefault("evidence_refs", [])
            enriched_item.setdefault("depends_on", [])
            enriched.append(enriched_item)
        return enriched

    def _graph_route(self, state: Dict[str, Any]) -> Dict[str, Any]:
        from math_agent.agent_algorithms.openai_math.nodes import route as route_node

        return route_node.build_route_node(self, state)

    def _graph_recover(self, state: Dict[str, Any]) -> Dict[str, Any]:
        from math_agent.agent_algorithms.openai_math.nodes import recover as recover_node

        return recover_node.recover_node(self, state)

    def _graph_after_recover(self, state: Dict[str, Any]) -> str:
        from math_agent.agent_algorithms.openai_math.nodes import recover as recover_node

        return recover_node.after_recover(self, state)

    def _graph_finalize(self, state: Dict[str, Any]) -> Dict[str, Any]:
        route = self._route_from_graph_state(state)
        trace = list(state.get("trace", []) or [])
        verified_claims = list(state.get("verified_claims", []) or [])
        if verified_claims:
            compiler_artifact, compiler_event = answer_compiler.compile(claims=verified_claims, route=route, parsed=state.get("parsed"))
            final_answer = str(compiler_artifact.get("answer") or "UNKNOWN")
            structured_result = {
                "final_answer": final_answer,
                "answer": final_answer,
                "source": "verified_claims",
                "claims_count": len(verified_claims),
                "compiler_artifact": compiler_artifact,
                "metadata": {"finalization_source": "verified_claims", "claims_count": len(verified_claims)},
            }
            trace.append(compiler_event)
            return {
                "final_response": final_answer,
                "structured_result": structured_result,
                "verification_report": {"has_verified_solution": True, **dict(state.get("verification_report", {}) or {})},
                "trace": trace,
            }
        candidate = state.get("verified_solution") or state.get("selected_candidate") or state.get("best_observed_candidate")
        if not isinstance(candidate, dict) or not candidate:
            pool = list(state.get("candidate_pool", []) or [])
            candidate = max(pool, key=self._candidate_rank) if pool else {}
        answer = str(candidate.get("answer") or "UNKNOWN") if isinstance(candidate, dict) else "UNKNOWN"
        structured = self._structured_from_candidate(candidate, route).to_dict() if isinstance(candidate, dict) and candidate else {}
        metadata = dict(structured.get("metadata", {}) or {})
        metadata["unverified_fallback"] = not bool(candidate.get("passed_threshold")) if isinstance(candidate, dict) else True
        structured["metadata"] = metadata
        return {
            "final_response": self._clean_answer(answer) or "UNKNOWN",
            "structured_result": structured,
            "verification_report": {"has_verified_solution": False, **dict(state.get("verification_report", {}) or {})},
            "trace": trace,
        }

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

    def _verify_candidates(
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
                            "repair_hint": "重新调用 answer_compile，生成完整 ANSWER 协议块。",
                        },
                    }
                )
            elif route.verifier_enabled:
                compiled_artifact = candidate.get("compiled_artifact", {})
                verification_content = (
                    compiled_artifact.get("raw_protocol")
                    if isinstance(compiled_artifact, dict)
                    else ""
                )
                if not str(verification_content or "").strip():
                    verification_content = candidate.get("content", "")
                verifier_score, verify_trace = self._verify_candidate(
                    problem,
                    verification_content,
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
                    "source": candidate.get("source", "reason"),
                    "raw_response": candidate.get("raw_response", candidate.get("content", "")),
                    "raw_answer": candidate.get("raw_answer", ""),
                    "raw_policy_answer": candidate.get("raw_policy_answer", ""),
                    "content": candidate["content"],
                    "policy_artifact": candidate.get("policy_artifact", {}),
                    "compiled_artifact": candidate.get("compiled_artifact", {}),
                    "tool_feedback": list(candidate.get("tool_feedback", []) or []),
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
        _, protocol_answer = cls._extract_final_answer_details(answer)
        final_answer = cls._clean_answer(protocol_answer or answer)
        if not final_answer:
            final_answer = "UNKNOWN"
        final_response = cls._clean_answer(final_answer) or "UNKNOWN"
        if isinstance(structured_result, StructuredResult):
            _, structured_protocol_answer = cls._extract_final_answer_details(getattr(structured_result, "final_answer", ""))
            candidate_answer = cls._clean_answer(structured_protocol_answer or getattr(structured_result, "final_answer", ""))
            if candidate_answer:
                final_answer = candidate_answer
                final_response = cls._clean_answer(final_answer) or "UNKNOWN"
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
            structured_result.metadata = dict(structured_result.metadata or {})
            structured_result.metadata.setdefault("final_response", final_response)
        trace.append(
            {
                "step": "finalize",
                "content": {
                    "final_response": final_response,
                    "structured_result": structured_result.to_dict(),
                    "state_summary": cls._state_summary(state) if state else {},
                },
            }
        )
        return {
            "final_response": final_response,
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
        tool_feedback: List[Dict[str, Any]] | None = None,
    ) -> Tuple[List[Dict], List[Dict]]:
        candidates = []
        trace = []
        sample_times = route.candidate_count if route else self.config.policy_sample_times
        for sample_id in range(sample_times):
            feedback_snapshot = list(tool_feedback or [])
            policy_artifact, policy_event = self._obtain_policy_artifact(
                problem,
                idx,
                sample_id,
                route,
                rule_context,
                parsed,
                round_id,
                tool_feedback=feedback_snapshot,
            )
            policy_artifact["tool_feedback"] = feedback_snapshot
            policy_artifact["active_tools"] = self._active_tool_names_for_policy(route, parsed)
            compiler_artifact, compiler_event = self._compile_answer(problem, policy_artifact, idx, sample_id, route, parsed, round_id)
            raw_answer = str(compiler_artifact.get("raw_protocol", "") or "")
            answer = str(compiler_artifact.get("answer", "") or "")
            raw_policy_answer = policy_artifact.get("notes", "") if isinstance(policy_artifact, dict) else ""
            precheck_valid = not self._needs_answer_repair(answer)
            candidates.append(
                {
                    "round": round_id,
                    "candidate_id": sample_id,
                    "source": "answer_compile",
                    "raw_response": policy_artifact.get("original_raw_response", policy_artifact.get("raw_response", "")),
                    "raw_policy_answer": raw_policy_answer,
                    "raw_answer": raw_answer,
                    "policy_artifact": policy_artifact,
                    "compiled_artifact": compiler_artifact,
                    "tool_feedback": policy_artifact.get("tool_feedback", []),
                    "content": json.dumps(policy_artifact, ensure_ascii=False),
                    "answer": answer,
                    "answer_valid": bool(answer) and not self._is_bad_short_answer(answer),
                    "precheck_valid": precheck_valid,
                    "failure_type": "" if precheck_valid else "invalid_final_answer",
                    "route_subject": route.subject if route else "general",
                    "route_subfield": route.subfield if route else "general",
                }
            )
            trace.append(policy_event)
            trace.append(compiler_event)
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

    @staticmethod
    def _policy_route_summary(
        route: RouteDecision | None,
        parsed: ParsedProblem | None = None,
        rule_context: RuleContext | None = None,
    ) -> str:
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
                f"能力域：{', '.join(route.capabilities) or 'none'}\n"
                f"可用工具：{', '.join(route.need_tools) or 'none'}\n"
                f"必需证据：{', '.join(route.required_evidence) or 'none'}\n"
                f"验证画像：{route.verifier_profile}\n"
                f"答案格式：{route.answer_format}\n"
                f"{part_text}"
            )
            route_summary += (
                "Capability route package:\n"
                f"subject_candidates: {json.dumps(route.subject_candidates, ensure_ascii=False)}\n"
                f"method_candidates: {json.dumps(route.method_candidates, ensure_ascii=False)}\n"
                f"skills: {json.dumps(route.skills, ensure_ascii=False)}\n"
                f"capabilities: {json.dumps(route.capabilities, ensure_ascii=False)}\n"
                f"required_evidence: {json.dumps(route.required_evidence, ensure_ascii=False)}\n"
                f"tools: {json.dumps(route.need_tools, ensure_ascii=False)}\n"
                f"knowledge_cards: {json.dumps(route.knowledge_cards, ensure_ascii=False)}\n"
                f"verifiers: {json.dumps(route.verifiers, ensure_ascii=False)}\n"
                f"budgets: {json.dumps(route.budgets, ensure_ascii=False)}\n"
                "The route package is a resource guide, not a fixed solving path. The policy agent decides the actual steps.\n"
            )
        rule_summary = ""
        if rule_context:
            rule_names = [rule["name"] for rule in rule_context.applicable_rules]
            rule_summary = (
                f"可用规则：{', '.join(rule_names) or 'none'}\n"
                f"禁止步骤：{'; '.join(rule_context.forbidden_steps)}\n"
            )
        return route_summary + rule_summary

    def _build_policy_prompt(
        self,
        problem: str,
        route: RouteDecision | None,
        rule_context: RuleContext | None,
        parsed: ParsedProblem | None,
        round_id: int,
        sample_id: int,
    ) -> str:
        route_summary = self._policy_route_summary(route, parsed, rule_context)
        return (
            f"题目：\n{problem}\n\n"
            f"{route_summary}"
            f"当前轮次：{round_id}，候选编号：{sample_id}\n"
            "返回一条符合系统消息中唯一 Schema 的 MathMCP 动作。\n"
            "若缺少必需计算证据，使用 call_tools；已有完整结论时使用 submit_answer。\n"
        )

    def _build_policy_repair_prompt(
        self,
        problem: str,
        route: RouteDecision | None,
        rule_context: RuleContext | None,
        parsed: ParsedProblem | None,
        round_id: int,
        sample_id: int,
        original_response: str,
    ) -> str:
        route_summary = self._policy_route_summary(route, parsed, rule_context)
        response_tail = original_response[-5000:] if len(original_response) > 5000 else original_response
        return (
            f"题目：\n{problem}\n\n"
            f"{route_summary}"
            f"当前轮次：{round_id}，候选编号：{sample_id}\n"
            "下面是原始输出尾部。请按系统消息中的唯一 MathMCP Schema 修复动作。\n"
            "只整理已经出现的工具请求和数学结论，不要重新解题或补充新信息。\n\n"
            f"原始输出尾部：\n{response_tail}\n"
        )

    def _augment_policy_prompt_with_tools(
        self,
        prompt: str,
        route: RouteDecision | None = None,
        parsed: ParsedProblem | None = None,
        tool_feedback: List[Dict[str, Any]] | None = None,
    ) -> str:
        tool_hints = self._tool_hints_for_policy(route, parsed)
        tool_manual = self.tool_dispatcher.manual_for(tool_hints, limit=8)
        return (
            f"{prompt}\n\n"
            "本题已开放的数学工具：\n"
            f"{json.dumps(tool_manual, ensure_ascii=False, indent=2)}\n\n"
            "已有工具反馈：\n"
            f"{json.dumps(tool_feedback or [], ensure_ascii=False, indent=2)}\n\n"
            "只能调用上述工具。不得伪造工具结果。需要计算时把请求写入 tool_calls。\n"
        )

    def _active_tool_names_for_policy(
        self,
        route: RouteDecision | None = None,
        parsed: ParsedProblem | None = None,
    ) -> List[str]:
        tool_hints = self._tool_hints_for_policy(route, parsed)
        return self.tool_dispatcher.active_tool_names(tool_hints, limit=8)

    @staticmethod
    def _tool_hints_for_policy(
        route: RouteDecision | None = None,
        parsed: ParsedProblem | None = None,
    ) -> List[str]:
        tool_hints: List[str] = []
        if route:
            tool_hints.extend(route.need_tools)
            tool_hints.extend(route.rule_priority)
            tool_hints.extend(subroute.method for subroute in route.subroutes)
            tool_hints.extend(route.method_candidates)
            tool_hints.extend(route.skills)
            tool_hints.extend(route.capabilities)
            tool_hints.extend(route.required_evidence)
        if parsed:
            tool_hints.extend(parsed.possible_methods)
            tool_hints.extend(parsed.problem_type)
        return tool_hints

    @staticmethod
    def _normalize_plan_steps(value: Any) -> List[str]:
        if not isinstance(value, list):
            return []
        steps: List[str] = []
        for item in value:
            text = str(item).strip()
            if text:
                steps.append(text)
        return steps

    @staticmethod
    def _normalize_policy_action(data: Dict[str, Any], tool_requests: List[Dict[str, Any]]) -> str:
        return mathmcp_protocol.normalize_policy_action(data, tool_requests)

    def _policy_trace_summary(self, artifact: Dict[str, Any] | None) -> Dict[str, Any]:
        """Keep diagnostic traces useful without copying the full policy state."""

        data = artifact if isinstance(artifact, dict) else {}
        tool_calls = []
        for request in data.get("tool_requests", []) if isinstance(data.get("tool_requests"), list) else []:
            if not isinstance(request, dict):
                continue
            tool_calls.append(
                {
                    "request_id": str(request.get("request_id") or request.get("id") or ""),
                    "tool_name": str(request.get("tool_name") or request.get("name") or ""),
                }
            )
        claims = []
        for claim in data.get("derived_conclusions", []) if isinstance(data.get("derived_conclusions"), list) else []:
            if not isinstance(claim, dict):
                continue
            claims.append(
                {
                    "part_id": self._safe_int(claim.get("part_id"), 1),
                    "claim_type": str(claim.get("claim_type") or "logical"),
                    "evidence_refs": list(claim.get("evidence_refs", []) or []),
                }
            )
        summary = {
            "status": str(data.get("status") or ""),
            "method": str(data.get("method") or ""),
            "action": str(data.get("action") or ""),
            "parse_ok": bool(data.get("parse_ok", False)),
            "request_failed": bool(data.get("request_failed", False)),
            "tool_calls": tool_calls,
            "claims": claims,
        }
        if data.get("request_error"):
            summary["request_error"] = self._preview(str(data["request_error"]), limit=300)
        if data.get("repair_error"):
            summary["repair_error"] = self._preview(str(data["repair_error"]), limit=300)
        if data.get("parse_error"):
            summary["parse_error"] = str(data["parse_error"])
        if data.get("parse_source"):
            summary["parse_source"] = str(data["parse_source"])
        return summary

    @staticmethod
    def _model_response_trace(response: ModelResponse | None) -> Dict[str, Any]:
        """Return the minimal transport diagnostics needed to explain one model turn."""

        if response is None:
            return {}
        content = response.content or ""
        return {
            "finish_reason": response.finish_reason or "",
            "content_length": len(content),
            "tool_call_count": len(response.tool_calls),
            "argument_error_count": sum(
                1 for call in response.tool_calls if call.argument_parse_error is not None
            ),
            "usage": response.usage.to_dict(),
        }

    def _obtain_policy_artifact(
        self,
        problem: str,
        idx: int,
        sample_id: int,
        route: RouteDecision | None = None,
        rule_context: RuleContext | None = None,
        parsed: ParsedProblem | None = None,
        round_id: int = 0,
        tool_feedback: List[Dict[str, Any]] | None = None,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        prompt = self._build_policy_prompt(problem, route, rule_context, parsed, round_id, sample_id)
        openai_tools = []
        if self.config.enable_dynamic_tools:
            prompt = self._augment_policy_prompt_with_tools(prompt, route, parsed, tool_feedback)
            openai_tools = self.tool_dispatcher.openai_tools(self._tool_hints_for_policy(route, parsed), limit=8)
        try:
            request_kwargs: Dict[str, Any] = {
                "temperature": self.config.policy_temperature,
                "max_tokens": self._policy_max_tokens_for_route(route),
            }
            if openai_tools:
                request_kwargs["tools"] = openai_tools
            model_response = self.openai_reason_llm(prompt, **request_kwargs)
        except Exception as exc:
            policy_artifact = {
                "status": "partial",
                "method": "unknown",
                "confidence": 0.0,
                "action": "stop",
                "decision_summary": "",
                "plan": [],
                "current_step": 0,
                "derived_conclusions": [],
                "open_questions": [],
                "notes": "",
                "tool_requests": [],
                "candidate_answer": None,
                "reroute_request": None,
                "tool_feedback": tool_feedback or [],
                "parse_ok": False,
                "request_failed": True,
                "request_error": f"{type(exc).__name__}: {exc}",
                "route_subject": route.subject if route else "general",
                "route_subfield": route.subfield if route else "general",
                "part_count": route.part_count if route else len(parsed.parts) if parsed and parsed.parts else 1,
                "is_multi_part": bool(route.is_multi_part) if route else False,
                "raw_response": "",
                "normalized_response": "",
            }
            event = {
                "step": f"openai_reason_llm_{round_id}_{sample_id}",
                "content": {
                    "idx": idx,
                    "round": round_id,
                    "candidate_id": sample_id,
                    "route_subject": route.subject if route else "general",
                    "route_subfield": route.subfield if route else "general",
                    "answer_format": route.answer_format if route else "auto",
                    "policy": self._policy_trace_summary(policy_artifact),
                    "model": {},
                    "response_preview": "",
                    "repair_preview": "",
                    "repair_used": False,
                    "repair_reason": "request_failed",
                },
            }
            return policy_artifact, event
        response = model_response.content or ""
        policy_artifact = self._parse_model_action(model_response, route, parsed)
        repair_response = ""
        repair_artifact = None
        meaningful_conclusions = [
            item
            for item in policy_artifact.get("derived_conclusions", [])
            if isinstance(item, dict)
            and str(item.get("conclusion") or "").strip()
            and str(item.get("conclusion") or "").strip().upper() != "UNKNOWN"
        ]
        requested_tools = policy_artifact.get("tool_requests", [])
        has_tool_requests = isinstance(requested_tools, list) and bool(requested_tools)
        action = str(policy_artifact.get("action") or "").strip().lower()
        quick_mode = not self.config.enable_dynamic_tools and not self.config.enable_verifier
        needs_repair = not policy_artifact.get("parse_ok", False) or (
            action not in {"stop", "request_reroute"}
            and not meaningful_conclusions
            and not has_tool_requests
        )
        if quick_mode:
            needs_repair = False
        if needs_repair:
            repair_prompt = self._build_policy_repair_prompt(problem, route, rule_context, parsed, round_id, sample_id, response)
            try:
                repair_model_response = self.openai_repair_llm(
                    repair_prompt,
                    temperature=0.0,
                    max_tokens=max(2048, self.config.extractor_max_tokens),
                )
            except Exception as exc:
                repair_response = ""
                policy_artifact["repair_attempted"] = True
                policy_artifact["repair_used"] = False
                policy_artifact["repair_parse_ok"] = False
                policy_artifact["repair_error"] = f"{type(exc).__name__}: {exc}"
                repair_artifact = None
                event = {
                    "step": f"openai_reason_llm_{round_id}_{sample_id}",
                    "content": {
                        "idx": idx,
                        "round": round_id,
                        "candidate_id": sample_id,
                        "route_subject": route.subject if route else "general",
                        "route_subfield": route.subfield if route else "general",
                        "answer_format": route.answer_format if route else "auto",
                        "policy": self._policy_trace_summary(policy_artifact),
                        "model": self._model_response_trace(model_response),
                        "repair_model": {},
                        "response_preview": self._preview(response, limit=400),
                        "repair_preview": "",
                        "repair_used": False,
                        "repair_reason": "repair_request_failed",
                    },
                }
                return policy_artifact, event
            repair_response = repair_model_response.content or ""
            repair_artifact = self._parse_model_action(repair_model_response, route, parsed)
            if repair_artifact.get("parse_ok", False):
                policy_artifact = repair_artifact
                policy_artifact["repair_attempted"] = True
                policy_artifact["repair_used"] = True
                policy_artifact["original_raw_response"] = response
                policy_artifact["repair_raw_response"] = repair_response
                policy_artifact["repair_parse_ok"] = True
            else:
                policy_artifact["repair_attempted"] = True
                policy_artifact["repair_used"] = False
                policy_artifact["original_raw_response"] = response
                policy_artifact["repair_raw_response"] = repair_response
                policy_artifact["repair_parse_ok"] = False
        event = {
            "step": f"openai_reason_llm_{round_id}_{sample_id}",
            "content": {
                "idx": idx,
                "round": round_id,
                "candidate_id": sample_id,
                "route_subject": route.subject if route else "general",
                "route_subfield": route.subfield if route else "general",
                "answer_format": route.answer_format if route else "auto",
                "policy": self._policy_trace_summary(policy_artifact),
                "model": self._model_response_trace(model_response),
                "repair_model": self._model_response_trace(repair_model_response) if needs_repair else {},
                "response_preview": self._preview(response, limit=400),
                "repair_preview": self._preview(repair_response, limit=400) if repair_response else "",
                "repair_used": bool(policy_artifact.get("repair_used", False)),
                "repair_reason": "parse_failed_or_empty_conclusions" if needs_repair else "",
                "repair_parse_ok": bool(repair_artifact and repair_artifact.get("parse_ok", False)),
            },
        }
        return policy_artifact, event

    def _parse_model_action(
        self,
        response: ModelResponse,
        route: RouteDecision | None = None,
        parsed: ParsedProblem | None = None,
    ) -> Dict[str, Any]:
        """Convert native function calls or textual JSON into one policy artifact."""

        if not response.tool_calls:
            artifact = self._parse_policy_artifact(response.content or "", route, parsed)
            artifact["model_response"] = response.to_dict()
            return artifact

        tool_calls = [
            {
                "request_id": call.call_id or f"tool_{index}",
                "tool_name": call.name,
                "arguments": call.arguments,
            }
            for index, call in enumerate(response.tool_calls, start=1)
        ]
        action_data = {
            "action": "call_tools",
            "tool_calls": tool_calls,
            "claims": [],
            "reroute": None,
        }
        serialized_action = json.dumps(action_data, ensure_ascii=False)
        artifact = self._parse_policy_artifact(serialized_action, route, parsed)
        artifact["raw_response"] = response.content or serialized_action
        artifact["model_response"] = response.to_dict()
        if response.has_argument_errors:
            artifact["parse_ok"] = False
            artifact["parse_error"] = "invalid_tool_arguments"
            artifact["tool_argument_errors"] = [
                {
                    "request_id": call.call_id,
                    "tool_name": call.name,
                    "error": call.argument_parse_error,
                    "raw_arguments": call.raw_arguments,
                }
                for call in response.tool_calls
                if call.argument_parse_error is not None
            ]
        return artifact

    @staticmethod
    def _normalize_tool_requests(value: Any) -> List[Dict[str, Any]]:
        if not isinstance(value, list):
            return []
        requests: List[Dict[str, Any]] = []
        for index, item in enumerate(value, start=1):
            if not isinstance(item, dict):
                continue
            tool_name = str(item.get("tool_name") or item.get("name") or "").strip()
            arguments = item.get("arguments") or {}
            if not tool_name or not isinstance(arguments, dict):
                continue
            requests.append(
                {
                    "id": str(item.get("id") or item.get("request_id") or f"tool_{index}"),
                    "tool_name": tool_name,
                    "arguments": arguments,
                    "purpose": str(item.get("purpose") or "").strip(),
                }
            )
        return requests

    def _parse_policy_artifact(
        self,
        response: str,
        route: RouteDecision | None = None,
        parsed: ParsedProblem | None = None,
    ) -> Dict[str, Any]:
        import json

        data = self._extract_json_object(response)
        if not isinstance(data, dict):
            fallback = self._extract_policy_artifact_from_text(response, route, parsed)
            if fallback:
                return fallback
            return {
                "status": "partial",
                "method": "unknown",
                "confidence": 0.0,
                "action": "stop",
                "decision_summary": "",
                "plan": [],
                "current_step": 0,
                "derived_conclusions": [],
                "open_questions": [],
                "notes": "",
                "tool_requests": [],
                "candidate_answer": None,
                "reroute_request": None,
                "parse_ok": False,
                "parse_error": "no_valid_action_json",
                "parse_source": "unparsed_text",
                "route_subject": route.subject if route else "general",
                "route_subfield": route.subfield if route else "general",
                "part_count": route.part_count if route else 1,
                "is_multi_part": bool(route.is_multi_part) if route else False,
                "raw_response": response,
                "normalized_response": response,
            }

        conclusions = []
        notes = str(data.get("notes") or "").strip()
        raw_conclusions = data.get("claims") if isinstance(data.get("claims"), list) else data.get("derived_conclusions")
        if not isinstance(raw_conclusions, list):
            raw_conclusions = []
        for index, item in enumerate(raw_conclusions, start=1):
            if not isinstance(item, dict):
                continue
            conclusion = str(item.get("content") or item.get("conclusion") or "").strip()
            evidence = str(item.get("evidence") or "").strip()
            status = str(item.get("status") or "unknown").lower()
            if self._conclusion_conflicts_with_support(conclusion, evidence, notes):
                conclusion = "UNKNOWN"
                status = "unknown"
            conclusions.append(
                {
                    "claim_id": str(item.get("claim_id") or "").strip(),
                    "part_id": self._safe_int(item.get("part_id"), index),
                    "status": status,
                    "role": str(item.get("role") or "").strip().lower(),
                    "claim_type": str(item.get("claim_type") or "").strip().lower(),
                    "depends_on": list(item.get("depends_on", [])) if isinstance(item.get("depends_on"), list) else [],
                    "evidence_refs": list(item.get("evidence_refs", [])) if isinstance(item.get("evidence_refs"), list) else [],
                    "answer_type": str(item.get("answer_type") or "").strip(),
                    "conclusion": conclusion,
                    "evidence": evidence,
                }
            )
        conclusions = self._enrich_policy_conclusions(conclusions, route, parsed)
        raw_tool_calls = data.get("tool_calls") if isinstance(data.get("tool_calls"), list) else data.get("tool_requests")
        tool_requests = self._normalize_tool_requests(raw_tool_calls)
        action = self._normalize_policy_action(data, tool_requests)
        reroute_request = data.get("reroute") if isinstance(data.get("reroute"), dict) else data.get("reroute_request")

        normalized = {
            "protocol_version": mathmcp_protocol.PROTOCOL_VERSION,
            "message_type": "action_request",
            "action": action,
            "action_explicit": bool(str(data.get("action") or "").strip()),
            "decision_summary": str(data.get("decision_summary") or "").strip(),
            "plan": self._normalize_plan_steps(data.get("plan")),
            "current_step": self._safe_int(data.get("current_step"), 0),
            "status": str(data.get("status") or "partial").lower(),
            "method": str(data.get("method") or "unknown"),
            "confidence": self._safe_float(data.get("confidence"), 0.0),
            "derived_conclusions": conclusions,
            "open_questions": self._string_list(data.get("open_questions")),
            "notes": str(data.get("notes") or "").strip(),
            "tool_requests": tool_requests,
            "candidate_answer": data.get("candidate_answer"),
            "reroute_request": reroute_request,
            "parse_ok": True,
            "route_subject": route.subject if route else "general",
            "route_subfield": route.subfield if route else "general",
            "part_count": route.part_count if route else len(parsed.parts) if parsed and parsed.parts else 1,
            "is_multi_part": bool(route.is_multi_part) if route else bool(parsed.is_multi_part) if parsed else False,
            "raw_response": response,
            "normalized_response": json.dumps(data, ensure_ascii=False),
        }
        return normalized

    @classmethod
    def _conclusion_conflicts_with_support(cls, conclusion: str, evidence: str, notes: str = "") -> bool:
        conclusion_number = cls._parse_number(cls._clean_answer(conclusion))
        if conclusion_number is None:
            return False
        support = " ".join(part for part in (evidence, notes) if part).strip()
        if not support:
            return False
        explicit_result_patterns = [
            r"(?i)\b(?:final\s+answer|answer|maximum\s+value|minimum\s+value|optimal\s+value|optimum)\s*(?:is|=|:)\s*([+\-]?\d+(?:\.\d+)?(?:\s*/\s*[+\-]?\d+(?:\.\d+)?)?)",
            r"(?:最终答案|答案|最大值|最小值|最优值)\s*(?:为|是|=|：|:)\s*([+\-]?\d+(?:\.\d+)?(?:\s*/\s*[+\-]?\d+(?:\.\d+)?)?)",
        ]
        supported_numbers = []
        for pattern in explicit_result_patterns:
            supported_numbers.extend(match.group(1) for match in re.finditer(pattern, support))
        parsed_support = [cls._parse_number(value) for value in supported_numbers]
        parsed_support = [value for value in parsed_support if value is not None]
        return bool(parsed_support) and all(value != conclusion_number for value in parsed_support)

    def _extract_policy_artifact_from_text(
        self,
        response: str,
        route: RouteDecision | None = None,
        parsed: ParsedProblem | None = None,
    ) -> Dict[str, Any] | None:
        conclusions = self._extract_policy_conclusions_from_text(response, route)
        if not conclusions:
            return None
        conclusions = self._enrich_policy_conclusions(conclusions, route, parsed)
        status = "complete"
        if any(str(item.get("status") or "").lower() != "complete" for item in conclusions):
            status = "partial"
        method = self._extract_textual_field(response, ["method", "Method"], default="unknown")
        confidence = self._safe_float(self._extract_textual_field(response, ["confidence", "Confidence"], default=""), 0.85)
        notes = self._extract_textual_field(response, ["notes", "Notes"], default="")
        return {
            "action": "stop",
            "action_explicit": False,
            "status": status,
            "method": method or "unknown",
            "confidence": confidence,
            "decision_summary": "",
            "plan": [],
            "current_step": 0,
            "derived_conclusions": conclusions,
            "open_questions": [],
            "notes": notes,
            "tool_requests": [],
            "candidate_answer": None,
            "reroute_request": None,
            "parse_ok": False,
            "parse_error": "text_response_not_valid_action_json",
            "parse_source": "text_fallback",
            "route_subject": route.subject if route else "general",
            "route_subfield": route.subfield if route else "general",
            "part_count": route.part_count if route else len(parsed.parts) if parsed and parsed.parts else len(conclusions) or 1,
            "is_multi_part": bool(route.is_multi_part) if route else bool(len(conclusions) > 1),
            "raw_response": response,
            "normalized_response": response,
        }

    @classmethod
    def _extract_policy_conclusions_from_text(
        cls,
        response: str,
        route: RouteDecision | None = None,
    ) -> List[Dict[str, Any]]:
        conclusions: Dict[int, Dict[str, Any]] = {}

        def add_conclusion(
            part_id: int,
            conclusion: str,
            status: str = "complete",
            evidence: str = "",
            overwrite: bool = False,
        ) -> None:
            if part_id <= 0:
                return
            cleaned = cls._best_conclusion_fragment(conclusion)
            if not cleaned or not cls._is_plausible_conclusion_text(cleaned):
                return
            score = cls._score_conclusion_text(cleaned)
            current = conclusions.get(part_id)
            current_score = int(current.get("score", -10)) if current else -10
            current_text = str(current.get("conclusion", "")) if current else ""
            better = score > current_score or (overwrite and score == current_score and len(cleaned) >= len(current_text))
            if part_id not in conclusions or better:
                conclusions[part_id] = {
                    "part_id": part_id,
                    "status": status,
                    "conclusion": cleaned,
                    "evidence": evidence.strip(),
                    "score": score,
                }

        # 1) Draft JSON-like snippets embedded in prose.
        json_like_patterns = [
            re.compile(
                r'(?is)["\']part_id["\']\s*:\s*(\d+).*?["\']conclusion["\']\s*:\s*"(.*?)"',
            ),
        ]
        for pattern in json_like_patterns:
            for match in pattern.finditer(response):
                part_id = cls._safe_int(match.group(1), 0)
                conclusion = match.group(2)
                add_conclusion(part_id, conclusion, evidence="extracted from embedded JSON-like draft", overwrite=True)

        # 2) Explicit part conclusion lines.
        line_patterns = [
            re.compile(
                r'(?im)^\s*(?:[\*\-]\s*)?(?:\${1,2}\s*)?(?:[A-Za-z]\w*|I_\d+|R_\d+|f\(x\)|F\(x\))\s*=\s*(.+?)\s*(?:\${1,2}\s*)?$',
            ),
            re.compile(
                r'(?im)^\s*(?:[\*\-]\s*)?(?:Refining\s+)?Part\s+(\d+)\s+Conclusion\s*:\s*(?:"([^"]+)"|`([^`]+)`|([^\n]+))\s*$',
            ),
            re.compile(
                r"(?im)^\s*(?:[\*\-]\s*)?(?:So\s+)?Part\s+(\d+)'s?\s+answer\s+is\s+(.+?)\s*$",
            ),
            re.compile(
                r'(?im)^\s*(?:[\*\-]\s*)?(?:Part\s+(\d+)\s+)?(?:Result|Final Answer|Final answer|The answer|Answer)\s*:\s*(.+?)\s*$',
            ),
        ]
        for pattern in line_patterns:
            for match in pattern.finditer(response):
                part_id = cls._safe_int(match.group(1), 1)
                conclusion = next((group for group in match.groups()[1:] if group), "")
                if conclusion:
                    add_conclusion(
                        part_id,
                        conclusion,
                        evidence=f"extracted from marker '{match.group(0).split(':', 1)[0].strip()}'",
                        overwrite=True,
                    )

        # 3) Marker + following block style, for lines like "So the Fourier series is:".
        block_markers = [
            "The Fourier series is",
            "So the Fourier series is",
            "Result",
            "Final Answer",
            "Final answer",
            "The answer",
            "Answer",
            "The maximum error is bounded by",
            "Error",
        ]
        lines = response.splitlines()
        for idx, raw_line in enumerate(lines):
            line = raw_line.strip()
            if not line:
                continue
            line_lower = line.lower()
            marker = next((item for item in block_markers if item.lower() in line_lower), "")
            if not marker:
                continue
            after = line[line_lower.find(marker.lower()) + len(marker) :].lstrip()
            if after.startswith(":") or after.startswith("："):
                after = after[1:].lstrip()
            block = after
            if not block:
                collected: List[str] = []
                for follower in lines[idx + 1 : idx + 4]:
                    follower_text = follower.strip()
                    if not follower_text:
                        if collected:
                            break
                        continue
                    if re.match(r"(?i)^(?:part\s+\d+|result|final answer|final answer|answer|conclusion)\b", follower_text):
                        break
                    collected.append(follower_text)
                block = " ".join(collected)
            if not block:
                continue
            if route and route.is_multi_part and "part" not in marker.lower() and len(conclusions) >= route.part_count:
                continue
            if marker.lower().startswith("the fourier series is") or marker.lower().startswith("so the fourier series is"):
                part_id = 1
            else:
                part_id = 1 if not route or route.part_count <= 1 else min(len(conclusions) + 1, route.part_count)
            add_conclusion(part_id, block, evidence=f"extracted from marker '{marker}'", overwrite=False)

        if not conclusions:
            return []
        ordered = []
        for part_id in sorted(conclusions):
            item = dict(conclusions[part_id])
            item.pop("score", None)
            ordered.append(item)
        if route and route.part_count > len(ordered):
            for part_id in range(1, route.part_count + 1):
                if part_id not in conclusions:
                    ordered.append(
                        {
                            "part_id": part_id,
                            "status": "unknown",
                            "conclusion": "UNKNOWN",
                            "evidence": "",
                        }
                    )
        return ordered

    @staticmethod
    def _extract_textual_field(text: str, field_names: List[str], default: str = "") -> str:
        for field in field_names:
            pattern = re.compile(rf'(?is)["\']?{re.escape(field)}["\']?\s*:\s*"?([^"\n]+)"?')
            match = pattern.search(text)
            if match:
                return match.group(1).strip()
        return default

    @staticmethod
    def _score_conclusion_text(text: str) -> int:
        cleaned = re.sub(r"\s+", " ", text.strip())
        score = 0
        math_tokens = ["\\frac", "\\sum", "\\ln", "\\sin", "\\cos", "\\tan", "\\cot", "^", "=", "π", "pi", "x", "y", "m", "n", "C", "/", "(", ")"]
        score += sum(1 for token in math_tokens if token in cleaned)
        if re.search(r"\d", cleaned):
            score += 1
        if re.search(r"[A-Za-z]{3,}", cleaned) and len(re.findall(r"[A-Za-z]+", cleaned)) > 8:
            score -= 2
        if re.search(r"\b(?:given by|i will|writing|prone|formatting|commentary|verify|check|let me|candidate|direct answer|need to|wait)\b", cleaned.lower()):
            score -= 3
        if len(cleaned) > 220:
            score -= 1
        return score

    @classmethod
    def _best_conclusion_fragment(cls, text: str) -> str:
        cleaned = cls._clean_answer(text)
        if not cleaned:
            return ""
        fragments = [cleaned]
        for left, right in re.findall(r'"([^"]+)"|`([^`]+)`', cleaned):
            fragment = left or right
            if fragment:
                fragments.append(cls._clean_answer(fragment))
        if "->" in cleaned or "=>" in cleaned:
            for piece in re.split(r"\s*(?:->|=>)\s*", cleaned):
                piece = cls._clean_answer(piece)
                if piece:
                    fragments.append(piece)
        if "=" in cleaned:
            for piece in re.split(r"\s*=\s*", cleaned):
                piece = cls._clean_answer(piece)
                if piece:
                    fragments.append(piece)
        best = ""
        best_score = -10**9
        for fragment in fragments:
            if not fragment:
                continue
            score = cls._score_conclusion_text(fragment)
            if score > best_score or (score == best_score and len(fragment) < len(best)):
                best = fragment
                best_score = score
        return best

    @staticmethod
    def _is_plausible_conclusion_text(text: str) -> bool:
        cleaned = re.sub(r"\s+", " ", text.strip())
        if not cleaned:
            return False
        lowered = cleaned.lower()
        if lowered in {"unknown", "none", "null", "n/a", "-", "yes", "no"}:
            return True
        if OpenAIMathEnvironment._is_placeholder_answer(cleaned):
            return False
        if OpenAIMathEnvironment._needs_answer_repair(cleaned):
            return False
        if re.search(
            r"\b(?:the polynomial expansion|the error bound expression|vs this one|handle partial/unknown status|partial/unknown status|candidate solution|thinking process|analysis|commentary|direct answer|final answer is|result is|answer is|independent of|too long|let's|however|perhaps|maybe)\b",
            lowered,
        ):
            return False
        math_signals = [
            "\\frac",
            "\\sum",
            "\\ln",
            "\\sin",
            "\\cos",
            "\\tan",
            "\\cot",
            "^",
            "=",
            "π",
            "sqrt",
            "/",
            "(",
            ")",
            "{",
            "}",
            "[",
            "]",
            "|",
        ]
        has_math_signal = any(token in cleaned for token in math_signals) or bool(re.search(r"\d", cleaned))
        if has_math_signal:
            return True
        if re.fullmatch(r"[A-Za-z]+", cleaned):
            return len(cleaned) <= 5
        return False

    def _compile_answer(
        self,
        problem: str,
        policy_artifact: Dict[str, Any],
        idx: int,
        sample_id: int,
        route: RouteDecision | None = None,
        parsed: ParsedProblem | None = None,
        round_id: int = 0,
    ) -> Tuple[Dict[str, Any], Dict]:
        compiler_artifact, event = answer_compiler.compile_answer(policy_artifact, route, parsed)
        event["step"] = f"answer_compile_{round_id}_{sample_id}"
        if isinstance(event.get("content"), dict):
            event["content"] = {
                "round": round_id,
                "candidate_id": sample_id,
                "answer": str(compiler_artifact.get("answer") or ""),
                "part_count": int(compiler_artifact.get("part_count") or 0),
                "missing_parts": list(compiler_artifact.get("missing_parts", []) or []),
                "answer_valid": bool(compiler_artifact.get("answer_valid", False)),
                "needs_repair": bool(compiler_artifact.get("needs_repair", False)),
            }
        return compiler_artifact, event

    def _repair_answer(
        self,
        problem: str,
        candidate: Dict[str, Any],
        idx: int,
        sample_id: int,
        route: RouteDecision | None = None,
        parsed: ParsedProblem | None = None,
        round_id: int = 0,
    ) -> Tuple[Tuple[str, str], Dict]:
        compiler_artifact, event = self._compile_answer(problem, candidate, idx, sample_id, route, parsed, round_id)
        event["step"] = f"answer_repair_{round_id}_{sample_id}"
        answer = str(compiler_artifact.get("answer", "") or "")
        raw_answer = str(compiler_artifact.get("raw_protocol", "") or "")
        if self._needs_answer_repair(answer):
            return ("", ""), event
        return (raw_answer, answer), event

    @staticmethod
    def _verifier_allows_llm_fallback(route: RouteDecision | None) -> bool:
        if route is None:
            return True
        return str(route.verifier_profile or "").strip().lower() == "llm_judge"

    @staticmethod
    def _answer_supports_math_fallback(text: str) -> bool:
        cleaned = answer_check.normalize_text(text)
        if not cleaned:
            return False
        if re.search(r"\d", cleaned):
            return True
        return any(
            signal in cleaned
            for signal in (
                "\\frac",
                "\\sqrt",
                "\\sum",
                "\\int",
                "\\lim",
                "\\sin",
                "\\cos",
                "\\tan",
                "\\cot",
                "\\ln",
                "\\log",
                "π",
                "^",
                "=",
                "/",
            )
        )

    @staticmethod
    def _candidate_solution_text(candidate: str) -> str:
        extracted = answer_check.extract_answer(candidate)
        return extracted if extracted else candidate

    def _deterministic_verification_stage(
        self,
        candidate: str,
        candidate_answer: str,
        route: RouteDecision | None = None,
    ) -> Tuple[VerificationResult, Dict[str, Any], bool]:
        candidate_solution = self._candidate_solution_text(candidate)
        candidate_solution_normalized = answer_check.normalize_text(candidate_solution)
        candidate_answer_normalized = answer_check.normalize_text(candidate_answer)
        verifier_profile = route.verifier_profile if route else "llm_judge"
        evidence = {
            "verifier_profile": verifier_profile,
            "candidate_solution": candidate_solution,
            "candidate_solution_normalized": candidate_solution_normalized,
            "candidate_answer": candidate_answer,
            "candidate_answer_normalized": candidate_answer_normalized,
        }

        structure_check = self._validate_answer_structure(candidate_answer, route) if route else {
            "valid": bool(candidate_answer.strip()),
            "issues": [],
            "missing_parts": [],
        }
        evidence["structure_valid"] = bool(structure_check["valid"])
        evidence["missing_parts"] = list(structure_check.get("missing_parts", []))
        evidence["structure_issues"] = list(structure_check.get("issues", []))
        if not structure_check["valid"]:
            return (
                VerificationResult(
                    verdict="B",
                    valid=False,
                    issues=list(structure_check["issues"]),
                    repair_hint="候选最终答案格式不完整，先修复答案结构再进入数学验证。",
                ),
                evidence,
                False,
            )

        support_check = answer_check.answers_match(candidate_answer, candidate_solution)
        evidence["support_match_type"] = support_check.match_type
        evidence["support_failure_type"] = support_check.failure_type
        evidence["support_gold_match"] = support_check.gold_match

        if support_check.gold_match:
            return (
                VerificationResult(verdict="A", valid=True, issues=[], repair_hint=""),
                evidence,
                True,
            )

        issues = [
            {
                "type": "answer_support_mismatch",
                "message": "Candidate final answer does not match the answer extracted from the candidate solution.",
            }
        ]
        repair_hint = "候选解答中的最终答案与答案协议块不一致，请重新整理最终答案。"
        if not self._verifier_allows_llm_fallback(route):
            return (
                VerificationResult(verdict="B", valid=False, issues=issues, repair_hint=repair_hint),
                evidence,
                True,
            )
        if not self._answer_supports_math_fallback(candidate_answer):
            return (
                VerificationResult(verdict="B", valid=False, issues=issues, repair_hint=repair_hint),
                evidence,
                False,
            )
        return (
            VerificationResult(verdict="B", valid=False, issues=issues, repair_hint=repair_hint),
            evidence,
            False,
        )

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
                        "repair_hint": "重新调用 answer_compile，生成明确的 ANSWER 协议块。",
                    },
                }
            ]
        deterministic_result, evidence, needs_llm = self._deterministic_verification_stage(candidate, candidate_answer, route)
        trace.append(
            {
                "step": f"verifier_deterministic_{round_id}_{candidate_id}",
                "content": {
                    "round": round_id,
                    "candidate_id": candidate_id,
                    "candidate_answer": candidate_answer,
                    "route_subject": route.subject if route else "general",
                    "route_subfield": route.subfield if route else "general",
                    "verifier_profile": route.verifier_profile if route else "llm_judge",
                    "verdict": deterministic_result.verdict,
                    "valid": deterministic_result.valid,
                    "issues": deterministic_result.issues,
                    "repair_hint": deterministic_result.repair_hint,
                    "needs_llm_fallback": needs_llm,
                    **evidence,
                },
            }
        )
        if deterministic_result.valid:
            return 1.0, trace
        if not needs_llm:
            return 0.0, trace
        votes = []
        for vote_id in range(self.config.verifier_voting_times):
            try:
                verifier_response = self.openai_verifier_agent(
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
                verdict = verifier_response.content or ""
            except Exception as exc:  # noqa: BLE001 - keep one bad vote from aborting the whole problem.
                verdict = ""
                parsed = VerificationResult(
                    verdict="B",
                    valid=False,
                    issues=[
                        {
                            "type": "verifier_request_failed",
                            "message": f"{type(exc).__name__}: {exc}",
                        }
                    ],
                    repair_hint="验证请求失败，改为重新生成或降低候选复杂度。",
                )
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
                            "model": {},
                            "response_preview": f"{type(exc).__name__}: {exc}",
                            "verification_mode": "llm_fallback",
                        },
                    }
                )
                votes.append(False)
                continue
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
                        "model": self._model_response_trace(verifier_response),
                        "response_preview": self._preview(verdict, limit=500),
                        "verification_mode": "llm_fallback",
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
        return mathmcp_protocol.extract_json_object(text)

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
            part_text = OpenAIMathEnvironment._numbered_part_text(answer, part_id)
            if OpenAIMathEnvironment._part_allows_none_value(route, part_id, part_text):
                continue
            if (
                not any(re.search(pattern, answer) for pattern in patterns)
                or OpenAIMathEnvironment._part_is_unknown_or_empty(part_text)
                or OpenAIMathEnvironment._part_is_unknown_placeholder(part_text)
            ):
                missing_parts.append(part_id)
        return {"complete": not missing_parts and bool(answer.strip()), "missing_parts": missing_parts}

    @staticmethod
    def _numbered_part_text(answer: str, part_id: int) -> str:
        pattern = re.compile(
            rf"(?ms)(?:^|\n)\s*{part_id}\s*[\.\)、:：]\s*(.*?)(?=(?:\n\s*\d+\s*[\.\)、:：])|\Z)"
        )
        match = pattern.search(answer)
        return match.group(1).strip() if match else ""

    @staticmethod
    def _part_is_unknown_or_empty(value: str) -> bool:
        cleaned = value.strip()
        if not cleaned:
            return True
        return cleaned.lower() in {"unknown", "unk", "n/a", "none", "null", "-"}

    @staticmethod
    def _part_is_unknown_placeholder(value: str) -> bool:
        cleaned = re.sub(r"\s+", " ", value.strip().lower())
        if not cleaned:
            return True
        placeholder_patterns = [
            r"answer for sub-?question \d+",
            r"answer for sub-?problem \d+",
            r"answer for part \d+",
            r"answer for item \d+",
            r"sub-?question \d+",
            r"sub-?problem \d+",
        ]
        return any(re.fullmatch(pattern, cleaned) for pattern in placeholder_patterns)

    @staticmethod
    def _part_allows_none_value(route: RouteDecision, part_id: int, part_text: str) -> bool:
        if part_id <= 0 or part_id > len(route.part_formats):
            return False
        answer_type = str(route.part_formats[part_id - 1]).lower()
        if answer_type not in {"classification_or_points", "classification", "points", "classification_or_set"}:
            return False
        cleaned = part_text.strip().lower()
        if cleaned in {"none", "null", "n/a", "-", "no", "no answer"}:
            return True
        return bool(
            re.search(
                r"\bnone\b|\bnull\b|\bno (?:relative )?(?:minimum|maximum|saddle point|solution|root|roots|points?)\b",
                cleaned,
            )
        )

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
            subject_candidates=route.subject_candidates,
            method_candidates=[subroute.method for subroute in subroutes[:4]],
            skills=route.skills,
            knowledge_cards=route.knowledge_cards,
            verifiers=route.verifiers,
            budgets=route.budgets,
            capabilities=route.capabilities,
            required_evidence=route.required_evidence,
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
            "active_tools": state.active_tools,
            "active_tools_count": len(state.active_tools),
            "capabilities": state.capabilities,
            "required_evidence": state.required_evidence,
            "loaded_tools": state.loaded_tools,
            "verified_facts": state.verified_facts[-8:],
            "verified_facts_count": len(state.verified_facts),
            "claims_count": len(state.claims),
            "verified_claims_count": len(state.verified_claims),
            "failed_claims_count": len(state.failed_claims),
            "latest_observations_count": len(state.latest_observations),
            "verification_report": state.verification_report,
            "budgets": state.budgets,
            "solve_state": state.solve_state,
            "policy_action": state.policy_action,
            "policy_current_step": state.policy_current_step,
            "policy_plan": state.policy_plan,
            "policy_decision_summary": state.policy_decision_summary,
            "tool_feedback_count": len(state.tool_feedback),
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
    def _extract_final_answer(cls, text: str) -> str:
        _, answer = answer_extractor.structured_extract(text, None)
        if answer:
            return answer
        return ""

    @classmethod
    def _extract_final_answer_details(cls, text: str) -> Tuple[str, str]:
        return answer_extractor.extract_final_answer_details(text)

    @classmethod
    def _extract_protocol_answer_details(cls, text: str, route: RouteDecision | None = None) -> Tuple[str, str]:
        return answer_extractor.structured_extract(text, route)

    @staticmethod
    def _answer_protocol_block(text: str) -> str:
        return answer_extractor.answer_protocol_block(text)

    @classmethod
    def _parse_answer_protocol_parts(cls, block: str) -> Dict[int, str]:
        return answer_extractor.parse_answer_protocol_parts(block)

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

    @staticmethod
    def _looks_like_structured_answer(value: str) -> bool:
        text = value.strip()
        if re.fullmatch(r"[\{\[\(]?\s*[+\-]?\d+(?:\.\d+)?(?:\s*/\s*[+\-]?\d+(?:\.\d+)?)?(\s*[,，]\s*[+\-]?\d+(?:\.\d+)?(?:\s*/\s*[+\-]?\d+(?:\.\d+)?)?)+\s*[\}\]\)]?", text):
            return True
        if re.fullmatch(r"[\[\(]\s*[+\-]?\d+(?:\.\d+)?\s*,\s*[+\-]?\d+(?:\.\d+)?\s*[\]\)]", text):
            return True
        return False

    @classmethod
    def _clean_answer(cls, value: str) -> str:
        return answer_extractor.sanitize(value)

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
            "answer for sub-question",
            "answer for sub-problem",
            "answer for part",
            "answer for item",
            "sub-question",
            "sub-problem",
            "e.g.",
            "for example",
            "not including labels",
            "result only",
            "value only",
            "output format",
            "should be the result",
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


def build_environment(client: InternChatClient, config: AgentConfig | None = None) -> OpenAIMathEnvironment:
    """Create the component environment consumed by the workflow nodes."""

    return OpenAIMathEnvironment(client=client, config=config)


__all__ = ["OpenAIModelAgent", "OpenAIMathEnvironment", "build_environment"]


# ===================== PARTICIPANT DESIGN AREA END =====================


