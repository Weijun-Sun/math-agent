from __future__ import annotations

import json
import operator
import re
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Annotated, Any, Dict, List, Tuple, TypedDict

from langgraph.graph import END, START, StateGraph

from llm_client import InternChatClient
from math_agent.answering import answer_extractor, compiler as answer_compiler
from math_agent.verification import answer_check
from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.schemas import StructuredResult
from math_agent import rule_tools as rule_solvers
from math_agent.knowledge.capabilities import subjects as router_taxonomy
from math_agent.mathmcp.tool_executor import MathToolDispatcher
from math_agent.agent_algorithms.drt_math.config import AgentConfig
from math_agent.agent_algorithms.drt_math.constants import (
    ANSWER_REPAIR_MAX_TOKENS,
    CLAIM_TYPES_REQUIRING_EVIDENCE,
    POLICY_MAX_TOKENS_COMPLEX,
    POLICY_MAX_TOKENS_MULTI,
    POLICY_MAX_TOKENS_SINGLE,
    ROUTE_CLAIM_TYPE_HINTS,
)
from math_agent.agent_algorithms.drt_math.prompts import (
    ANSWER_COMPILER_PROMPT,
    EXTRACT_PROMPT,
    POLICY_PROMPT,
    POLICY_REPAIR_PROMPT,
    VERIFIER_PROMPT,
)
from math_agent.schemas import (
    MathGraphState,
    MathState,
    MethodRoute,
    ParsedProblem,
    ProblemPart,
    RouteDecision,
    RuleContext,
    SolveState,
    VerificationResult,
)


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


