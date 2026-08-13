"""单文件步骤规划器。

本模块集中拥有步骤规划的全部职责：模型提示词、九字段子问题协议、解析与校验、
计划状态模型、失败策略账本，以及 LangGraph 的 ``plan`` 节点。
规划器只描述步骤，不解题、不调用工具，也不决定工作流跳转。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
import re
from typing import Any, Dict, Iterable

from math_agent.agent_algorithms.agents.model_response import normalize_model_response


PLANNER_SYSTEM_PROMPT = """
你是数学解题系统中的步骤规划 Agent。
你的任务是根据当前题目做具体分析，把题目拆成少量自包含、可验证的子问题。

严格要求：
1. 只规划，不解题，不提前写出最终答案、闭式公式、数值或证明结论。
2. 子问题必须贴合当前题目，不能写成“寻找关键引理”一类空泛任务。
3. 每个子问题只能有一个主要目标，必须能由后续 Agent 独立求解和验证。
4. 每个子问题必须复制求解所需的题目条件；可以依赖更早子问题的已验证结论。
5. depends_on 只能引用更早的子问题 id，并形成有向无环图。
6. objective 是本子问题的唯一目标；deliverable 只描述允许产出的中间结论或对象。
7. forbidden_scope 必须明确本子问题禁止解决的后续任务，防止越权回答原题。
8. success_criteria 必须是具体、可验证的验收条件，不能只写“完成求解”。
9. 除最后一个综合子问题外，allow_final_answer 必须为 false。
10. output_format 必须明确数学对象、结论形式和验证重点。
11. 不得引入题目没有给出的参数范围、假设或额外条件。
12. 通常规划为 2 到 3 个大步骤，最多 3 个子问题；不要把同一思路拆成枚举、猜测、验证等碎步骤。
13. 只输出合法 JSON，不要 Markdown、解释或思考过程。

