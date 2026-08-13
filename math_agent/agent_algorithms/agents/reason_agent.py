from __future__ import annotations

import json
import re
import time
from typing import Any, Dict

from math_agent.agent_algorithms.agents.code_agent import solve_code_agent_tool_schema
from math_agent.agent_algorithms.agents.planner_agent import (
    Artifact,
    Attempt,
    plan_state_from_dict,
    plan_state_to_dict,
)
from math_agent.agent_algorithms.agents.model_response import (
    ModelResponse,
    normalize_model_response,
    safe_assistant_history_message,
)
from math_agent.agent_algorithms.state import (
    NodeResult,
    merge_solve_state,
    module_enabled,
    refresh_remaining_budget,
    state_value,
)


REASON_SYSTEM_PROMPT = """
你是一个数学任务求解器。
你每次只会收到一个完整、独立的数学任务，以及系统已经审查通过的已知结论。
请把本次输入当作一项新的独立任务来求解，不要猜测系统外还有其他步骤。

如果任务中存在明确、有限、可执行的计算，可以调用 solve_code_agent 获取计算证据。
如果输入中的 artifacts 已经包含足够计算结果，优先基于 artifacts 总结本任务结果，不要重复请求同一计算。
如果已经可以给出本任务结果，就直接输出合法 JSON：
{"result":"本任务结果","status":"success"}

如果在允许轮次内仍然无法完成，也直接输出合法 JSON：
{"result":"本任务受阻原因","status":"blocked"}

除 solve_code_agent 工具调用外，不要输出别的格式；不用任何“提交步骤结果”工具。
""".strip()


STAGED_REASON_SYSTEM_PROMPT = REASON_SYSTEM_PROMPT


def model_response_trace(response: ModelResponse | None) -> Dict[str, Any]:
    if response is None:
        return {}
    return {
        "finish_reason": response.finish_reason,
        "tool_call_count": len(response.tool_calls),
        "usage": response.usage.to_dict(),
    }


def reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    node_started_at = time.time()
    node_timer = time.perf_counter()
    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    step_id = str(
        state_value(state, "current_step_id", "")
        or plan.current_step_id
        or ""
    ).strip()
    step = plan.steps.get(step_id)
    if step is None:
        updated = merge_solve_state(
            solve_state,
            current_phase="reason_failed",
            planning_decision="finalize",
            action_request_error="current_step_missing",
        )
        return {
            "solve_state": updated,
            "trace": [
                {
                    "step": "reason",
                    "event_type": "reason_failed",
                    "content": {"reason": "current_step_missing", "step_id": step_id},
                }
            ],
        }

    if not module_enabled(solve_state, "reasoning"):
        updated = _commit_step_result(
            solve_state=solve_state,
            plan=plan,
            step=step,
            result_text="推理模块已关闭，未生成本步骤结果。",
            result_status="blocked",
            tool_feedback=[],
            active_tools=[],
            used_rounds=0,
            action_request_error="reasoning_disabled",
            reason_elapsed_seconds=time.perf_counter() - node_timer,
        )
        updated = refresh_remaining_budget(updated)
        return {
            "solve_state": updated,
            "trace": [
                {
                    "step": "reason",
                    "event_type": "reasoning_disabled",
                    "content": {"step_id": step.id},
                }
            ],
        }

    active_tools = list(state_value(state, "active_tools", []) or []) or _select_active_tools(agent)
    if not module_enabled(solve_state, "code_tool"):
        active_tools = []
    step_timings = _start_step_timing(solve_state, step.id, node_started_at)
    solve_state = merge_solve_state(solve_state, step_timings=step_timings)
    max_rounds = max(1, min(2, int(getattr(agent.config, "max_reasoning_rounds", 2))))
    conversation_messages: list[Dict[str, Any]] = []
    tool_feedback: list[Dict[str, Any]] = []
    trace: list[Dict[str, Any]] = []

    for round_index in range(1, max_rounds + 1):
        extra_system_prompt = _dynamic_skill_prompt(solve_state)
        response = normalize_model_response(
            agent.client.chat(
                messages=[
                    {
                        "role": "system",
                        "content": _join_system_prompt(
                            STAGED_REASON_SYSTEM_PROMPT,
                            extra_system_prompt,
                        ),
                    },
                    *conversation_messages,
                    {
                        "role": "user",
                        "content": _build_step_prompt(
                            state,
                            solve_state,
                            step,
                            tool_feedback,
                        ),
                    },
                ],
                temperature=float(getattr(agent.config, "policy_temperature", 0.2)),
                max_tokens=int(getattr(agent.config, "reason_max_tokens", 4096)),
                thinking_mode=bool(getattr(agent.config, "reason_thinking_mode", False)),
                tools=[solve_code_agent_tool_schema()] if module_enabled(solve_state, "code_tool") else [],
            )
        )
        conversation_messages.append(safe_assistant_history_message(response))
        trace.append(
            {
                "step": "reason",
                "event_type": "reason_round_completed",
                "content": {
                    "round": round_index,
                    "step_id": step.id,
                    "model": model_response_trace(response),
                },
            }
        )

        if response.was_truncated:
            continue

        if len(response.tool_calls) == 1:
            call = response.tool_calls[0]
            if call.argument_parse_error is not None:
                continue
            if call.name != "solve_code_agent":
                continue
            results = agent.tool_dispatcher.execute_many(
                [
                    {
                        "request_id": call.call_id or f"{step.id}_tool_{round_index}",
                        "tool_name": "solve_code_agent",
                        "arguments": dict(call.parsed_arguments),
                    }
                ],
                active_tools=["solve_code_agent"],
            )
            tool_result = results[0] if results else {}
            tool_feedback.append(tool_result)
            conversation_messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.call_id,
                    "content": json.dumps(
                        _public_artifact_for_model(tool_result),
                        ensure_ascii=False,
                        default=str,
                    ),
                }
            )
            trace.append(
                {
                    "step": "reason",
                    "event_type": "code_tool_executed",
                    "content": {
                        "step_id": step.id,
                        "request_id": tool_result.get("request_id", ""),
                        "status": tool_result.get("status", ""),
                    },
                }
            )
            continue

        if response.tool_calls:
            continue

        parsed_result = _parse_step_result(response)
        if parsed_result is None:
            continue
        updated = _commit_step_result(
            solve_state=solve_state,
            plan=plan,
            step=step,
            result_text=parsed_result["result"],
            result_status=parsed_result["status"],
            tool_feedback=tool_feedback,
            active_tools=active_tools,
            used_rounds=round_index,
            action_request_error="",
            reason_elapsed_seconds=time.perf_counter() - node_timer,
        )
        updated = refresh_remaining_budget(updated)
        return {
            "solve_state": updated,
            "trace": [
                *trace,
                {
                    "step": "reason",
                    "event_type": "step_result_submitted",
                    "content": {
                        "step_id": step.id,
                        "tool_call_count": len(tool_feedback),
                    },
                },
            ],
        }

    blocked_result = (
        "当前子问题在允许的推理轮数内没有形成可验证结果。"
        if not tool_feedback
        else "当前子问题已有局部计算结果，但仍未形成可验证结论。"
    )
    updated = _commit_step_result(
        solve_state=solve_state,
        plan=plan,
        step=step,
        result_text=blocked_result,
        result_status="blocked",
        tool_feedback=tool_feedback,
        active_tools=active_tools,
        used_rounds=max_rounds,
        action_request_error="reasoning_round_exhausted",
        reason_elapsed_seconds=time.perf_counter() - node_timer,
    )
    updated = refresh_remaining_budget(updated)
    return {
        "solve_state": updated,
        "trace": [
            *trace,
            {
                "step": "reason",
                "event_type": "reasoning_exhausted",
                "content": {"step_id": step.id},
            },
        ],
    }