class ReasoningAgent:
    """Meta-agent orchestrator with specialist sub-agent hooks."""

    def __init__(self, client: InternChatClient, config: AgentConfig | None = None) -> None:
        self.config = config or AgentConfig()
        self.policy_agent = SimpleAgent(client, POLICY_PROMPT, "policy_agent")
        self.policy_repair_agent = SimpleAgent(client, POLICY_REPAIR_PROMPT, "policy_repair_agent")
        self.extract_agent = SimpleAgent(client, EXTRACT_PROMPT, "extract_agent")
        self.verifier_agent = SimpleAgent(client, VERIFIER_PROMPT, "verifier_agent")
        self.tool_dispatcher = MathToolDispatcher()
        self.graph = self._build_graph()

    def solve(self, problem: str, metadata: Dict) -> Dict:
        session_id = str(metadata.get("session_id") or mathmcp_protocol.new_protocol_id("session"))
        runtime_metadata = dict(metadata or {})
        runtime_metadata.setdefault("max_tool_calls", self.config.max_tool_calls_per_round * max(1, self.config.max_rounds))
        runtime_metadata.setdefault("max_reasoning_rounds", max(1, self.config.max_rounds))
        runtime_metadata.setdefault("max_reroutes", 1)
        graph_state: MathGraphState = {
            "raw_problem": problem,
            "idx": metadata.get("idx", 0),
            "session_id": session_id,
            "protocol_version": mathmcp_protocol.PROTOCOL_VERSION,
            "round_id": 0,
            "repair_hint": "",
            "solve_state": self._initial_solve_state(problem, runtime_metadata, session_id=session_id),
            "active_tools": [],
            "capabilities": [],
            "loaded_tools": [],
            "required_evidence": [],
            "verified_facts": [],
            "latest_observations": [],
            "claims": [],
            "verified_claims": [],
            "failed_claims": [],
            "budgets": {},
            "verification_report": {},
            "policy_artifact": {},
            "policy_action": "stop",
            "policy_plan": [],
            "policy_current_step": 0,
            "policy_decision_summary": "",
            "policy_candidate_answer": "",
            "policy_reroute_request": {},
            "tool_feedback": [],
            "compiled_artifact": {},
            "policy_candidates": [],
            "compiled_candidates": [],
            "scored_candidates": [],
            "candidate_pool": [],
            "attempts": [],
            "routes": [],
            "rules": [],
            "errors": [],
            "trace": [],
            "done": False,
        }
        try:
            final_state = self.graph.invoke(graph_state)
        except Exception as exc:  # noqa: BLE001 - keep per-item execution resilient.
            final_state = {
                "final_response": "UNKNOWN",
                "structured_result": StructuredResult.llm(
                    "UNKNOWN",
                    subject="general",
                    subfield="general",
                    confidence=0.0,
                    summary="LangGraph 流程执行失败。",
                    hint="检查 extract / verifier / policy 请求是否返回异常。",
                    metadata={
                        "state_summary": self._state_summary(self._math_state_from_graph_state(graph_state)),
                        "error": f"{type(exc).__name__}: {exc}",
                    },
                ).to_dict(),
                "trace": [
                    {
                        "step": "graph_error",
                        "content": {
                            "error": f"{type(exc).__name__}: {exc}",
                            "state_summary": self._state_summary(self._math_state_from_graph_state(graph_state)),
                        },
                    }
                ],
            }
        final_response = str(final_state.get("final_response", "") or "")
        structured_result = final_state.get("structured_result")
        if not isinstance(structured_result, dict):
            structured_result = {}
        trace = final_state.get("trace", [])
        if not final_response.strip():
            final_response = "UNKNOWN"
        if not structured_result:
            structured_result = StructuredResult.llm(
                final_response,
                subject=(final_state.get("route", {}) or {}).get("subject", "general"),
                subfield=(final_state.get("route", {}) or {}).get("subfield", "general"),
                confidence=0.0,
                summary="LangGraph 流程结束时未获得可验证答案。",
                hint="检查路由、协议编译和 verifier 阶段。",
                metadata={"state_summary": self._state_summary(self._math_state_from_graph_state(final_state))},
            ).to_dict()
        return {
            "final_response": final_response,
            "structured_result": structured_result,
            "trace": trace,
        }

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
    def _refresh_remaining_budget(state: Dict[str, Any]) -> Dict[str, Any]:
        refreshed = dict(state or {})
        refreshed["remaining_budget"] = mathmcp_protocol.remaining_budget(refreshed)
        return refreshed

    @staticmethod
    def _allocate_seq_id(state: Dict[str, Any], key: str, prefix: str) -> str:
        updated = dict(state or {})
        seq_key = f"_{key}_seq"
        seq = int(updated.get(seq_key, 0)) + 1
        updated[seq_key] = seq
        return prefix + f"_{seq:03d}"

    @staticmethod
    def _commit_observation(
        state: Dict[str, Any],
        *,
        request_id: str,
        source: Dict[str, Any],
        status: str,
        result: Any = None,
        result_type: str = "",
        claim_id: str = "",
        verified: bool = False,
        error: str | None = None,
        phase: str = "",
    ) -> tuple[Dict[str, Any], Dict[str, Any]]:
        updated = dict(state or {})
        observation_id = f"obs_{int(updated.get('_observation_seq', 0)) + 1:03d}"
        updated["_observation_seq"] = int(updated.get("_observation_seq", 0)) + 1
        observation = mathmcp_protocol.build_observation(
            request_id=request_id,
            claim_id=claim_id,
            source=source,
            status=status,
            result=result,
            result_type=result_type,
            verified=verified,
            error=error,
            observation_id=observation_id,
        ).to_dict()
        observations = dict(updated.get("observations", {}) or {})
        observations[observation_id] = observation
        updated["observations"] = observations
        if source.get("type") == "tool" and str(status).strip().lower() == "success":
            updated["used_tool_calls"] = int(updated.get("used_tool_calls", 0)) + 1
        if phase:
            updated["current_phase"] = phase
        updated["verification_status"] = str(updated.get("verification_status") or "pending")
        return ReasoningAgent._refresh_remaining_budget(updated), observation

    @staticmethod
    def _commit_claim(
        state: Dict[str, Any],
        *,
        part_id: int,
        content: str,
        role: str,
        claim_type: str,
        evidence_refs: List[str] | None = None,
        depends_on: List[str] | None = None,
        status: str = "proposed",
        verification_kind: str = "",
        claim_id: str = "",
    ) -> tuple[Dict[str, Any], Dict[str, Any]]:
        updated = dict(state or {})
        claim_identifier = claim_id or f"claim_{int(updated.get('_claim_seq', 0)) + 1:03d}"
        updated["_claim_seq"] = int(updated.get("_claim_seq", 0)) + 1
        claim = mathmcp_protocol.build_claim(
            part_id=part_id,
            content=content,
            role=role,
            claim_type=claim_type,
            evidence_refs=evidence_refs or [],
            depends_on=depends_on or [],
            status=status,
            verification_kind=verification_kind,
            claim_id=claim_identifier,
        ).to_dict()
        if str(claim.get("status") or "").strip().lower() in {"verified", "complete"} and not mathmcp_protocol.validate_claim(claim, updated):
            claim["status"] = "unresolved" if str(claim.get("role") or "").strip().lower() == "computed" else "failed"
        claim_status = str(claim.get("status") or status or "proposed").strip().lower()
        claims = dict(updated.get("claims", {}) or {})
        claims[claim_identifier] = claim
        updated["claims"] = claims
        if claim_status in {"verified", "complete"}:
            verified = dict(updated.get("verified_claims", {}) or {})
            verified[claim_identifier] = claim
            updated["verified_claims"] = verified
        elif claim_status in {"failed", "rejected"}:
            failed = dict(updated.get("failed_claims", {}) or {})
            failed[claim_identifier] = claim
            updated["failed_claims"] = failed
        else:
            unresolved = dict(updated.get("unresolved_claims", {}) or {})
            unresolved[claim_identifier] = claim
            updated["unresolved_claims"] = unresolved
        return ReasoningAgent._refresh_remaining_budget(updated), claim


    @staticmethod
    def _route_capabilities(route: RouteDecision | None, parsed: ParsedProblem | None = None) -> List[str]:
        capabilities: List[str] = []
        if route:
            capabilities.append(f"{route.subject}.{route.subfield}" if route.subfield != "general" else route.subject)
            capabilities.append(f"{route.subject}.verification.{route.verifier_profile}")
            capabilities.extend(f"{route.subject}.method.{method}" for method in route.method_candidates[:3] if method)
        if parsed:
            capabilities.extend(f"problem.{ptype}" for ptype in parsed.problem_type[:3] if ptype)
        return list(dict.fromkeys(capabilities))

    @staticmethod
    def _required_evidence_for_route(route: RouteDecision | None) -> List[str]:
        if route is None:
            return []
        mapping = {
            "derivatives_extrema": ["critical_points", "hessian_matrix", "hessian_determinant"],
            "limits_continuity": ["limit_expr"],
            "integrals_methods": ["definite_integral", "indefinite_integral"],
            "series_convergence": ["series_sum", "taylor_expand"],
            "linear_algebra_symbolic": ["determinant", "matrix_rank", "eigenvalues"],
            "simple_residue": ["residue_at"],
        }
        required = list(mapping.get(route.subfield, []))
        return list(dict.fromkeys(required))

    @staticmethod
    def _normalize_claim_type(value: Any) -> str:
        return mathmcp_protocol.normalize_claim_type(value)

    @classmethod
    def _route_claim_type_hint(cls, route: RouteDecision | None) -> str:
        return mathmcp_protocol.route_claim_type_hint(route.subfield if route else "")

    @classmethod
    def _infer_claim_type(
        cls,
        conclusion: str,
        evidence: str = "",
        route: RouteDecision | None = None,
        answer_type: str = "",
    ) -> str:
        route_subfield = route.subfield if route else ""
        return mathmcp_protocol.infer_claim_type(
            conclusion,
            evidence,
            route_subfield=route_subfield,
            answer_type=answer_type,
        )

    @classmethod
    def _claim_evidence_requirements(cls, claim_type: str, route: RouteDecision | None = None) -> List[str]:
        if cls._normalize_claim_type(claim_type) not in CLAIM_TYPES_REQUIRING_EVIDENCE:
            return []
        if route is None:
            return []
        return list(route.required_evidence)

    @staticmethod
    def _evidence_token_matches_tool(token: str, tool_name: str) -> bool:
        return mathmcp_protocol.evidence_token_matches_tool(token, tool_name)

    @classmethod
    def _enrich_policy_conclusion(
        cls,
        item: Dict[str, Any],
        route: RouteDecision | None = None,
        parsed: ParsedProblem | None = None,
        fallback_part_id: int = 1,
    ) -> Dict[str, Any]:
        enriched = dict(item)
        part_id = cls._safe_int(enriched.get("part_id"), fallback_part_id)
        answer_type = ""
        if parsed and parsed.parts:
            for part in parsed.parts:
                if part.id == part_id:
                    answer_type = part.answer_type
                    break
        claim_type = cls._normalize_claim_type(enriched.get("claim_type")) or cls._infer_claim_type(
            str(enriched.get("conclusion") or ""),
            str(enriched.get("evidence") or ""),
            route,
            answer_type,
        )
        enriched["part_id"] = part_id
        enriched["claim_type"] = claim_type
        if enriched.get("claim_id") is not None:
            enriched["claim_id"] = str(enriched["claim_id"]).strip()
        if isinstance(enriched.get("depends_on"), list):
            enriched["depends_on"] = [str(item).strip() for item in enriched.get("depends_on", []) if str(item).strip()]
        if isinstance(enriched.get("evidence_refs"), list):
            enriched["evidence_refs"] = [str(item).strip() for item in enriched.get("evidence_refs", []) if str(item).strip()]
        return enriched

    @classmethod
    def _enrich_policy_conclusions(
        cls,
        conclusions: List[Dict[str, Any]],
        route: RouteDecision | None = None,
        parsed: ParsedProblem | None = None,
    ) -> List[Dict[str, Any]]:
        enriched = []
        for index, item in enumerate(conclusions, start=1):
            if not isinstance(item, dict):
                continue
            enriched.append(cls._enrich_policy_conclusion(item, route, parsed, index))
        return enriched

    @classmethod
    def _first_claim_type_from_content(cls, content: Any) -> str:
        if not isinstance(content, dict):
            return "logical"
        derived = content.get("derived_conclusions")
        if not isinstance(derived, list):
            return "logical"
        for item in derived:
            if not isinstance(item, dict):
                continue
            claim_type = cls._normalize_claim_type(item.get("claim_type"))
            if claim_type:
                return claim_type
        return "logical"

    @staticmethod
    def _tool_evidence_summary(tool_feedback: List[Dict[str, Any]] | None) -> Dict[str, Any]:
        summary = {
            "executed_tools": [],
            "successful_tools": [],
            "failed_tools": [],
        }
        for item in tool_feedback or []:
            if not isinstance(item, dict):
                continue
            tool_name = str(item.get("tool_name") or "").strip()
            if not tool_name:
                continue
            summary["executed_tools"].append(tool_name)
            if str(item.get("status") or "").strip().lower() == "success":
                summary["successful_tools"].append(tool_name)
            else:
                summary["failed_tools"].append(tool_name)
        for key in summary:
            summary[key] = list(dict.fromkeys(summary[key]))
        return summary

    @classmethod
    def _evidence_gate(
        cls,
        route: RouteDecision | None,
        tool_feedback: List[Dict[str, Any]] | None,
        policy_artifact: Dict[str, Any] | None = None,
        claims: List[Dict[str, Any]] | None = None,
    ) -> Dict[str, Any]:
        return mathmcp_protocol.evidence_gate(
            route_required_evidence=list(route.required_evidence if route else []),
            tool_feedback=tool_feedback,
            policy_artifact=policy_artifact,
            claims=claims,
        )

    @staticmethod
    def _merge_solve_state(current: Dict[str, Any] | None, **patch: Any) -> Dict[str, Any]:
        state = dict(current or {})
        for key, value in patch.items():
            if value is None:
                continue
            if isinstance(value, dict) and isinstance(state.get(key), dict):
                merged = dict(state.get(key, {}))
                merged.update(value)
                state[key] = merged
            elif isinstance(value, list):
                existing = state.get(key, [])
                if isinstance(existing, list):
                    state[key] = list(existing) + list(value)
                else:
                    state[key] = list(value)
            else:
                state[key] = value
        return state

    def _build_graph(self):
        graph = StateGraph(MathGraphState)
        graph.add_node("extract", self._graph_extract)
        graph.add_node("route", self._graph_route)
        graph.add_node("rule_context", self._graph_rule_context)
        graph.add_node("rule_solve", self._graph_rule_solve)
        graph.add_node("policy_generate", self._graph_policy_generate)
        graph.add_node("score_candidates", self._graph_score_candidates)
        graph.add_node("action_router", self._graph_action_router)
        graph.add_node("protocol_repair", self._graph_protocol_repair)
        graph.add_node("route_adjust", self._graph_route_adjust)
        graph.add_node("finalize", self._graph_finalize)

        graph.add_edge(START, "extract")
        graph.add_edge("extract", "route")
        graph.add_edge("route", "rule_context")
        graph.add_edge("rule_context", "rule_solve")
        graph.add_conditional_edges(
            "rule_solve",
            self._graph_after_rule,
            {
                "policy_generate": "policy_generate",
                "finalize": "finalize",
            },
        )
        graph.add_edge("policy_generate", "score_candidates")
        graph.add_edge("score_candidates", "action_router")
        graph.add_conditional_edges(
            "action_router",
            self._graph_after_action,
            {
                "policy_generate": "policy_generate",
                "protocol_repair": "protocol_repair",
                "route_adjust": "route_adjust",
                "finalize": "finalize",
            },
        )
        graph.add_edge("route_adjust", "policy_generate")
        graph.add_edge("protocol_repair", "policy_generate")
        graph.add_edge("finalize", END)
        return graph.compile()

    def _graph_extract(self, state: MathGraphState) -> Dict[str, Any]:
        idx = state.get("idx", 0)
        parsed = self._extract_problem(state["raw_problem"], idx)
        payload = asdict(parsed)
        solve_state = self._merge_solve_state(
            state.get("solve_state", {}),
            current_phase="extract",
            problem_spec={
                "idx": idx,
                "target": parsed.target,
                "problem_type": parsed.problem_type,
                "variables": parsed.variables,
                "conditions": parsed.conditions,
                "part_count": parsed.part_count,
                "is_multi_part": parsed.is_multi_part,
                "answer_format": parsed.answer_format,
            },
            subproblems=[asdict(part) for part in parsed.parts],
        )
        solve_state, observation = self._commit_observation(
            solve_state,
            request_id=f"extract_{idx}",
            source={"type": "parser", "name": "extract_problem"},
            status="success",
            result={
                "problem_type": parsed.problem_type,
                "variables": parsed.variables,
                "conditions_count": len(parsed.conditions),
                "part_count": parsed.part_count,
            },
            result_type="parsed_problem",
            verified=True,
            phase="extract",
        )
        return {
            "solve_state": solve_state,
            "parsed": payload,
            "verified_facts": self._facts_from_parsed(parsed),
            "latest_observations": [observation],
            "trace": [{"step": "extract_agent", "content": payload}],
        }

    def _graph_route(self, state: MathGraphState) -> Dict[str, Any]:
        parsed = self._parsed_problem_from_graph_state(state)
        route = self._route_problem(state["raw_problem"], parsed)
        payload = self._route_to_dict(route)
        active_tools = self._active_tool_names_for_policy(route, parsed)
        solve_state = self._merge_solve_state(
            state.get("solve_state", {}),
            current_phase="route",
            capabilities=route.capabilities,
            active_capabilities=route.capabilities,
            loaded_tools=active_tools,
            active_tools=active_tools,
            required_evidence=route.required_evidence,
            remaining_budget=dict(route.budgets),
        )
        solve_state, observation = self._commit_observation(
            solve_state,
            request_id=f"route_{state.get('idx', 0)}",
            source={"type": "router", "name": "route_problem"},
            status="success",
            result={
                "subject": route.subject,
                "subfield": route.subfield,
                "difficulty": route.difficulty,
                "active_tools": active_tools,
                "required_evidence": route.required_evidence,
                "budgets": dict(route.budgets),
            },
            result_type="route_plan",
            verified=True,
            phase="route",
        )
        return {
            "solve_state": solve_state,
            "route": payload,
            "routes": [payload],
            "active_tools": active_tools,
            "capabilities": route.capabilities,
            "required_evidence": route.required_evidence,
            "loaded_tools": active_tools,
            "budgets": dict(route.budgets),
            "latest_observations": [observation],
            "trace": [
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
                },
                {"step": "route_agent", "content": payload},
            ],
        }

    def _graph_rule_context(self, state: MathGraphState) -> Dict[str, Any]:
        parsed = self._parsed_problem_from_graph_state(state)
        route = self._route_from_graph_state(state)
        rule_context = self._retrieve_rules(parsed, route)
        payload = asdict(rule_context)
        solve_state = self._merge_solve_state(
            state.get("solve_state", {}),
            current_phase="rule_context",
        )
        return {
            "solve_state": solve_state,
            "rule_context": payload,
            "rules": [payload],
            "trace": [{"step": "rule_agent", "content": payload}],
        }

    def _graph_rule_solve(self, state: MathGraphState) -> Dict[str, Any]:
        route = self._route_from_graph_state(state)
        if not self.config.enable_rules:
            return {
                "solve_state": self._merge_solve_state(
                    state.get("solve_state", {}),
                    current_phase="rule_solve",
                ),
                "trace": [
                    {
                        "step": "rule_solver_skip",
                        "content": {"reason": "rules_disabled", "route_subfield": route.subfield},
                    }
                ]
            }

        return {
            "solve_state": self._merge_solve_state(
                state.get("solve_state", {}),
                current_phase="rule_solve",
            ),
            "trace": [
                {
                    "step": "rule_solver_skip",
                    "content": {
                        "reason": "direct_rule_bypass_disabled",
                        "route_subfield": route.subfield,
                        "rule_priority": route.rule_priority,
                        "message": "Deterministic rules are exposed as math tools for the policy agent instead of finalizing here.",
                    },
                }
            ]
        }

    def _graph_after_rule(self, state: MathGraphState) -> str:
        return "policy_generate"

    def _graph_policy_generate(self, state: MathGraphState) -> Dict[str, Any]:
        parsed = self._parsed_problem_from_graph_state(state)
        route = self._route_from_graph_state(state)
        rule_context = self._rule_context_from_graph_state(state)
        round_id = int(state.get("round_id", 0))
        active_tools = list(state.get("active_tools", [])) or self._active_tool_names_for_policy(route, parsed)
        solve_state = self._merge_solve_state(
            state.get("solve_state", {}),
            current_phase="reasoning",
            loaded_tools=active_tools,
            capabilities=route.capabilities,
            required_evidence=route.required_evidence,
            remaining_budget=dict(route.budgets),
        )
        solve_state["used_reasoning_rounds"] = int(solve_state.get("used_reasoning_rounds", 0)) + 1
        solve_state = self._refresh_remaining_budget(solve_state)
        candidates, generation_trace = self._generate_candidates(
            state["raw_problem"],
            state.get("idx", 0),
            route,
            rule_context,
            parsed,
            round_id,
        )
        solve_state, observation = self._commit_observation(
            solve_state,
            request_id=f"policy_{round_id}",
            source={"type": "policy", "name": "policy_generate"},
            status="success",
            result={
                "round": round_id,
                "candidate_count": len(candidates),
                "active_tools": active_tools,
                "required_evidence": route.required_evidence,
            },
            result_type="policy_candidates",
            verified=False,
            phase="reasoning",
        )
        return {
            "policy_artifact": {
                "round": round_id,
                "candidate_count": len(candidates),
                "route_subject": route.subject,
                "route_subfield": route.subfield,
                "part_count": route.part_count,
                "is_multi_part": route.is_multi_part,
                "active_tools": active_tools,
                "budgets": dict(route.budgets),
                "reasoning_preview": self._preview(candidates[0]["raw_response"], limit=400) if candidates else "",
            },
            "solve_state": solve_state,
            "active_tools": active_tools,
            "budgets": dict(route.budgets),
            "latest_observations": [observation],
            "policy_candidates": candidates,
            "attempts": candidates,
            "compiled_candidates": candidates,
            "trace": generation_trace,
        }

    def _graph_score_candidates(self, state: MathGraphState) -> Dict[str, Any]:
        route = self._route_from_graph_state(state)
        candidates = list(state.get("compiled_candidates", []))
        if not candidates:
            error = {
                "round": int(state.get("round_id", 0)),
                "type": "empty_generation",
                "message": "No candidates generated.",
            }
            return {
                "errors": [error],
                "trace": [{"step": "verification_failed", "content": error}],
            }

        scored_candidates, scoring_trace = self._score_candidates(
            state["raw_problem"],
            candidates,
            state.get("idx", 0),
            route,
        )
        candidate_pool = list(state.get("candidate_pool", [])) + scored_candidates
        selected, best_observed = self._select_candidate_from_pool(candidate_pool, scoring_trace, route)
        selected_policy = selected.get("policy_artifact") if isinstance(selected, dict) else {}
        if not isinstance(selected_policy, dict):
            selected_policy = {}
        best_policy = best_observed.get("policy_artifact") if isinstance(best_observed, dict) else {}
        if not isinstance(best_policy, dict):
            best_policy = {}

        selected_plan = selected_policy.get("plan") if isinstance(selected_policy.get("plan"), list) else []
        best_plan = best_policy.get("plan") if isinstance(best_policy.get("plan"), list) else []
        selected_reroute = selected_policy.get("reroute_request") if isinstance(selected_policy.get("reroute_request"), dict) else {}
        best_reroute = best_policy.get("reroute_request") if isinstance(best_policy.get("reroute_request"), dict) else {}

        policy_action = str(selected_policy.get("action") or best_policy.get("action") or "stop").strip().lower()
        policy_plan = list(selected_plan) if selected_plan else list(best_plan)
        policy_candidate_answer = str((selected_policy.get("candidate_answer") if selected_policy else None) or (selected.get("answer", "") if isinstance(selected, dict) else "") or "").strip()
        policy_reroute_request = selected_reroute or best_reroute
        policy_decision_summary = str(selected_policy.get("decision_summary") or best_policy.get("decision_summary") or "").strip()
        policy_current_step = self._safe_int(selected_policy.get("current_step"), self._safe_int(best_policy.get("current_step"), 0))
        accepted = [candidate for candidate in scored_candidates if self._candidate_is_acceptable(candidate, route)]
        repair_hint = ""
        errors: List[Dict[str, Any]] = []
        if not accepted:
            repair_hint = self._latest_repair_hint(scoring_trace)
            errors.append(
                {
                    "round": int(state.get("round_id", 0)),
                    "type": "verification_failed",
                    "message": "No candidate passed verifier threshold.",
                    "repair_hint": repair_hint,
                }
            )
            scoring_trace.append({"step": "verification_failed", "content": errors[-1]})

        deterministic_verifications = [
            event
            for event in scoring_trace
            if str(event.get("step", "")).startswith("verifier_deterministic_")
        ]
        llm_fallback_verifications = [
            event
            for event in scoring_trace
            if str(event.get("step", "")).startswith("verifier_call_")
            and event.get("content", {}).get("verification_mode") == "llm_fallback"
        ]
        verification_report = {
            "passed": bool(accepted),
            "accepted_count": len(accepted),
            "candidate_count": len(scored_candidates),
            "best_observed_candidate_id": best_observed.get("candidate_id") if best_observed else None,
            "selected_candidate_id": selected.get("candidate_id") if selected else None,
            "verification_policy": "deterministic_first",
            "deterministic_verification_count": len(deterministic_verifications),
            "llm_fallback_verification_count": len(llm_fallback_verifications),
            "llm_fallback_used": bool(llm_fallback_verifications),
            "verifier_profile": route.verifier_profile,
        }
        verified_facts = []
        if selected:
            verified_facts.append(f"selected_answer={selected.get('answer', '')}")
        if best_observed and best_observed is not selected:
            verified_facts.append(f"best_observed_answer={best_observed.get('answer', '')}")

        solve_state = self._merge_solve_state(
            state.get("solve_state", {}),
            current_phase="verification",
            verification_status="passed" if accepted else "failed",
            remaining_budget=dict(route.budgets),
        )

        claim_entries: List[Dict[str, Any]] = []
        verified_claim_entries: List[Dict[str, Any]] = []
        failed_claim_entries: List[Dict[str, Any]] = []
        selected_is_accepted = bool(selected) and any(candidate.get("candidate_id") == selected.get("candidate_id") for candidate in accepted)
        for candidate in scored_candidates:
            content = candidate.get("content", {})
            if not isinstance(content, dict):
                continue
            tool_feedback = candidate.get("tool_feedback", [])
            candidate_obs_ids: List[str] = []
            for fb_index, fb in enumerate(tool_feedback if isinstance(tool_feedback, list) else [], start=1):
                if not isinstance(fb, dict):
                    continue
                status = str(fb.get("status") or "failed").strip().lower()
                observation_source = {
                    "type": "tool",
                    "name": fb.get("tool_name", ""),
                }
                solve_state, obs = self._commit_observation(
                    solve_state,
                    request_id=str(fb.get("request_id") or fb.get("id") or f"tool_{candidate.get('candidate_id', 0)}_{fb_index}"),
                    source=observation_source,
                    status=status,
                    result=fb.get("result"),
                    result_type=str(fb.get("result_type") or ""),
                    verified=status == "success",
                    error=str(fb.get("message") or fb.get("error") or ""),
                    phase="verification",
                )
                candidate_obs_ids.append(str(obs.get("observation_id") or ""))

            successful_obs_ids = [obs_id for obs_id in candidate_obs_ids if obs_id]
            claim_list = content.get("derived_conclusions", []) if isinstance(content.get("derived_conclusions"), list) else []
            for claim_index, claim in enumerate(claim_list, start=1):
                if not isinstance(claim, dict):
                    continue
                claim_type = self._normalize_claim_type(claim.get("claim_type")) or "logical"
                role = "computed" if claim_type in CLAIM_TYPES_REQUIRING_EVIDENCE else "inferred"
                claim_id = str(claim.get("claim_id") or f"claim_{candidate.get('candidate_id', 0):03d}_{claim_index:03d}")
                depends_on = []
                if role == "inferred":
                    depends_on = [
                        item.get("claim_id")
                        for item in verified_claim_entries
                        if isinstance(item, dict) and item.get("claim_id")
                    ]
                evidence_refs = [str(ref).strip() for ref in claim.get("evidence_refs", []) if str(ref).strip()] if isinstance(claim.get("evidence_refs"), list) else []
                if role == "computed" and not evidence_refs:
                    evidence_refs = successful_obs_ids
                claim_status = "verified" if selected_is_accepted and candidate.get("candidate_id") == selected.get("candidate_id") else "failed"
                solve_state, claim_record = self._commit_claim(
                    solve_state,
                    part_id=self._safe_int(claim.get("part_id"), claim_index),
                    content=str(claim.get("conclusion") or ""),
                    role=role,
                    claim_type=claim_type,
                    evidence_refs=evidence_refs,
                    depends_on=depends_on,
                    status=claim_status if selected_is_accepted else ("failed" if candidate.get("passed_threshold", False) else "unresolved"),
                    verification_kind=claim_type,
                    claim_id=claim_id,
                )
                claim_record["source_candidate_id"] = candidate.get("candidate_id", 0)
                claim_record["round"] = candidate.get("round", 0)
                claim_entries.append(claim_record)
                if claim_record.get("status") == "verified":
                    verified_claim_entries.append(claim_record)
                else:
                    failed_claim_entries.append(claim_record)

        if selected_is_accepted and selected:
            verified_facts.append(f"selected_claims={len(verified_claim_entries)}")

        verified_solution = selected if selected_is_accepted else (accepted[0] if accepted else {})

        return {
            "solve_state": solve_state,
            "scored_candidates": scored_candidates,
            "candidate_pool": scored_candidates,
            "selected_candidate": selected or {},
            "best_observed_candidate": best_observed or {},
            "verified_solution": verified_solution,
            "verification_report": verification_report,
            "verified_facts": verified_facts,
            "claims": claim_entries,
            "verified_claims": verified_claim_entries,
            "failed_claims": failed_claim_entries,
            "latest_observations": [
                {
                    "step": "score_candidates",
                    "content": {
                        "candidate_count": len(scored_candidates),
                        "accepted_count": len(accepted),
                        "selected_candidate_id": selected.get("candidate_id") if selected else None,
                        "best_observed_candidate_id": best_observed.get("candidate_id") if best_observed else None,
                    },
                }
            ],
            "policy_action": policy_action,
            "policy_plan": policy_plan,
            "policy_current_step": policy_current_step,
            "policy_decision_summary": policy_decision_summary,
            "policy_candidate_answer": policy_candidate_answer,
            "policy_reroute_request": policy_reroute_request,
            "repair_hint": repair_hint,
            "errors": errors,
            "trace": scoring_trace,
        }

    def _graph_action_router(self, state: MathGraphState) -> Dict[str, Any]:
        action = str(state.get("policy_action") or "").strip().lower()
        round_id = int(state.get("round_id", 0))
        active_tools = list(state.get("active_tools", []))
        budgets = dict(state.get("budgets", {}) or {})
        reroute_request = state.get("policy_reroute_request") or {}
        if not isinstance(reroute_request, dict):
            reroute_request = {}
        repair_hint = str(
            reroute_request.get("reason")
            or reroute_request.get("capability")
            or state.get("policy_decision_summary")
            or state.get("repair_hint")
            or ""
        ).strip()
        payload = {
            "action": action or "stop",
            "decision_summary": str(state.get("policy_decision_summary") or "").strip(),
            "plan": list(state.get("policy_plan", [])),
            "current_step": self._safe_int(state.get("policy_current_step"), 0),
            "policy_action": action or "stop",
            "policy_candidate_answer": str(state.get("policy_candidate_answer") or "").strip(),
            "policy_reroute_request": reroute_request,
            "repair_hint": repair_hint,
            "active_tools": active_tools,
            "budgets": budgets,
            "verification_report": state.get("verification_report", {}),
        }
        if action == "call_tools" and round_id + 1 < max(1, self.config.max_rounds):
            payload["round_id"] = round_id + 1
        solve_state = self._merge_solve_state(
            state.get("solve_state", {}),
            current_phase="action_router",
            loaded_tools=active_tools,
            active_tools=active_tools,
            remaining_budget=budgets,
        )
        return {
            "solve_state": solve_state,
            **payload,
            "latest_observations": [
                {
                    "step": "action_router",
                    "content": {
                        "action": payload["action"],
                        "current_step": payload["current_step"],
                        "repair_hint": repair_hint,
                    },
                }
            ],
            "trace": [
                {
                    "step": "action_router",
                    "content": payload,
                }
            ],
        }

    def _graph_after_action(self, state: MathGraphState) -> str:
        action = str(state.get("policy_action") or "").strip().lower()
        remaining = dict(state.get("solve_state", {}).get("remaining_budget", {}) or {})
        quick_mode = not self.config.enable_dynamic_tools and not self.config.enable_verifier
        if action == "request_reroute":
            if quick_mode:
                return "finalize"
            if int(remaining.get("reroutes", 0)) > 0:
                return "route_adjust"
            return "protocol_repair" if int(remaining.get("reasoning_rounds", 0)) > 0 else "finalize"
        if action == "call_tools":
            if quick_mode:
                return "finalize"
            if int(state.get("round_id", 0)) + 1 < max(1, self.config.max_rounds):
                return "policy_generate"
            return "finalize"
        if action == "submit_answer":
            verification_report = state.get("verification_report", {}) or {}
            if not bool(verification_report.get("passed", False)):
                if quick_mode:
                    return "finalize"
                if int(remaining.get("reasoning_rounds", 0)) > 0:
                    return "policy_generate"
                if int(remaining.get("reroutes", 0)) > 0:
                    return "route_adjust"
                return "protocol_repair"
            return "finalize"
        return "finalize" if quick_mode else "protocol_repair"

    def _graph_protocol_repair(self, state: MathGraphState) -> Dict[str, Any]:
        repair_hint = str(state.get("repair_hint") or state.get("policy_decision_summary") or "").strip()
        solve_state = self._merge_solve_state(
            state.get("solve_state", {}),
            current_phase="protocol_repair",
        )
        solve_state["used_reasoning_rounds"] = int(solve_state.get("used_reasoning_rounds", 0)) + 1
        solve_state = self._refresh_remaining_budget(solve_state)
        solve_state, observation = self._commit_observation(
            solve_state,
            request_id=f"repair_{state.get('round_id', 0)}",
            source={"type": "controller", "name": "protocol_repair"},
            status="success",
            result={"repair_hint": repair_hint},
            result_type="repair_plan",
            verified=False,
            phase="protocol_repair",
        )
        return {
            "solve_state": solve_state,
            "repair_hint": repair_hint,
            "latest_observations": [observation],
            "trace": [
                {
                    "step": "protocol_repair",
                    "content": {
                        "repair_hint": repair_hint,
                        "policy_action": state.get("policy_action", ""),
                    },
                }
            ],
        }

    def _graph_route_adjust(self, state: MathGraphState) -> Dict[str, Any]:
        route = self._route_from_graph_state(state)
        repair_hint = str(state.get("repair_hint", ""))
        adjusted_route = self._adjust_route(route, repair_hint)
        payload = self._route_to_dict(adjusted_route)
        parsed = self._parsed_problem_from_graph_state(state)
        active_tools = self._active_tool_names_for_policy(adjusted_route, parsed)
        solve_state = self._merge_solve_state(
            state.get("solve_state", {}),
            current_phase="route",
            capabilities=adjusted_route.capabilities,
            active_capabilities=adjusted_route.capabilities,
            loaded_tools=active_tools,
            active_tools=active_tools,
            required_evidence=adjusted_route.required_evidence,
            remaining_budget=dict(adjusted_route.budgets),
        )
        solve_state["used_reroutes"] = int(solve_state.get("used_reroutes", 0)) + 1
        solve_state = self._refresh_remaining_budget(solve_state)
        solve_state, observation = self._commit_observation(
            solve_state,
            request_id=f"reroute_{state.get('round_id', 0)}",
            source={"type": "controller", "name": "route_adjust"},
            status="success",
            result={
                "repair_hint": repair_hint,
                "active_tools": active_tools,
                "required_evidence": adjusted_route.required_evidence,
                "budgets": dict(adjusted_route.budgets),
            },
            result_type="route_plan",
            verified=True,
            phase="route",
        )
        return {
            "solve_state": solve_state,
            "route": payload,
            "routes": [payload],
            "active_tools": active_tools,
            "capabilities": adjusted_route.capabilities,
            "required_evidence": adjusted_route.required_evidence,
            "loaded_tools": active_tools,
            "budgets": dict(adjusted_route.budgets),
            "latest_observations": [observation],
            "round_id": int(state.get("round_id", 0)) + 1,
            "trace": [
                {
                    "step": "route_adjust",
                    "content": {
                        "round": int(state.get("round_id", 0)) + 1,
                        "repair_hint": repair_hint,
                        "route": payload,
                    },
                }
            ],
        }

    def _graph_finalize(self, state: MathGraphState) -> Dict[str, Any]:
        math_state = self._math_state_from_graph_state(state)
        route = self._route_from_graph_state(state)
        verified_claims = list(state.get("verified_claims", []) or [])
        if verified_claims:
            compiler_artifact, compiler_event = answer_compiler.compile(
                problem=math_state.solve_state.get("problem_spec", {}) if isinstance(math_state.solve_state, dict) else {},
                claims=verified_claims,
                route=route,
                parsed=state.get("parsed"),
            )
            final_answer = str(compiler_artifact.get("answer", "") or "")
            structured_result = {
                "final_answer": final_answer,
                "answer": final_answer,
                "source": "verified_claims",
                "claims_count": len(verified_claims),
                "compiler_artifact": compiler_artifact,
                "policy_status": "verified",
                "policy_method": "verified_claims",
                "policy_confidence": 1.0,
                "metadata": {
                    "finalization_source": "verified_claims",
                    "claims_count": len(verified_claims),
                },
            }
        else:
            rule_result = state.get("rule_result") or {}
            if isinstance(rule_result, dict) and rule_result:
                final_answer = str(state.get("final_response") or rule_result.get("final_answer", "") or "")
                structured_result = dict(rule_result)
            else:
                selected = state.get("selected_candidate") or {}
                if not selected:
                    selected = state.get("best_observed_candidate") or {}
                if selected:
                    final_answer = str(selected.get("answer", ""))
                    structured_result = self._structured_from_candidate(selected, route).to_dict()
                    if not selected.get("passed_threshold", False):
                        structured_result["solution_summary"] = "Verifier 未接受任何候选，返回结构检查通过的最佳候选。"
                        structured_result["learning_hint"] = "该答案未经 verifier 接受，应在评测中保留未验证标记。"
                        structured_result.setdefault("metadata", {})["unverified_fallback"] = True
                else:
                    final_answer = ""
                    structured_result = StructuredResult.llm(
                        "",
                        subject=route.subject,
                        subfield=route.subfield,
                        confidence=0.0,
                        summary="未获得可验证候选时返回兜底答案。",
                        hint="优先检查路由、协议编排和最终答案结构检查是否失败。",
                        metadata={"state_summary": self._state_summary(math_state)},
                    ).to_dict()

        final_answer = self._clean_answer(final_answer)
        if not final_answer:
            final_answer = "UNKNOWN"
        structured_result["final_answer"] = final_answer
        verification_report = dict(state.get("verification_report", {}) or {})
        verification_report.update(
            {
                "finalized": True,
                "final_answer": final_answer,
                "has_verified_solution": bool(state.get("verified_solution") or verified_claims),
            }
        )
        solve_state = self._merge_solve_state(
            state.get("solve_state", {}),
            remaining_budget=dict(state.get("budgets", {}) or {}),
        )
        finalize_event = {
            "step": "finalize",
            "content": {
                "final_response": final_answer,
                "structured_result": structured_result,
                "state_summary": self._state_summary(math_state),
            },
        }
        return {
            "solve_state": solve_state,
            "final_response": final_answer,
            "structured_result": structured_result,
            "verification_report": verification_report,
            "latest_observations": [
                {
                    "step": "finalize",
                    "content": {
                        "final_response": final_answer,
                    },
                }
            ],
            "trace": [finalize_event],
        }

    @staticmethod
    def _math_state_from_graph_state(state: MathGraphState) -> MathState:
        routes = state.get("routes", [])
        rules = state.get("rules", [])
        attempts = state.get("attempts", [])
        candidate_pool = state.get("candidate_pool", [])
        errors = state.get("errors", [])
        best_observed_candidate = state.get("best_observed_candidate") or None
        verified_solution = state.get("verified_solution") or None
        return MathState(
            raw_problem=str(state.get("raw_problem", "")),
            parsed=dict(state.get("parsed", {}) or {}),
            routes=list(routes),
            rules=list(rules),
            active_tools=list(state.get("active_tools", [])),
            capabilities=list(state.get("capabilities", [])),
            loaded_tools=list(state.get("loaded_tools", [])),
            required_evidence=list(state.get("required_evidence", [])),
            verified_facts=list(state.get("verified_facts", [])),
            claims=list(state.get("claims", [])),
            verified_claims=list(state.get("verified_claims", [])),
            failed_claims=list(state.get("failed_claims", [])),
            latest_observations=list(state.get("latest_observations", [])),
            attempts=list(attempts),
            candidate_pool=list(candidate_pool),
            best_observed_candidate=best_observed_candidate,
            verified_solution=verified_solution,
            verification_report=dict(state.get("verification_report", {}) or {}),
            budgets=dict(state.get("budgets", {}) or {}),
            solve_state=dict(state.get("solve_state", {}) or {}),
            policy_action=str(state.get("policy_action") or ""),
            policy_plan=list(state.get("policy_plan", [])),
            policy_current_step=ReasoningAgent._safe_int(state.get("policy_current_step"), 0),
            policy_decision_summary=str(state.get("policy_decision_summary") or ""),
            tool_feedback=list(state.get("tool_feedback", [])),
            errors=list(errors),
            history=list(state.get("trace", [])),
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

    def _route_from_graph_state(self, state: MathGraphState) -> RouteDecision:
        return self._route_from_dict(state.get("route", {}))

    def _parsed_problem_from_graph_state(self, state: MathGraphState) -> ParsedProblem:
        data = state.get("parsed", {}) or {}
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

    def _rule_context_from_graph_state(self, state: MathGraphState) -> RuleContext:
        data = state.get("rule_context", {}) or {}
        return RuleContext(
            applicable_rules=list(data.get("applicable_rules", [])),
            forbidden_steps=list(data.get("forbidden_steps", [])),
        )

    def _extract_problem(self, problem: str, idx: int) -> ParsedProblem:
        fallback = self._heuristic_extract_problem(problem)
        try:
            response = self.extract_agent(
                f"题目：\n{problem}\n\n请只输出结构化 JSON。",
                temperature=0.0,
                max_tokens=768,
                response_format={"type": "json_object"},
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
                            "repair_hint": "重新调用 answer_compiler，生成完整 ANSWER 协议块。",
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
            policy_artifact, policy_events = self._obtain_tool_augmented_policy_artifact(
                problem,
                idx,
                sample_id,
                route,
                rule_context,
                parsed,
                round_id,
            )
            compiler_artifact, compiler_event = self._compile_answer(problem, policy_artifact, idx, sample_id, route, parsed, round_id)
            raw_answer = str(compiler_artifact.get("raw_protocol", "") or "")
            answer = str(compiler_artifact.get("answer", "") or "")
            raw_policy_answer = policy_artifact.get("notes", "") if isinstance(policy_artifact, dict) else ""
            precheck_valid = not self._needs_answer_repair(answer)
            candidates.append(
                {
                    "round": round_id,
                    "candidate_id": sample_id,
                    "source": "answer_compiler",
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
            trace.extend(policy_events)
            trace.append(compiler_event)
            trace.append(
                {
                    "step": f"compiled_answer_{round_id}_{sample_id}",
                    "content": {
                        "round": round_id,
                        "candidate_id": sample_id,
                        "raw_answer": raw_answer,
                        "answer": answer,
                        "compiled_artifact": compiler_artifact,
                        "precheck_valid": precheck_valid,
                        "route_subject": route.subject if route else "general",
                        "route_subfield": route.subfield if route else "general",
                        "answer_format": route.answer_format if route else "auto",
                    },
                }
            )
        return candidates, trace

    def _obtain_tool_augmented_policy_artifact(
        self,
        problem: str,
        idx: int,
        sample_id: int,
        route: RouteDecision | None = None,
        rule_context: RuleContext | None = None,
        parsed: ParsedProblem | None = None,
        round_id: int = 0,
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        tool_feedback: List[Dict[str, Any]] = []
        events: List[Dict[str, Any]] = []
        policy_artifact, policy_event = self._obtain_policy_artifact(
            problem,
            idx,
            sample_id,
            route,
            rule_context,
            parsed,
            round_id,
            tool_feedback=tool_feedback,
        )
        events.append(policy_event)
        if not self.config.enable_dynamic_tools:
            return policy_artifact, events

        active_tools = self._active_tool_names_for_policy(route, parsed)
        seen_request_ids: set[str] = set()
        evidence_gate = self._evidence_gate(route, tool_feedback, policy_artifact=policy_artifact)
        for tool_round in range(max(0, self.config.max_tool_rounds)):
            action = str(policy_artifact.get("action") or "").strip().lower()
            if action == "submit_answer" and evidence_gate["blocked"]:
                gate_feedback = {
                    "request_id": f"evidence_gate_{round_id}_{sample_id}_{tool_round}",
                    "tool_name": "evidence_gate",
                    "status": "failed",
                    "result": None,
                    "result_type": "gate",
                    "evidence": "",
                    "retryable": True,
                    "error_type": "missing_required_evidence",
                    "message": f"missing required evidence: {', '.join(evidence_gate['missing'])}",
                    "cached": False,
                    "cache_key": "",
                }
                tool_feedback.append(gate_feedback)
                events.append(
                    {
                        "step": f"evidence_gate_{round_id}_{sample_id}_{tool_round}",
                        "content": {
                            "round": round_id,
                            "candidate_id": sample_id,
                            "tool_round": tool_round,
                            "action": action,
                            "required_evidence": evidence_gate["required"],
                            "satisfied": evidence_gate["satisfied"],
                            "missing": evidence_gate["missing"],
                        },
                    }
                )
                if tool_round + 1 < max(0, self.config.max_tool_rounds):
                    policy_artifact, policy_event = self._obtain_policy_artifact(
                        problem,
                        idx,
                        sample_id,
                        route,
                        rule_context,
                        parsed,
                        round_id,
                        tool_feedback=tool_feedback,
                    )
                    events.append(policy_event)
                    evidence_gate = self._evidence_gate(route, tool_feedback, policy_artifact=policy_artifact)
                    continue
                policy_artifact["action"] = "request_reroute"
                policy_artifact["reroute_requested"] = True
                action = "request_reroute"
            if action in {"submit_answer", "request_reroute", "stop"}:
                policy_artifact["tool_feedback"] = tool_feedback
                policy_artifact["active_tools"] = active_tools
                if action == "request_reroute":
                    policy_artifact["reroute_requested"] = True
                events.append(
                    {
                        "step": f"policy_action_short_circuit_{round_id}_{sample_id}_{tool_round}",
                        "content": {
                            "round": round_id,
                            "candidate_id": sample_id,
                            "tool_round": tool_round,
                            "action": action,
                            "decision_summary": policy_artifact.get("decision_summary", ""),
                        },
                    }
                )
                break
            requests = policy_artifact.get("tool_requests", [])
            if not isinstance(requests, list) or not requests:
                break
            pending = [
                request
                for request in requests
                if isinstance(request, dict) and str(request.get("id") or request.get("request_id") or request.get("tool_name")) not in seen_request_ids
            ]
            if not pending:
                break
            for request in pending:
                seen_request_ids.add(str(request.get("id") or request.get("request_id") or request.get("tool_name")))
            results = self.tool_dispatcher.execute_many(
                pending,
                max_calls=self.config.max_tool_calls_per_round,
                active_tools=active_tools,
            )
            tool_feedback.extend(results)
            events.append(
                {
                    "step": f"math_tool_dispatch_{round_id}_{sample_id}_{tool_round}",
                    "content": {
                        "round": round_id,
                        "candidate_id": sample_id,
                        "tool_round": tool_round,
                        "active_tools": active_tools,
                        "requests": pending,
                        "results": results,
                    },
                }
            )
            policy_artifact, policy_event = self._obtain_policy_artifact(
                problem,
                idx,
                sample_id,
                route,
                rule_context,
                parsed,
                round_id,
                tool_feedback=tool_feedback,
            )
            events.append(policy_event)

        policy_artifact["tool_feedback"] = tool_feedback
        policy_artifact["active_tools"] = active_tools
        return policy_artifact, events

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
        json_schema_hint = (
            '{\n'
            '  "status": "complete" | "partial" | "blocked",\n'
            '  "method": "string",\n'
            '  "confidence": 0.0,\n'
            '  "derived_conclusions": [\n'
            '    {\n'
            '      "part_id": 1,\n'
            '      "status": "complete" | "partial" | "unknown",\n'
            '      "claim_type": "numeric" | "symbolic" | "equation_solution" | "matrix_computation" | "calculus_computation" | "logical",\n'
            '      "conclusion": "string",\n'
            '      "evidence": "string"\n'
            '    }\n'
            '  ],\n'
            '  "open_questions": ["string"],\n'
            '  "notes": "string"\n'
            '}'
        )
        return (
            f"题目：\n{problem}\n\n"
            f"{route_summary}"
            f"当前轮次：{round_id}，候选编号：{sample_id}\n"
            "请直接输出 policy JSON，对每一问写出你已经明确推出的最终结论。\n"
            "不要输出 Thinking Process、任务分析、计划、检查、元解释、草稿、FINAL_ANSWER 或 [[ANSWER_BEGIN]] 协议块。\n"
            "不要输出 JSON 以外的任何字符。\n"
            "如果某一问无法明确推出，status 写 unknown，conclusion 写 UNKNOWN。\n"
            "能直接由逻辑推出的结论标注 claim_type 为 logical；涉及数值、符号、方程、矩阵或微积分计算的结论标注对应 claim_type。\n"
            "如果本题列出了必需证据而你还没有得到这些证据，不能直接 submit_answer，必须先 call_tools。\n"
            f"JSON 结构：\n{json_schema_hint}\n"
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
            "下面是原始输出的尾部，请只把其中已经明确出现的数学结论整理成合法 JSON。\n"
            "不要重新解题，不要补充原文没有的信息，不要输出解释性文字或推导。\n"
            "如果原文已经标注了 claim_type，就保留；如果没有标注，请根据原文结论类型补上。\n"
            "只输出 JSON 对象。\n\n"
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
            "Dynamic math tools available for this problem:\n"
            f"{json.dumps(tool_manual, ensure_ascii=False, indent=2)}\n\n"
            "Optional tool request field:\n"
            '{\n'
            '  "tool_requests": [\n'
            '    {\n'
            '      "id": "t1",\n'
            '      "tool_name": "limit_expr",\n'
            '      "arguments": {"expression": "sin(x)/x", "variable": "x", "point": 0},\n'
            '      "purpose": "verify exact calculation"\n'
            '    }\n'
            '  ]\n'
            '}\n\n'
            "Previous tool feedback. Trust these local execution results; do not invent tool results:\n"
            f"{json.dumps(tool_feedback or [], ensure_ascii=False, indent=2)}\n\n"
            "Tool feedback fields are standardized: status, result_type, evidence, retryable, error_type, message, cached.\n"
            "If exact calculation is needed, return tool_requests and leave uncertain conclusions as UNKNOWN.\n"
            "If tool feedback is already present, use it as evidence and produce final derived_conclusions.\n"
            "If required evidence is not yet satisfied, keep action at call_tools and request the missing evidence first.\n"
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
        if self.config.enable_dynamic_tools:
            prompt = self._augment_policy_prompt_with_tools(prompt, route, parsed, tool_feedback)
        try:
            response = self.policy_agent(
                prompt,
                temperature=self.config.policy_temperature,
                max_tokens=self._policy_max_tokens_for_route(route),
                response_format={"type": "json_object"},
            )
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
                "step": f"policy_agent_{round_id}_{sample_id}",
                "content": {
                    "idx": idx,
                    "round": round_id,
                    "candidate_id": sample_id,
                    "route_subject": route.subject if route else "general",
                    "route_subfield": route.subfield if route else "general",
                    "answer_format": route.answer_format if route else "auto",
                    "policy_artifact": policy_artifact,
                    "response_preview": "",
                    "repair_preview": "",
                    "repair_used": False,
                    "repair_reason": "request_failed",
                    "repair_artifact": None,
                },
            }
            return policy_artifact, event
        policy_artifact = self._parse_policy_artifact(response, route, parsed)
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
        needs_repair = (
            action not in {"stop", "request_reroute"}
            and ((not policy_artifact.get("parse_ok", False)) or not meaningful_conclusions)
            and not has_tool_requests
        )
        if quick_mode:
            needs_repair = False
        if needs_repair:
            repair_prompt = self._build_policy_repair_prompt(problem, route, rule_context, parsed, round_id, sample_id, response)
            try:
                repair_response = self.policy_repair_agent(
                    repair_prompt,
                    temperature=0.0,
                    max_tokens=max(2048, self.config.extractor_max_tokens),
                    response_format={"type": "json_object"},
                )
            except Exception as exc:
                repair_response = ""
                policy_artifact["repair_attempted"] = True
                policy_artifact["repair_used"] = False
                policy_artifact["repair_parse_ok"] = False
                policy_artifact["repair_error"] = f"{type(exc).__name__}: {exc}"
                repair_artifact = None
                event = {
                    "step": f"policy_agent_{round_id}_{sample_id}",
                    "content": {
                        "idx": idx,
                        "round": round_id,
                        "candidate_id": sample_id,
                        "route_subject": route.subject if route else "general",
                        "route_subfield": route.subfield if route else "general",
                        "answer_format": route.answer_format if route else "auto",
                        "policy_artifact": policy_artifact,
                        "response_preview": self._preview(response),
                        "repair_preview": "",
                        "repair_used": False,
                        "repair_reason": "repair_request_failed",
                        "repair_artifact": repair_artifact,
                    },
                }
                return policy_artifact, event
            repair_artifact = self._parse_policy_artifact(repair_response, route, parsed)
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
            "step": f"policy_agent_{round_id}_{sample_id}",
            "content": {
                "idx": idx,
                "round": round_id,
                "candidate_id": sample_id,
                "route_subject": route.subject if route else "general",
                "route_subfield": route.subfield if route else "general",
                "answer_format": route.answer_format if route else "auto",
                "policy_artifact": policy_artifact,
                "response_preview": self._preview(response),
                "repair_preview": self._preview(repair_response) if repair_response else "",
                "repair_used": bool(policy_artifact.get("repair_used", False)),
                "repair_reason": "parse_failed_or_empty_conclusions" if needs_repair else "",
                "repair_artifact": repair_artifact,
            },
        }
        return policy_artifact, event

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
                "route_subject": route.subject if route else "general",
                "route_subfield": route.subfield if route else "general",
                "part_count": route.part_count if route else 1,
                "is_multi_part": bool(route.is_multi_part) if route else False,
                "raw_response": response,
                "normalized_response": response,
            }

        conclusions = []
        notes = str(data.get("notes") or "").strip()
        raw_conclusions = data.get("derived_conclusions") if isinstance(data.get("derived_conclusions"), list) else []
        for index, item in enumerate(raw_conclusions, start=1):
            if not isinstance(item, dict):
                continue
            conclusion = str(item.get("conclusion") or "").strip()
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
                    "depends_on": list(item.get("depends_on", [])) if isinstance(item.get("depends_on"), list) else [],
                    "evidence_refs": list(item.get("evidence_refs", [])) if isinstance(item.get("evidence_refs"), list) else [],
                    "answer_type": str(item.get("answer_type") or "").strip(),
                    "conclusion": conclusion,
                    "evidence": evidence,
                }
            )
        conclusions = self._enrich_policy_conclusions(conclusions, route, parsed)
        tool_requests = self._normalize_tool_requests(data.get("tool_requests"))
        action = self._normalize_policy_action(data, tool_requests)

        normalized = {
            "action": action,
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
            "reroute_request": data.get("reroute_request"),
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
            "action": "submit_answer" if conclusions else "stop",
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
            "parse_ok": True,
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
        if ReasoningAgent._is_placeholder_answer(cleaned):
            return False
        if ReasoningAgent._needs_answer_repair(cleaned):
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
        event["step"] = f"answer_compiler_{round_id}_{sample_id}"
        if isinstance(event.get("content"), dict):
            event["content"].update(
                {
                    "round": round_id,
                    "candidate_id": sample_id,
                    "policy_artifact": policy_artifact,
                    "response_preview": self._preview(str(policy_artifact.get("raw_response", "")), limit=600)
                    if isinstance(policy_artifact, dict)
                    else "",
                }
            )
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
                        "repair_hint": "重新调用 answer_compiler，生成明确的 ANSWER 协议块。",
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
                verdict = self.verifier_agent(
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
                    response_format={"type": "json_object"},
                )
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
            part_text = ReasoningAgent._numbered_part_text(answer, part_id)
            if ReasoningAgent._part_allows_none_value(route, part_id, part_text):
                continue
            if (
                not any(re.search(pattern, answer) for pattern in patterns)
                or ReasoningAgent._part_is_unknown_or_empty(part_text)
                or ReasoningAgent._part_is_unknown_placeholder(part_text)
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
    def _try_rule_solve(cls, problem: str, route: RouteDecision) -> StructuredResult | None:
        return rule_solvers.solve_by_rules(problem, route.subject, route.rule_priority)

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


# ===================== PARTICIPANT DESIGN AREA END =====================


@dataclass
class DRTMathSolver:
    client: InternChatClient
    config: AgentConfig | None = None

    algorithm_name: str = "DRT-Math"
    algorithm_version: str = "1.0"

    def __post_init__(self) -> None:
        self._agent = ReasoningAgent(self.client, self.config or AgentConfig())

    def solve(self, problem: str, metadata: Dict[str, Any] | None = None) -> Dict[str, Any]:
        return self._agent.solve(problem, metadata or {})


def build_workflow(client: InternChatClient, config: AgentConfig | None = None) -> DRTMathSolver:
    return DRTMathSolver(client=client, config=config)


