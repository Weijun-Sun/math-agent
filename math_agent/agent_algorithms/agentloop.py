"""单个全局步骤内部的局部规划与求解循环。

外层流程负责把困难原题拆成全局步骤。本文件每次只接收其中一个步骤，并把它
当成独立数学问题，执行一套缩小版但结构完整的求解流程：

    一次性局部规划 -> 冻结完整计划 -> Python 执行循环
    -> 当前子步骤推理/工具 -> 验证 -> 入账 -> 下一子步骤 -> 局部整合

外部传入的步骤在本文件内部就是一整道独立问题。规划 Agent 只在循环开始前
调用一次，一次性给出全部局部子步骤；执行循环中绝不边做边规划或重新规划。
本文件不理解原题的其他外部步骤，也不提交整道原题的最终答案。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from typing import Any, Callable


JsonDict = dict[str, Any]
Verifier = Callable[[str, "StepLoopState"], JsonDict]
ToolExecutor = Callable[[JsonDict, "StepLoopState"], JsonDict]


LOCAL_PLAN_PROMPT = r"""
你是数学规划智能体。外部求解器已经从整道题中选出了一个 current_step；现在把
current_step 当成一个完整、独立的数学问题，拆成少量自包含、可验证的子问题。

直接返回计划 JSON，不调用工具，不解题，不提前写最终答案、闭式公式、最大值或最小值。
每个子问题必须贴合 current_step，只有一个主要目标，写清 task、objective、
deliverable、forbidden_scope、success_criteria、allow_final_answer 和 output_format。
若使用抽象、编码、势函数、递推或公式，必须安排子问题验证其与题面规则逐步等价；
计算型路线必须包含小规模或边界 sanity check；不得用枚举小样例猜一般公式。
不得引入 current_step 没有的参数或条件；available_conditions 已给出的事实不要重做。
除最后一个综合子问题外 allow_final_answer 必须为 false。最多六个子问题。
"""


LOCAL_SOLVE_PROMPT = r"""
你是局部子步骤求解器。你正在解决一个局部计划中的唯一一个子步骤。

你必须调用 submit_local_step_decision，每轮只能选择一个动作：
- CANDIDATE：给出本子步骤的完整候选推导，不能只有裸结论；
- NEED_TOOL：请求一次有界、自包含、确定性的计算；
- BLOCKED：明确指出当前条件下真正缺失的事实或能力。