只输出 JSON：
{
  "subproblems": [
    {
      "id": "s1",
      "task": "自包含的具体子问题",
      "depends_on": [],
      "objective": "本子问题唯一目标",
      "deliverable": "只允许产出的中间结论/对象",
      "forbidden_scope": ["禁止解决的后续问题"],
      "success_criteria": ["验证通过的具体条件"],
      "allow_final_answer": false,
      "output_format": "该子问题应产出的数学对象和验证重点"
    }
  ]
}
id 必须严格按 s1、s2、... 连续编号。
""".strip()

SUBPROBLEM_FIELDS = (
    "id", "task", "depends_on", "objective", "deliverable",
    "forbidden_scope", "success_criteria", "allow_final_answer",
    "output_format",
)

MAX_PLANNER_MODEL_REQUESTS = 3
DEFAULT_PLANNER_MAX_STEPS = 3


@dataclass
class StrategyState:
    name: str = "planner"
    status: str = "active"
    confidence: float = 0.0
    recovery_hints: list[str] = field(default_factory=list)
    failure_conditions: list[str] = field(default_factory=list)


@dataclass
class StepState:
    """子问题协议本身，以及系统维护的纯运行态字段。"""

    id: str = ""
    task: str = ""
    standalone_task: str = ""
    depends_on: list[str] = field(default_factory=list)
    objective: str = ""
    deliverable: str = ""
    forbidden_scope: list[str] = field(default_factory=list)
    success_criteria: list[str] = field(default_factory=list)
    allow_final_answer: bool = False
    output_format: str = ""

    # 以下字段由系统维护，不允许 Planner 模型直接写入。
    plan_id: str = ""
    status: str = "pending"
    attempts: int = 0
    artifact_ids: list[str] = field(default_factory=list)
    attempt_ids: list[str] = field(default_factory=list)
    current_attempt_id: str = ""
    current_artifact_id: str = ""
    current_verified_artifact_id: str = ""
    failure_reason: str = ""


@dataclass
class Attempt:
    attempt_id: str = ""
    plan_id: str = ""
    step_id: str = ""
    method: str = ""
    model: str = ""
    status: str = "active"
    candidate_artifact_ids: list[str] = field(default_factory=list)
    verification_status: str = "pending"
    failure_reason: str = ""


@dataclass
class Artifact:
    artifact_id: str = ""
    artifact_uid: str = ""
    attempt_id: str = ""
    plan_id: str = ""
    artifact_type: str = "fact"
    content: str = ""
    source_step: str = ""
    status: str = "candidate"
    evidence_ids: list[str] = field(default_factory=list)
    depends_on_steps: list[str] = field(default_factory=list)
    plan_version: int = 0
    claims: list[Dict[str, Any]] = field(default_factory=list)
    proof_artifact: Dict[str, Any] = field(default_factory=dict)
    verification: Dict[str, Any] = field(default_factory=dict)
    lifecycle_status: str = "current"
    superseded_by: str = ""


@dataclass
class PlanState:
    version: int = 0
    plan_id: str = ""
    parent_plan_id: str = ""
    created_from: str = "initial"
    creation_reason: str = ""
    status: str = "active"
    strategy: StrategyState = field(default_factory=StrategyState)
    steps: Dict[str, StepState] = field(default_factory=dict)
    attempts: Dict[str, Attempt] = field(default_factory=dict)
    artifacts: Dict[str, Artifact] = field(default_factory=dict)
    current_step_id: str = ""
    failure_events: list[Dict[str, Any]] = field(default_factory=list)
    replan_count: int = 0


def empty_plan_state() -> dict[str, Any]:
    return {
        "version": 0,
        "plan_id": "",
        "parent_plan_id": "",
        "created_from": "initial",
        "creation_reason": "",
        "status": "pending",
        "strategy": asdict(StrategyState()),
        "steps": {},
        "attempts": {},
        "artifacts": {},
        "current_step_id": "",
        "failure_events": [],
        "replan_count": 0,
    }


def plan_state_to_dict(plan: PlanState | dict[str, Any] | None) -> dict[str, Any]:
    if plan is None:
        return empty_plan_state()
    return dict(plan) if isinstance(plan, dict) else asdict(plan)


def plan_state_from_dict(value: Any) -> PlanState:
    if isinstance(value, PlanState):
        return value
    if not isinstance(value, dict):
        return PlanState()
    raw_strategy = value.get("strategy", {})
    strategy = (
        raw_strategy
        if isinstance(raw_strategy, StrategyState)
        else StrategyState(**_known_fields(raw_strategy, StrategyState))
        if isinstance(raw_strategy, dict)
        else StrategyState()
    )
    return PlanState(
        version=_safe_int(value.get("version"), 0),
        plan_id=str(value.get("plan_id") or ""),
        parent_plan_id=str(value.get("parent_plan_id") or ""),
        created_from=str(value.get("created_from") or "initial"),
        creation_reason=str(value.get("creation_reason") or ""),
        status=str(value.get("status") or "active"),
        strategy=strategy,
        steps=_model_mapping(value.get("steps"), StepState, "id"),
        attempts=_model_mapping(value.get("attempts"), Attempt, "attempt_id"),
        artifacts=_model_mapping(value.get("artifacts"), Artifact, "artifact_id"),
        current_step_id=str(value.get("current_step_id") or ""),
        failure_events=[
            item for item in value.get("failure_events", []) if isinstance(item, dict)
        ],
        replan_count=_safe_int(value.get("replan_count"), 0),
    )


def first_subproblem_id(plan: PlanState) -> str:
    """返回规划器给出的首个子问题。"""

    return next(iter(plan.steps), "")


def subproblem_working_memory(subproblem: StepState) -> dict[str, Any]:
    """构造当前子问题的轻量运行指针；权威契约仍位于 PlanState。"""

    return {
        "current_subproblem": subproblem.task,
        "standalone_subproblem": subproblem.standalone_task or subproblem.task,
        "objective": subproblem.objective,
        "deliverable": subproblem.deliverable,
        "forbidden_scope": list(subproblem.forbidden_scope),
        "success_criteria": list(subproblem.success_criteria),
        "depends_on": list(subproblem.depends_on),
        "output_format": subproblem.output_format,
        "current_step_id": subproblem.id,
    }


class PlannerAgent:
    """调用规划模型并把九字段子问题 JSON 编译为运行时 PlanState。"""

    def __init__(self, agent: Any) -> None:
        self.agent = agent
        self.config = agent.config

    def create_plan(self, state: dict[str, Any]) -> tuple[PlanState, dict[str, Any]]:
        context = self._planner_context(state)
        extra_system_prompt = _planner_skill_prompt(context)
        prompt = (
            "请根据以下权威上下文生成紧凑步骤计划，优先使用 2 到 3 个可独立求解的大步骤。只返回规定的 JSON。\n\n"
            + json.dumps(context, ensure_ascii=False, default=str)
        )
        attempts: list[dict[str, Any]] = []
        feedback = ""
        max_attempts = max(
            1,
            min(
                MAX_PLANNER_MODEL_REQUESTS,
                _safe_int(
                    getattr(
                        self.config,
                        "planner_max_attempts",
                        MAX_PLANNER_MODEL_REQUESTS,
                    ),
                    MAX_PLANNER_MODEL_REQUESTS,
                ),
            ),
        )
        last_error = ""
        for attempt_index in range(1, max_attempts + 1):
            request = prompt
            if feedback:
                request += (
                    "\n\n上一次输出未通过协议检查。请修正后重新输出完整 JSON：\n"
                    + feedback
                )
            response = normalize_model_response(
                self.agent.client.chat(
                    messages=[
                        {
                            "role": "system",
                            "content": _join_system_prompt(
                                PLANNER_SYSTEM_PROMPT,
                                extra_system_prompt,
                            ),
                        },
                        {"role": "user", "content": request},
                    ],
                    temperature=float(getattr(self.config, "planner_temperature", 0.0)),
                    max_tokens=int(getattr(self.config, "planner_max_tokens", 4096)),
                    thinking_mode=bool(getattr(self.config, "planner_thinking_mode", False)),
                )
            )
            raw = str(getattr(response, "content", "") or "").strip()
            try:
                payload = parse_planner_payload(raw)
                plan = build_plan_state(payload, state=state, config=self.config)
                attempts.append({"attempt": attempt_index, "parse_ok": True})
                return plan, {
                    "raw_response": raw,
                    "attempts": attempts,
                    "parse_error": "",
                }
            except (TypeError, ValueError, json.JSONDecodeError) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                feedback = last_error
                attempts.append({
                    "attempt": attempt_index,
                    "parse_ok": False,
                    "error": last_error,
                })
        raise ValueError(last_error or "planner returned no valid plan")

    @staticmethod
    def _planner_context(state: dict[str, Any]) -> dict[str, Any]:
        solve_state = _solve_state(state)
        parsed = solve_state.get("parsed", {})
        parsed = parsed if isinstance(parsed, dict) else {}
        skill = solve_state.get("skill_context", {})
        skill = skill if isinstance(skill, dict) else {}
        plan = plan_state_from_dict(solve_state.get("plan_state"))
        verified_artifacts = [
            {
                "artifact_id": artifact.artifact_id,
                "source_step": artifact.source_step,
                "content": artifact.content[:3000],
            }
            for artifact in plan.artifacts.values()
            if artifact.status == "verified"
            and artifact.lifecycle_status not in {"archived", "superseded", "revoked"}
        ][-8:]
        verified_results = solve_state.get("verified", {})
        verified_results = verified_results if isinstance(verified_results, dict) else {}
        verified_steps = [
            {
                "step_id": str(item.get("step_id") or fact_id),
                "result": str(item.get("result") or item.get("content") or "")[:3000],
            }
            for fact_id, item in verified_results.items()
            if isinstance(item, dict)
        ][-8:]
        context = {
            "problem": str(state.get("problem") or solve_state.get("problem") or "")[:10000],
            "parsed": {
                key: parsed.get(key)
                for key in (
                    "subject", "subfield_candidates", "variables", "conditions",
                    "hard_constraints", "target", "answer_type",
                )
            },
            "skill_context": {
                "selected_skills": _human_skill_names(skill),
                "reference_text": str(skill.get("reference_text") or "")[:3500],
            },
        }
        if plan.steps:
            context["previous_plan"] = {
                "plan_id": plan.plan_id,
                "steps": [
                    {
                        "id": step.id,
                        "task": step.task,
                        "objective": step.objective,
                        "status": step.status,
                    }
                    for step in plan.steps.values()
                ],
            }
        if verified_artifacts:
            context["verified_artifacts"] = verified_artifacts
        if verified_steps:
            context["verified_steps"] = verified_steps
        failures = [
            item
            for item in list(
                solve_state.get("failure_ledger")
                or plan.failure_events
                or solve_state.get("failed_strategies")
                or []
            )
            if isinstance(item, dict)
        ][-8:]
        if failures:
            context["failures"] = failures
        failed_strategies = [
            item
            for item in list(solve_state.get("failed_strategy_ledger", []) or [])
            if isinstance(item, dict)
        ][-12:]
        if failed_strategies:
            context["failed_strategies"] = failed_strategies
        return context


def _planner_skill_prompt(context: dict[str, Any]) -> str:
    skill = context.get("skill_context", {})
    skill = skill if isinstance(skill, dict) else {}
    selected = [
        str(item).strip()
        for item in list(skill.get("selected_skills") or [])
        if str(item).strip()
    ][:3]
    reference_text = str(skill.get("reference_text") or "").strip()
    sections: list[str] = []
    if selected:
        sections.append("当前已选中的最相关技能卡：\n- " + "\n- ".join(selected))
    if reference_text:
        sections.append(
            "以下技能上下文可用于拆解当前题目，但你仍然只能做步骤规划，不能提前求解：\n"
            + reference_text[:3500]
        )
    return "\n\n".join(sections)


def _human_skill_names(skill: dict[str, Any]) -> list[str]:
    labels = [
        str(item).strip()
        for item in list(skill.get("selected_skill_labels") or [])
        if str(item).strip()
    ]
    if labels:
        return labels[:3]
    labels = [
        str(item).strip()
        for item in list(skill.get("selected_skills") or [])
        if str(item).strip() and "::" not in str(item)
    ]
    if labels:
        return labels[:3]
    fallback = str(skill.get("derived_skill_label") or "").strip()
    return [fallback] if fallback else []


def plan_node(agent: Any, state: dict[str, Any]) -> dict[str, Any]:
    """生成并提交一个步骤计划。"""
    from ..state import merge_solve_state

    solve_state = _solve_state(state)
    previous = plan_state_from_dict(solve_state.get("plan_state"))
    try:
        if _module_enabled(solve_state, "planning"):
            plan, diagnostics = PlannerAgent(agent).create_plan(state)
        else:
            plan = build_direct_solve_plan(state)
            diagnostics = {"attempts": [], "raw_response": "", "mode": "direct_solve"}
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        blocked = merge_solve_state(
            solve_state,
            current_phase="planning_failed",
            planning_enabled=False,
            plan_status="blocked",
            planning_diagnostics={"parse_ok": False, "parse_error": error},
        )
        return {
            "solve_state": blocked,
            "trace": [{
                "step": "plan",
                "event_type": "plan_failed",
                "content": {"error": error},
            }],
        }

    first_id = first_subproblem_id(plan)
    if not first_id:
        raise ValueError("planner created an empty subproblem sequence")
    active_subproblem = plan.steps[first_id]
    active_subproblem.status = "active"
    active_subproblem.attempts = max(1, int(active_subproblem.attempts or 0))
    active_subproblem.plan_id = plan.plan_id
    active_subproblem.current_attempt_id = _new_attempt_id(plan, active_subproblem)
    active_subproblem.attempt_ids = list(
        dict.fromkeys([*active_subproblem.attempt_ids, active_subproblem.current_attempt_id])
    )
    plan.attempts[active_subproblem.current_attempt_id] = Attempt(
        attempt_id=active_subproblem.current_attempt_id,
        plan_id=plan.plan_id,
        step_id=active_subproblem.id,
        status="active",
    )
    plan.current_step_id = active_subproblem.id
    plan_dict = plan_state_to_dict(plan)
    used_replans = _safe_int(solve_state.get("used_replans"), 0)
    if previous.steps:
        used_replans += 1
    updated = merge_solve_state(
        solve_state,
        current_phase="step_active",
        planning_enabled=True,
        replan_requested=False,
        plan_state=plan_dict,
        latest_plan=plan_dict,
        accepted_plan=plan_dict,
        active_plan=plan_dict,
        latest_plan_id=plan.plan_id,
        accepted_plan_id=plan.plan_id,
        active_plan_id=plan.plan_id,
        plan_version=plan.version,
        plan_status="success",
        used_replans=used_replans,
        current_step_id=active_subproblem.id,
        working_memory=subproblem_working_memory(active_subproblem),
        planning_decision="solve_current_subproblem",
        verification_pending_step_id="",
        verification_pending_artifact_ids=[],
        step_verification_status="pending",
        final_verification_status="pending",
        final_submission_ready=False,
        planning_diagnostics={
            "parse_ok": True,
            "parse_error": "",
            "attempts": diagnostics.get("attempts", []),
            "raw_response": diagnostics.get("raw_response", ""),
            "step_count": len(plan.steps),
            "protocol": "subproblem_json",
        },
    )
    return {
        "solve_state": updated,
        "trace": [{
            "step": "plan",
            "event_type": "plan_created",
            "content": {
                "plan_version": plan.version,
                "step_count": len(plan.steps),
                "active_subproblem_id": active_subproblem.id,
                "planner_attempt_count": len(diagnostics.get("attempts", [])),
                "protocol": "subproblem_json",
                "mode": diagnostics.get("mode", "planner"),
            },
        }],
    }


def build_direct_solve_plan(state: dict[str, Any]) -> PlanState:
    """不请求规划模型，直接把整题装配成一个可进入求解循环的单步计划。"""

    solve_state = _solve_state(state)
    existing = plan_state_from_dict(solve_state.get("plan_state"))
    version = max(0, existing.version) + 1
    plan_id = f"plan_v{version}"
    problem = str(state.get("problem") or solve_state.get("problem") or "").strip()
    parsed = solve_state.get("parsed", {})
    parsed = parsed if isinstance(parsed, dict) else {}
    target = str(parsed.get("target") or "").strip()
    answer_type = str(parsed.get("answer_type") or "").strip()
    task_parts = [f"原题：{problem}" if problem else ""]
    if target:
        task_parts.append(f"目标：{target}")
    if answer_type:
        task_parts.append(f"答案类型：{answer_type}")
    task = "\n".join(item for item in task_parts if item).strip() or problem
    step = StepState(
        id="s1",
        task=task,
        standalone_task=task,
        depends_on=[],
        objective="直接完整求解原题。",
        deliverable="原题的完整解答和最终答案。",
        forbidden_scope=[],
        success_criteria=["答案覆盖题目全部要求", "推理过程自洽且最终答案非空"],
        allow_final_answer=True,
        output_format="完整解答和最终答案",
        plan_id=plan_id,
    )
    return PlanState(
        version=version,
        plan_id=plan_id,
        parent_plan_id=existing.plan_id if existing.steps else "",
        created_from="direct_solve",
        creation_reason="planning_disabled",
        status="active",
        strategy=StrategyState(name="direct_solve", status="active"),
        steps={"s1": step},
        artifacts={
            artifact_id: artifact
            for artifact_id, artifact in existing.artifacts.items()
            if artifact.status == "verified"
            and artifact.lifecycle_status not in {"archived", "superseded", "revoked"}
        },
        failure_events=list(existing.failure_events),
        replan_count=existing.replan_count + (1 if existing.steps else 0),
    )


def parse_planner_payload(raw: str) -> dict[str, Any]:
    text = str(raw or "").strip()
    if not text:
        raise ValueError("planner returned an empty response")
    candidates = [text]
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL | re.IGNORECASE)
    if fenced:
        candidates.append(fenced.group(1))
    inline = re.search(r"\{.*\}", text, re.DOTALL)
    if inline:
        candidates.append(inline.group(0))
    for candidate in candidates:
        try:
            value = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    raise ValueError("planner response is not a JSON object")


def build_plan_state(
    payload: dict[str, Any],
    *,
    state: dict[str, Any],
    config: Any | None = None,
) -> PlanState:
    """校验九字段子问题协议，并生成系统维护的运行时状态。"""

    if not isinstance(payload, dict):
        raise ValueError("planner payload must be an object")
    extra_root = set(payload) - {"subproblems"}
    if extra_root:
        raise ValueError(f"planner payload has unsupported fields: {sorted(extra_root)}")
    raw_steps = payload.get("subproblems")
    if not isinstance(raw_steps, list) or not raw_steps:
        raise ValueError("planner must return at least one subproblem")
    max_steps = max(
        1,
        min(
            3,
            _safe_int(
                getattr(config, "planner_max_steps", DEFAULT_PLANNER_MAX_STEPS),
                DEFAULT_PLANNER_MAX_STEPS,
            ),
        ),
    )
    if len(raw_steps) > max_steps:
        raw_steps = _compact_raw_steps(raw_steps, max_steps)

    solve_state = _solve_state(state)
    existing = plan_state_from_dict(solve_state.get("plan_state"))
    version = max(0, existing.version) + 1
    plan_id = f"plan_v{version}"
    allowed_fields = set(SUBPROBLEM_FIELDS)
    steps: dict[str, StepState] = {}
    for index, raw_step in enumerate(raw_steps, start=1):
        if not isinstance(raw_step, dict):
            raise ValueError(f"subproblem {index} must be an object")
        extra = set(raw_step) - allowed_fields
        missing = allowed_fields - set(raw_step)
        if extra:
            raise ValueError(f"subproblem {index} has unsupported fields: {sorted(extra)}")
        if missing:
            raise ValueError(f"subproblem {index} is missing fields: {sorted(missing)}")
        expected_id = f"s{index}"
        step_id = str(raw_step.get("id") or "").strip()
        if step_id != expected_id:
            raise ValueError(f"subproblem {index} must use id {expected_id}")
        task = str(raw_step.get("task") or "").strip()
        objective = str(raw_step.get("objective") or "").strip()
        deliverable = str(raw_step.get("deliverable") or "").strip()
        output_format = str(raw_step.get("output_format") or "").strip()
        forbidden_scope = _string_list(raw_step.get("forbidden_scope"))
        criteria = _string_list(raw_step.get("success_criteria"))
        depends_on = _string_list(raw_step.get("depends_on"))
        allow_final_answer = raw_step.get("allow_final_answer")
        if not isinstance(allow_final_answer, bool):
            raise ValueError(
                f"subproblem {step_id} allow_final_answer must be a boolean"
            )
        if index < len(raw_steps) and allow_final_answer:
            raise ValueError(
                f"non-final subproblem {step_id} cannot allow the final answer"
            )
        if not all((task, objective, deliverable, criteria, output_format)):
            raise ValueError(f"subproblem {step_id} contains an empty required field")
        earlier_ids = {f"s{item}" for item in range(1, index)}
        invalid_depends_on = [item for item in depends_on if item not in earlier_ids]
        if invalid_depends_on:
            raise ValueError(
                f"subproblem {step_id} has non-earlier depends_on: {invalid_depends_on}"
            )
        standalone_task = _build_standalone_task(
            state=state,
            step_id=step_id,
            task=task,
            objective=objective,
            deliverable=deliverable,
            forbidden_scope=forbidden_scope,
            success_criteria=criteria,
            depends_on=depends_on,
            output_format=output_format,
        )
        steps[step_id] = StepState(
            id=step_id,
            task=task,
            standalone_task=standalone_task,
            depends_on=depends_on,
            objective=objective,
            deliverable=deliverable,
            forbidden_scope=forbidden_scope,
            success_criteria=criteria,
            allow_final_answer=allow_final_answer,
            output_format=output_format,
            plan_id=plan_id,
        )

    preserved_artifacts = {
        artifact_id: artifact
        for artifact_id, artifact in existing.artifacts.items()
        if artifact.status == "verified"
        and artifact.lifecycle_status not in {"archived", "superseded", "revoked"}
    }
    creation_reason = ""
    if existing.failure_events:
        latest = existing.failure_events[-1]
        if isinstance(latest, dict):
            creation_reason = str(
                latest.get("reason") or latest.get("repair_hint")
                or latest.get("reason_type") or "previous plan could not progress"
            )
    return PlanState(
        version=version,
        plan_id=plan_id,
        parent_plan_id=existing.plan_id if existing.steps else "",
        created_from="replan" if existing.steps else "initial",
        creation_reason=creation_reason,
        status="active",
        strategy=StrategyState(
            name="skill_guided_step_plan",
            status="replanned" if existing.steps else "active",
        ),
        steps=steps,
        artifacts=preserved_artifacts,
        failure_events=list(existing.failure_events),
        replan_count=existing.replan_count + (1 if existing.steps else 0),
    )


def _compact_raw_steps(raw_steps: list[Any], max_steps: int) -> list[Any]:
    valid_steps = [step for step in raw_steps if isinstance(step, dict)]
    if len(valid_steps) <= max_steps:
        return valid_steps

    head_count = max(0, max_steps - 1)
    compacted = [dict(step) for step in valid_steps[:head_count]]
    tail = [dict(step) for step in valid_steps[head_count:]]
    merged = _merge_tail_steps(tail, depends_on_count=head_count)
    compacted.append(merged)
    return _renumber_raw_steps(compacted)


def _merge_tail_steps(tail: list[dict[str, Any]], *, depends_on_count: int) -> dict[str, Any]:
    tasks = [
        str(step.get("task") or step.get("objective") or "").strip()
        for step in tail
        if str(step.get("task") or step.get("objective") or "").strip()
    ]
    objectives = [
        str(step.get("objective") or "").strip()
        for step in tail
        if str(step.get("objective") or "").strip()
    ]
    deliverables = [
        str(step.get("deliverable") or step.get("output_format") or "").strip()
        for step in tail
        if str(step.get("deliverable") or step.get("output_format") or "").strip()
    ]
    forbidden_scope: list[str] = []
    success_criteria: list[str] = []
    for step in tail:
        forbidden_scope.extend(_string_list(step.get("forbidden_scope")))
        success_criteria.extend(_string_list(step.get("success_criteria")))

    depends_on = [f"s{index}" for index in range(1, depends_on_count + 1)]
    return {
        "id": "__merged_tail__",
        "task": "综合完成剩余规划任务：" + "；".join(tasks),
        "depends_on": depends_on,
        "objective": "综合完成剩余目标：" + "；".join(objectives or tasks),
        "deliverable": "综合产物：" + "；".join(deliverables or objectives or tasks),
        "forbidden_scope": list(dict.fromkeys(forbidden_scope)),
        "success_criteria": list(dict.fromkeys(success_criteria)) or ["结论覆盖剩余任务并与前置结论一致"],
        "allow_final_answer": any(bool(step.get("allow_final_answer")) for step in tail),
        "output_format": "；".join(deliverables or ["剩余任务的综合结论和最终可用结果"]),
    }


def _renumber_raw_steps(raw_steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    old_to_new: dict[str, str] = {}
    for index, step in enumerate(raw_steps, start=1):
        old_id = str(step.get("id") or f"s{index}").strip()
        old_to_new[old_id] = f"s{index}"

    renumbered: list[dict[str, Any]] = []
    for index, step in enumerate(raw_steps, start=1):
        item = dict(step)
        item["id"] = f"s{index}"
        raw_depends_on = _string_list(item.get("depends_on"))
        item["depends_on"] = [
            old_to_new[dependency]
            for dependency in raw_depends_on
            if dependency in old_to_new and old_to_new[dependency] != item["id"]
        ]
        if index < len(raw_steps):
            item["allow_final_answer"] = False
        renumbered.append(item)
    return renumbered


def normalize_method_family(method: Any = "", hypothesis: Any = "", goal: Any = "") -> str:
    text = " ".join(str(item or "") for item in (method, hypothesis, goal)).casefold()
    text = re.sub(r"\s+", " ", text).strip()
    families = (
        (r"binary|bit|二进制", "binary_encoding"),
        (r"potential|ranking|势函数|势能", "potential_or_ranking"),
        (r"invariant|不变量", "invariant"),
        (r"induction|归纳", "induction"),
        (r"contradiction|反证", "contradiction"),
        (r"enumerat|brute|finite.?search|枚举|穷举", "finite_search"),
    )
    for pattern, family in families:
        if re.search(pattern, text, flags=re.IGNORECASE):
            return family
    return re.sub(r"[^a-z0-9_]+", "_", text)[:96].strip("_") or "unknown"


def claim_fingerprint(claim: Any = "", *, method_family: str = "") -> str:
    normalized = " ".join(str(claim or "").casefold().split())
    return hashlib.sha256(
        f"{method_family.casefold()}::{normalized}".encode("utf-8")
    ).hexdigest()[:20]


def record_failed_strategy(
    entries: Iterable[Any] | None,
    *,
    method: Any = "",
    hypothesis: Any = "",
    goal: Any = "",
    reason: Any = "",
    counterexample: Any = "",
    step_id: Any = "",
    round_id: Any = 0,
) -> list[dict[str, Any]]:
    result = [dict(item) for item in (entries or []) if isinstance(item, dict)]
    family = normalize_method_family(method, hypothesis, goal)
    claim = str(hypothesis or method or goal or "").strip()
    fingerprint = claim_fingerprint(claim, method_family=family)
    counterexample_text = str(counterexample or "").strip()
    record = {
        "method_family": family,
        "claim_fingerprint": fingerprint,
        "strategy": str(method or family).strip(),
        "method": str(method or "").strip(),
        "hypothesis": str(hypothesis or "").strip(),
        "step_id": str(step_id or "").strip(),
        "reason": str(reason or "failed").strip(),
        "counterexample": counterexample_text,
        "status": "falsified" if counterexample_text else "failed",
        "usable_as_premise": False,
        "forbidden_until_replanned": bool(counterexample_text),
        "round": _safe_int(round_id, 0),
    }
    for index, old in enumerate(result):
        if str(old.get("claim_fingerprint") or "") == fingerprint:
            result[index] = {**old, **record}
            return result
    result.append(record)
    return result


def _new_attempt_id(plan: PlanState, subproblem: StepState) -> str:
    plan_id = plan.plan_id or f"plan_v{plan.version}"
    base = f"{plan_id}:{subproblem.id}:attempt_{subproblem.attempts}"
    if base not in plan.attempts:
        return base
    suffix = 2
    while f"{base}_{suffix}" in plan.attempts:
        suffix += 1
    return f"{base}_{suffix}"


def _model_mapping(value: Any, model: type[Any], id_field: str) -> dict[str, Any]:
    result: dict[str, Any] = {}
    if not isinstance(value, dict):
        return result
    for key, raw in value.items():
        if isinstance(raw, model):
            item = raw
        elif isinstance(raw, dict):
            identity = str(raw.get(id_field) or "").strip()
            if not identity:
                continue
            fields = _known_fields(raw, model)
            fields[id_field] = identity
            item = model(**fields)
        else:
            continue
        identity = str(getattr(item, id_field) or "").strip()
        if identity:
            result[identity] = item
    return result


def _build_standalone_task(
    *,
    state: dict[str, Any],
    step_id: str,
    task: str,
    objective: str,
    deliverable: str,
    forbidden_scope: list[str],
    success_criteria: list[str],
    depends_on: list[str],
    output_format: str,
) -> str:
    solve_state = _solve_state(state)
    parsed = solve_state.get("parsed", {})
    parsed = parsed if isinstance(parsed, dict) else {}
    problem = str(state.get("problem") or solve_state.get("problem") or "").strip()
    parsed_context = {
        key: parsed.get(key)
        for key in (
            "subject", "subfield_candidates", "variables", "conditions",
            "hard_constraints", "target", "answer_type",
        )
        if parsed.get(key)
    }
    del step_id
    sections = [
        f"原题：{problem}" if problem else "",
        "结构化题意：" + json.dumps(parsed_context, ensure_ascii=False)
        if parsed_context else "",
        f"待解决任务：{task}",
        f"求解目标：{objective}",
        f"需要产出：{deliverable}",
        "可使用的已验证条件：由系统在求解输入中提供。"
        if depends_on else "可使用的已验证条件：无。",
        "禁止范围：" + "；".join(forbidden_scope) if forbidden_scope else "",
        "验收标准：" + "；".join(success_criteria),
        f"输出格式：{output_format}",
    ]
    return "\n".join(item for item in sections if item)


def _known_fields(value: Any, model: type[Any]) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    fields = set(model.__dataclass_fields__)
    return {key: item for key, item in value.items() if key in fields}


def _string_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value or "").strip()
    return [text] if text else []


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _module_enabled(solve_state: dict[str, Any], name: str, default: bool = True) -> bool:
    switches = solve_state.get("module_switches", {}) if isinstance(solve_state, dict) else {}
    if not isinstance(switches, dict) or name not in switches:
        return default
    value = switches.get(name)
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "on"}:
        return True
    if text in {"0", "false", "no", "off"}:
        return False
    return default


def _solve_state(state: dict[str, Any]) -> dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _join_system_prompt(base: str, extra: str = "") -> str:
    extra = str(extra or "").strip()
    return f"{base}\n\n{extra}" if extra else base


__all__ = [
    "Attempt", "Artifact", "PlanState", "StepState", "empty_plan_state",
    "plan_node", "plan_state_from_dict", "plan_state_to_dict",
    "record_failed_strategy",
]