def after_reason(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = _solve_state(state)
    decision = str(solve_state.get("planning_decision") or "").strip().lower()
    if decision == "verify_step":
        return "verify_step"
    if decision == "plan":
        return "plan"
    if decision == "finalize":
        return "finalize"
    return "reason"


def _build_step_prompt(
    state: Dict[str, Any],
    solve_state: Dict[str, Any],
    step: Any,
    tool_feedback: list[Dict[str, Any]],
) -> str:
    verified = solve_state.get("verified", {}) if isinstance(solve_state.get("verified"), dict) else {}
    dependencies = [
        _verified_dependency_for_model(verified.get(dep_id, {}))
        for dep_id in list(getattr(step, "depends_on", []) or [])
        if isinstance(verified.get(dep_id, {}), dict)
    ]
    return json.dumps(
        {
            "task": str(
                getattr(step, "standalone_task", "")
                or getattr(step, "task", "")
                or ""
            ),
            "已验证结论": dependencies,
            "artifacts": _public_artifacts_for_model(tool_feedback),
        },
        ensure_ascii=False,
        indent=2,
    )


def _public_artifacts_for_model(items: list[Dict[str, Any]]) -> list[Dict[str, Any]]:
    public: list[Dict[str, Any]] = []
    for item in items:
        public_item = _public_artifact_for_model(item)
        if public_item:
            public.append(public_item)
    return public


def _public_artifact_for_model(item: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(item, dict):
        return {}
    result = item.get("result")
    result = result if isinstance(result, dict) else {}
    public_item = {
        "status": str(result.get("status") or item.get("status") or "").strip(),
        "result": str(result.get("result") or "").strip(),
        "summary": str(result.get("code_summary") or "").strip(),
        "stdout": str(result.get("stdout") or "")[-3000:],
        "error": str(result.get("error") or item.get("error") or "").strip(),
    }
    return {key: value for key, value in public_item.items() if value}


def _verified_dependency_for_model(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        key: value
        for key, value in {
            "结论": str(item.get("result") or item.get("content") or "").strip(),
            "输出格式": str(item.get("output_format") or "").strip(),
        }.items()
        if value
    }


def _dynamic_skill_prompt(solve_state: Dict[str, Any]) -> str:
    skill = solve_state.get("skill_context", {})
    if not isinstance(skill, dict):
        skill = {}
    selected = skill.get("selected_skill_labels") or []
    if not selected:
        selected = [skill.get("derived_skill_label")]
    selected = [str(item).strip() for item in selected if str(item).strip()]
    reference_text = str(skill.get("reference_text") or "").strip()
    sections: list[str] = []
    if selected:
        sections.append("当前已选中的最相关技能卡：\n- " + "\n- ".join(selected[:3]))
    if reference_text:
        sections.append("以下是当前步骤必须优先参考的技能上下文：\n" + reference_text[:12000])
    return "\n\n".join(sections)


def _parse_step_result(response: ModelResponse) -> Dict[str, str] | None:
    raw = str(response.content or "").strip()
    if not raw:
        return None
    candidates = [raw]
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL | re.IGNORECASE)
    if fenced:
        candidates.append(fenced.group(1))
    inline = re.search(r"\{.*\}", raw, re.DOTALL)
    if inline:
        candidates.append(inline.group(0))
    for candidate in candidates:
        try:
            value = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if not isinstance(value, dict):
            continue
        result = str(value.get("result") or "").strip()
        status = str(value.get("status") or "").strip().lower()
        if result and status in {"success", "blocked"}:
            return {"result": result, "status": status}
    return None


def _commit_step_result(
    *,
    solve_state: Dict[str, Any],
    plan: Any,
    step: Any,
    result_text: str,
    result_status: str,
    tool_feedback: list[Dict[str, Any]],
    active_tools: list[str],
    used_rounds: int,
    action_request_error: str,
    reason_elapsed_seconds: float,
) -> Dict[str, Any]:
    if not result_text:
        result_text = "当前步骤没有提交有效结果。"
        result_status = "blocked"

    attempt_id = str(step.current_attempt_id or "").strip()
    if not attempt_id:
        step.attempts = max(1, int(step.attempts or 0))
        attempt_id = _new_attempt_id(plan, step)
        step.current_attempt_id = attempt_id
        step.attempt_ids = list(dict.fromkeys([*step.attempt_ids, attempt_id]))
        plan.attempts[attempt_id] = Attempt(
            attempt_id=attempt_id,
            plan_id=step.plan_id or plan.plan_id,
            step_id=step.id,
            status="active",
        )
    elif attempt_id not in plan.attempts:
        plan.attempts[attempt_id] = Attempt(
            attempt_id=attempt_id,
            plan_id=step.plan_id or plan.plan_id,
            step_id=step.id,
            status="active",
        )

    artifact_id = _new_artifact_id(plan, step.id)
    artifact = Artifact(
        artifact_id=artifact_id,
        artifact_uid=f"{plan.plan_id}:{step.id}:{artifact_id}",
        attempt_id=attempt_id,
        plan_id=step.plan_id or plan.plan_id,
        artifact_type="step_result",
        content=result_text,
        source_step=step.id,
        status="candidate" if result_status == "success" else "incomplete",
        evidence_ids=[
            str(item.get("request_id") or "")
            for item in tool_feedback
            if str(item.get("request_id") or "").strip()
        ],
        depends_on_steps=list(step.depends_on),
        plan_version=int(plan.version or 0),
        claims=[],
        proof_artifact={
            "status": result_status,
            "tool_feedback": list(tool_feedback),
        },
        verification={
            "status": "pending",
            "submitted_status": result_status,
        },
        lifecycle_status="current",
    )
    plan.artifacts[artifact_id] = artifact
    step.artifact_ids = list(dict.fromkeys([*step.artifact_ids, artifact_id]))
    step.current_artifact_id = artifact_id
    step.status = "verifying"
    plan.current_step_id = ""
    plan.attempts[attempt_id].candidate_artifact_ids = list(
        dict.fromkeys([*plan.attempts[attempt_id].candidate_artifact_ids, artifact_id])
    )
    plan.attempts[attempt_id].status = "submitted"

    return merge_solve_state(
        solve_state,
        current_phase="step_pending_verification",
        planning_decision="verify_step",
        plan_state=plan_state_to_dict(plan),
        current_step_id="",
        verification_pending_step_id=step.id,
        verification_pending_artifact_ids=[artifact_id],
        step_verification_status="pending",
        artifacts={
            **dict(solve_state.get("artifacts", {}) or {}),
            artifact_id: {
                "artifact_id": artifact.artifact_id,
                "step_id": artifact.source_step,
                "content": artifact.content,
                "status": artifact.status,
                "depends_on": list(artifact.depends_on_steps),
                "tool_ids": list(artifact.evidence_ids),
            },
        },
        active_tools=active_tools,
        step_timings=_merge_step_timing(
            solve_state,
            step.id,
            {
                "reason_elapsed_seconds": round(max(0.0, reason_elapsed_seconds), 3),
                "submitted_at": round(time.time(), 3),
            },
        ),
        action_request_error=action_request_error,
        tool_feedback=[],
        pending_tool_requests=[],
        step_reasoning_rounds={
            **dict(solve_state.get("step_reasoning_rounds", {}) or {}),
            step.id: used_rounds,
        },
        step_tool_call_counts={
            **dict(solve_state.get("step_tool_call_counts", {}) or {}),
            step.id: len(tool_feedback),
        },
        used_reasoning_rounds=int(solve_state.get("used_reasoning_rounds", 0) or 0)
        + used_rounds,
        conversation_messages=[],
    )


def _new_artifact_id(plan: Any, step_id: str) -> str:
    index = 1
    while True:
        artifact_id = f"{step_id}_artifact_{index}"
        if artifact_id not in plan.artifacts:
            return artifact_id
        index += 1


def _new_attempt_id(plan: Any, step: Any) -> str:
    plan_id = step.plan_id or plan.plan_id or f"plan_v{plan.version}"
    return f"{plan_id}:{step.id}:attempt_{max(1, int(step.attempts or 1))}"


def _start_step_timing(
    solve_state: Dict[str, Any],
    step_id: str,
    started_at: float,
) -> Dict[str, Any]:
    existing = dict(solve_state.get("step_timings", {}) or {})
    current = dict(existing.get(step_id, {}) or {})
    current.setdefault("started_at", round(started_at, 3))
    existing[step_id] = current
    return existing


def _merge_step_timing(
    solve_state: Dict[str, Any],
    step_id: str,
    patch: Dict[str, Any],
) -> Dict[str, Any]:
    existing = dict(solve_state.get("step_timings", {}) or {})
    current = dict(existing.get(step_id, {}) or {})
    current.update(patch)
    existing[step_id] = current
    return existing


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _select_active_tools(agent: Any) -> list[str]:
    return [
        name
        for name in ("solve_code_agent",)
        if agent.tool_dispatcher.has_available_tool(name)
    ]


def _join_system_prompt(base: str, extra: str = "") -> str:
    extra = str(extra or "").strip()
    return f"{base}\n\n{extra}" if extra else base


__all__ = [
    "REASON_SYSTEM_PROMPT",
    "STAGED_REASON_SYSTEM_PROMPT",
    "after_reason",
    "model_response_trace",
    "reason_node",
]