边界：
- 只能处理 active_local_step，不能跳到后续子步骤；
- 只能把 available_conditions、verified_local_results 和成功的 tool_evidence 当作事实；
- verification_feedback 只是上次失败原因，必须针对它修正，不能原样重交；
- 工具不能替你选择定理、补充建模、完成证明或判断数学正确性；
- CANDIDATE 只是待验证候选，不代表已经成为可用前提。
"""


LOCAL_VERIFY_PROMPT = r"""
你是局部子步骤验证器。只检验 candidate 是否真正完成 active_local_step。
你必须调用 submit_local_verdict。逐项检查：条件是否合法使用、关键推导是否有缺口、
计算是否一致、结论是否达到 expected_output。不要因为表达风格拒绝正确答案，也不要
替候选补上缺失证明。只有候选本身足以成立时 passed 才能为 true。
"""


LOCAL_INTEGRATE_PROMPT = r"""
你是局部结果整合器。verified_local_results 中的每项都已经验证，可以作为事实。
你必须调用 submit_local_integration，把它们组织成对 current_step 的完整回答。
不得引入未验证的新结论，不得回答整道原题或推进其他全局步骤。
"""


LOCAL_DECISION_TOOL: JsonDict = {
    "type": "function",
    "function": {
        "name": "submit_local_step_decision",
        "description": "提交当前局部子步骤本轮唯一动作。",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["CANDIDATE", "NEED_TOOL", "BLOCKED"]},
                "candidate": {"type": "string", "description": "仅 CANDIDATE 填写完整候选推导。"},
                "tool_request": {
                    "type": "object",
                    "description": "仅 NEED_TOOL 填写一个完整的确定性计算请求。",
                    "properties": {
                        "tool_name": {"type": "string"},
                        "arguments": {"type": "object"},
                    },
                    "required": ["tool_name", "arguments"],
                    "additionalProperties": False,
                },
                "reason": {"type": "string", "description": "选择该动作的直接原因。"},
            },
            "required": ["action", "candidate", "reason"],
            "additionalProperties": False,
        },
    },
}


LOCAL_VERDICT_TOOL: JsonDict = {
    "type": "function",
    "function": {
        "name": "submit_local_verdict",
        "description": "提交对当前局部子步骤候选的验证结论。",
        "parameters": {
            "type": "object",
            "properties": {
                "passed": {"type": "boolean"},
                "reason": {"type": "string", "description": "通过依据或最关键的失败原因。"},
            },
            "required": ["passed", "reason"],
            "additionalProperties": False,
        },
    },
}


LOCAL_INTEGRATION_TOOL: JsonDict = {
    "type": "function",
    "function": {
        "name": "submit_local_integration",
        "description": "将已验证局部结果整合为当前全局步骤的完整局部解答。",
        "parameters": {
            "type": "object",
            "properties": {
                "result": {"type": "string", "description": "当前全局步骤的完整推导与结论。"},
            },
            "required": ["result"],
            "additionalProperties": False,
        },
    },
}


@dataclass
class StepLoopState:
    """一个全局步骤在局部求解器中的完整状态。"""

    step_id: str
    current_step: str
    available_conditions: list[str] = field(default_factory=list)
    expected_output: str = ""
    phase: str = "planning"
    local_plan: list[JsonDict] = field(default_factory=list)
    plan_strategy: str = ""
    current_local_index: int = 0
    verified_local_results: list[JsonDict] = field(default_factory=list)
    tool_evidence: list[JsonDict] = field(default_factory=list)
    failed_attempts: list[JsonDict] = field(default_factory=list)
    rounds: int = 0
    trace: list[JsonDict] = field(default_factory=list)

    @property
    def active_local_step(self) -> JsonDict:
        if 0 <= self.current_local_index < len(self.local_plan):
            return self.local_plan[self.current_local_index]
        return {}

    def planning_payload(self) -> JsonDict:
        return {
            "step_id": self.step_id,
            "local_problem": self.current_step,
            "available_conditions": list(self.available_conditions),
            "expected_output": self.expected_output,
        }

    def solving_payload(self) -> JsonDict:
        active_id = str(self.active_local_step.get("id") or "")
        return {
            "current_step": self.current_step,
            "active_local_step": dict(self.active_local_step),
            "available_conditions": list(self.available_conditions),
            "verified_local_results": _dependency_results(self, active_id),
            "tool_evidence": list(self.tool_evidence),
            "verification_feedback": list(self.failed_attempts[-2:]),
        }

    def to_dict(self) -> JsonDict:
        return asdict(self)


def agentloop(
    *,
    client: Any,
    step_id: str,
    current_step: str,
    available_conditions: list[str] | None = None,
    expected_output: str = "",
    accumulated_evidence: list[JsonDict] | None = None,
    verifier: Verifier | None = None,
    tool_executor: ToolExecutor | None = None,
    max_rounds_per_substep: int = 3,
    max_rounds: int | None = None,
    temperature: float = 0.0,
    max_tokens: int = 1600,
    chat_kwargs: JsonDict | None = None,
) -> JsonDict:
    """把一个外部步骤当成完整独立问题，完成一次规划和后续执行循环。

    ``max_rounds`` 是旧实验调用的兼容参数，仅在显式传入时覆盖
    ``max_rounds_per_substep``；它不表示整道题的轮数。
    """

    if not callable(getattr(client, "chat", None)):
        raise TypeError("agentloop 需要一个带 client.chat() 方法的客户端。")

    state = StepLoopState(
        step_id=str(step_id or "").strip() or "current_step",
        current_step=str(current_step or "").strip(),
        available_conditions=list(available_conditions or []),
        expected_output=str(expected_output or "").strip(),
        tool_evidence=list(accumulated_evidence or []),
    )
    if not state.current_step:
        return _blocked_result(state, "当前外部步骤为空，无法启动局部规划。")

    common_chat_kwargs = dict(chat_kwargs or {})
    rounds_limit = max(1, int(max_rounds if max_rounds is not None else max_rounds_per_substep))

    plan = _request_plan(
        client=client,
        system_prompt=LOCAL_PLAN_PROMPT,
        payload=state.planning_payload(),
        temperature=temperature,
        max_tokens=max_tokens,
        chat_kwargs=common_chat_kwargs,
        state=state,
    )
    normalized_plan, plan_error = _normalize_plan(plan)
    if plan_error:
        return _blocked_result(state, f"局部规划无效：{plan_error}")
    state.local_plan = normalized_plan
    state.plan_strategy = str(plan.get("strategy") or "").strip()
    state.trace.append({"event": "local_plan_created", "plan": plan})

    # 规划到这里一次性结束。执行阶段只读取冻结快照，绝不再次调用规划 Agent。
    execution_plan = tuple(dict(local_step) for local_step in state.local_plan)
    state.phase = "executing"
    state.trace.append(
        {
            "event": "local_execution_started",
            "subproblem_ids": [item["id"] for item in execution_plan],
        }
    )

    for local_index, local_step in enumerate(execution_plan):
        state.current_local_index = local_index
        state.tool_evidence = []
        state.failed_attempts = []
        completed = False

        for local_round in range(1, rounds_limit + 1):
            state.rounds += 1
            decision = _request_tool_call(
                client=client,
                system_prompt=LOCAL_SOLVE_PROMPT,
                payload=state.solving_payload(),
                tool=LOCAL_DECISION_TOOL,
                tool_name="submit_local_step_decision",
                temperature=temperature,
                max_tokens=max_tokens,
                chat_kwargs=common_chat_kwargs,
                state=state,
                event="local_reasoning_requested",
            )
            if not decision:
                return _blocked_result(state, f"局部子步骤 {local_step['id']} 未返回有效动作。")
            state.trace.append(
                {
                    "event": "local_decision",
                    "local_step_id": local_step["id"],
                    "local_round": local_round,
                    "decision": decision,
                }
            )

            action = str(decision.get("action") or "").strip().upper()
            if action == "NEED_TOOL":
                request = _normalize_tool_request(decision.get("tool_request"))
                if not request:
                    state.failed_attempts.append({"reason": "工具请求缺少工具名或完整参数。"})
                    continue
                result = _execute_tool(request, state, tool_executor)
                evidence = {"request": request, "result": result}
                state.tool_evidence.append(evidence)
                state.trace.append(
                    {"event": "tool_executed", "local_step_id": local_step["id"], **evidence}
                )
                continue

            if action == "CANDIDATE":
                candidate = str(decision.get("candidate") or "").strip()
                verdict = _verify_candidate(
                    candidate=candidate,
                    state=state,
                    verifier=verifier,
                    client=client,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    chat_kwargs=common_chat_kwargs,
                )
                state.trace.append(
                    {
                        "event": "local_candidate_verified",
                        "local_step_id": local_step["id"],
                        "candidate": candidate,
                        "verdict": verdict,
                    }
                )
                if verdict.get("passed") is True:
                    state.verified_local_results.append(
                        {
                            "id": local_step["id"],
                            "goal": local_step["goal"],
                            "result": candidate,
                            "verification": verdict,
                        }
                    )
                    completed = True
                    break
                state.failed_attempts.append(
                    {"candidate": candidate, "reason": str(verdict.get("reason") or "验证未通过。")}
                )
                continue

            if action == "BLOCKED":
                return _blocked_result(
                    state,
                    f"局部子步骤 {local_step['id']} 阻塞：{decision.get('reason') or '未说明原因。'}",
                )

            state.failed_attempts.append({"reason": f"未知动作：{action or '空'}"})

        if not completed:
            return _blocked_result(
                state,
                f"局部子步骤 {local_step['id']} 达到最大轮数，仍未得到已验证结论。",
            )

    state.phase = "integrating"
    state.trace.append({"event": "local_execution_completed"})
    integration_payload = {
        "current_step": state.current_step,
        "expected_output": state.expected_output,
        "verified_local_results": list(state.verified_local_results),
    }
    integration = _request_tool_call(
        client=client,
        system_prompt=LOCAL_INTEGRATE_PROMPT,
        payload=integration_payload,
        tool=LOCAL_INTEGRATION_TOOL,
        tool_name="submit_local_integration",
        temperature=temperature,
        max_tokens=max_tokens,
        chat_kwargs=common_chat_kwargs,
        state=state,
        event="local_integration_requested",
    )
    result = str(integration.get("result") or "").strip()
    if not result:
        return _blocked_result(state, "所有局部子步骤已完成，但未能整合出当前步骤结果。")

    final_verdict = _verify_candidate(
        candidate=result,
        state=state,
        verifier=verifier,
        client=client,
        temperature=temperature,
        max_tokens=max_tokens,
        chat_kwargs=common_chat_kwargs,
        integration=True,
    )
    state.trace.append({"event": "local_result_verified", "result": result, "verdict": final_verdict})
    if final_verdict.get("passed") is not True:
        return _blocked_result(
            state,
            f"局部整合结果未通过验证：{final_verdict.get('reason') or '未说明原因。'}",
        )

    state.phase = "completed"
    return {
        "status": "completed",
        "step_id": state.step_id,
        "result": result,
        "verdict": final_verdict,
        "local_plan": list(state.local_plan),
        "verified_local_results": list(state.verified_local_results),
        "trace": list(state.trace),
        "state": state.to_dict(),
    }


def build_step_loop_prompt(state: StepLoopState) -> str:
    """保留公开辅助函数：返回当前局部子步骤的结构化上下文。"""

    return json.dumps(state.solving_payload(), ensure_ascii=False, indent=2)


def parse_loop_decision(response: Any, tool_name: str = "submit_local_step_decision") -> JsonDict:
    """从官方客户端响应中解析指定原生工具调用。"""

    try:
        choices = getattr(response, "choices", None) or []
        message = getattr(choices[0], "message", None) if choices else None
        calls = getattr(message, "tool_calls", None) or []
        for call in calls:
            function = getattr(call, "function", None)
            if str(getattr(function, "name", "") or "") != tool_name:
                continue
            arguments = getattr(function, "arguments", "") or "{}"
            parsed = json.loads(arguments) if isinstance(arguments, str) else arguments
            return parsed if isinstance(parsed, dict) else {}
    except (AttributeError, IndexError, TypeError, json.JSONDecodeError):
        return {}
    return {}


def _request_plan(
    *, client: Any, system_prompt: str, payload: JsonDict, temperature: float,
    max_tokens: int, chat_kwargs: JsonDict, state: StepLoopState,
) -> JsonDict:
    request = dict(chat_kwargs)
    request.update({
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False, indent=2)},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    })
    try:
        response = client.chat(**request)
    except Exception as exc:
        state.trace.append({"event": "local_plan_requested", "status": "failed", "error_type": type(exc).__name__, "message": str(exc)})
        return {}
    content = _response_content(response)
    parsed = _parse_json_like(content)
    state.trace.append({"event": "local_plan_requested", "status": "received" if isinstance(parsed, dict) else "invalid_response"})
    return parsed if isinstance(parsed, dict) else {}


def _response_content(response: Any) -> str:
    try:
        choices = getattr(response, "choices", None) or []
        if choices:
            return str(getattr(getattr(choices[0], "message", None), "content", "") or "")
    except Exception:
        pass
    return str(getattr(response, "content", "") or "")


def _parse_json_like(text: str) -> Any:
    raw = str(text or "").strip()
    if raw.startswith("```"):
        raw = raw.strip("`").strip()
        if raw.lower().startswith("json"):
            raw = raw[4:].strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}")
        if 0 <= start < end:
            try:
                return json.loads(raw[start:end + 1])
            except json.JSONDecodeError:
                return {}
    return {}


def _request_tool_call(
    *,
    client: Any,
    system_prompt: str,
    payload: JsonDict,
    tool: JsonDict,
    tool_name: str,
    temperature: float,
    max_tokens: int,
    chat_kwargs: JsonDict,
    state: StepLoopState,
    event: str,
) -> JsonDict:
    request = dict(chat_kwargs)
    request.update(
        {
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False, indent=2)},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "tools": [tool],
        }
    )
    try:
        response = client.chat(**request)
    except Exception as exc:  # 一次模型传输失败不能让外部主流程崩溃。
        state.trace.append(
            {"event": event, "status": "failed", "error_type": type(exc).__name__, "message": str(exc)}
        )
        return {}
    parsed = parse_loop_decision(response, tool_name)
    state.trace.append({"event": event, "status": "received" if parsed else "invalid_response"})
    return parsed


def _normalize_plan(plan: Any) -> tuple[list[JsonDict], str]:
    if not isinstance(plan, dict) or not isinstance(plan.get("substeps"), list):
        return [], "缺少 substeps。"
    raw_steps = plan["substeps"]
    if not 1 <= len(raw_steps) <= 6:
        return [], "局部子步骤数量必须在 1 到 6 之间。"

    normalized: list[JsonDict] = []
    seen: set[str] = set()
    for index, raw in enumerate(raw_steps, start=1):
        if not isinstance(raw, dict):
            return [], f"第 {index} 个局部子步骤不是对象。"
        step_id = str(raw.get("id") or f"L{index}").strip()
        goal = str(raw.get("goal") or "").strip()
        expected = str(raw.get("expected_output") or "").strip()
        dependencies = raw.get("depends_on") or []
        if not step_id or step_id in seen:
            return [], f"局部子步骤编号 {step_id!r} 为空或重复。"
        task = str(raw.get("task") or "").strip()
        objective = str(raw.get("objective") or "").strip()
        deliverable = str(raw.get("deliverable") or "").strip()
        forbidden_scope = raw.get("forbidden_scope") or []
        success_criteria = raw.get("success_criteria") or []
        output_format = str(raw.get("output_format") or "").strip()
        allow_final_answer = raw.get("allow_final_answer") is True
        if not task or not objective or not deliverable:
            return [], f"局部子步骤 {step_id} 缺少 task、objective 或 deliverable。"
        if not isinstance(forbidden_scope, list) or not isinstance(success_criteria, list):
            return [], f"局部子步骤 {step_id} 的边界或验收条件不是列表。"
        if not success_criteria:
            return [], f"局部子步骤 {step_id} 没有具体验收条件。"
        goal = objective
        expected = deliverable
        if not isinstance(dependencies, list) or any(str(dep) not in seen for dep in dependencies):
            return [], f"局部子步骤 {step_id} 依赖了尚未完成或不存在的步骤。"
        normalized.append(
            {
                "id": step_id,
                "task": task,
                "goal": goal,
                "objective": objective,
                "deliverable": deliverable,
                "expected_output": expected,
                "forbidden_scope": [str(x).strip() for x in forbidden_scope if str(x).strip()],
                "success_criteria": [str(x).strip() for x in success_criteria if str(x).strip()],
                "allow_final_answer": allow_final_answer,
                "output_format": output_format,
                "depends_on": [str(x) for x in dependencies],
            }
        )
        seen.add(step_id)
    if any(item.get("allow_final_answer") is True for item in normalized[:-1]):
        return [], "只有最后一个局部子步骤可以 allow_final_answer=true。"
    if normalized[-1].get("allow_final_answer") is not True:
        return [], "最后一个局部子步骤必须 allow_final_answer=true，负责整合当前步骤。"
    return normalized, ""


def _dependency_results(state: StepLoopState, active_id: str) -> list[JsonDict]:
    dependencies = set(state.active_local_step.get("depends_on") or [])
    if not dependencies:
        return []
    return [item for item in state.verified_local_results if item.get("id") in dependencies]


def _normalize_tool_request(value: Any) -> JsonDict:
    if not isinstance(value, dict):
        return {}
    name = str(value.get("tool_name") or "").strip()
    arguments = value.get("arguments")
    if not name or not isinstance(arguments, dict):
        return {}
    return {"tool_name": name, "arguments": dict(arguments)}


def _execute_tool(
    request: JsonDict,
    state: StepLoopState,
    executor: ToolExecutor | None,
) -> JsonDict:
    if executor is None:
        return {"success": False, "reason": "当前局部循环没有配置工具执行器。"}
    try:
        result = executor(request, state)
    except Exception as exc:
        return {"success": False, "reason": f"工具执行失败：{type(exc).__name__}: {exc}"}
    if not isinstance(result, dict):
        return {"success": False, "reason": "工具执行器返回值不是字典。"}
    return result


def _verify_candidate(
    *,
    candidate: str,
    state: StepLoopState,
    verifier: Verifier | None,
    client: Any,
    temperature: float,
    max_tokens: int,
    chat_kwargs: JsonDict,
    integration: bool = False,
) -> JsonDict:
    if not candidate:
        return {"passed": False, "reason": "候选内容为空。"}
    if verifier is not None:
        try:
            verdict = verifier(candidate, state)
        except Exception as exc:
            return {"passed": False, "reason": f"外部验证器失败：{type(exc).__name__}: {exc}"}
        return verdict if isinstance(verdict, dict) else {"passed": False, "reason": "验证器返回值不是字典。"}

    target = (
        {"goal": state.current_step, "expected_output": state.expected_output}
        if integration
        else dict(state.active_local_step)
    )
    payload = {
        "target": target,
        "available_conditions": list(state.available_conditions),
        "verified_dependencies": _dependency_results(state, str(state.active_local_step.get("id") or "")),
        "candidate": candidate,
    }
    verdict = _request_tool_call(
        client=client,
        system_prompt=LOCAL_VERIFY_PROMPT,
        payload=payload,
        tool=LOCAL_VERDICT_TOOL,
        tool_name="submit_local_verdict",
        temperature=temperature,
        max_tokens=max_tokens,
        chat_kwargs=chat_kwargs,
        state=state,
        event="local_verification_requested",
    )
    if not isinstance(verdict.get("passed"), bool):
        return {"passed": False, "reason": "局部验证器未返回有效布尔结论。"}
    return verdict


def _blocked_result(state: StepLoopState, reason: str) -> JsonDict:
    return {
        "status": "blocked",
        "step_id": state.step_id,
        "reason": str(reason or "").strip(),
        "local_plan": list(state.local_plan),
        "verified_local_results": list(state.verified_local_results),
        "trace": list(state.trace),
        "state": state.to_dict(),
    }


__all__ = [
    "LOCAL_DECISION_TOOL",
    "LOCAL_INTEGRATION_TOOL",
    "LOCAL_VERDICT_TOOL",
    "StepLoopState",
    "agentloop",
    "build_step_loop_prompt",
    "parse_loop_decision",
]
