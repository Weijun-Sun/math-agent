"""面向公开求解诊断的中文展示辅助模块。

内部工作流键保持稳定的机器标识；本模块是求解后将其转换为人类可读中文的唯一边界。
"""

from __future__ import annotations

import re
from typing import Any, Dict


EVENT_LABELS: dict[str, str] = {
    "problem_received": "收到题目",
    "problem_understood": "题意解析完成",
    "state_committed": "状态写入完成",
    "workflow_selected": "解题流程已选择",
    "route_selected": "能力路由完成",
    "route_disabled": "能力路由已关闭",
    "context_assembled": "技能上下文已装载",
    "planning_skipped": "已跳过解题规划",
    "plan_created": "解题计划已创建",
    "accepted_plan_restored": "已恢复可用计划",
    "plan_step_selected": "已选择计划步骤",
    "action_proposed": "已提出求解动作",
    "proof_action_proposed": "已提出证明动作",
    "action_rejected": "求解动作被拒绝",
    "tools_executed": "工具执行完成",
    "plan_step_committed": "计划步骤已提交",
    "step_commit_failed": "计划步骤提交失败",
    "step_verification_passed": "步骤检查通过",
    "step_verification_failed": "步骤检查失败",
    "step_verification_rejected": "步骤结果被拒绝",
    "step_verification_incomplete": "步骤结果不完整",
    "step_verification_uncertain": "步骤结果不确定",
    "final_verification_passed": "整题检查通过",
    "final_verification_failed": "整题检查失败",
    "integration_completed": "答案整合完成",
    "integration_failed": "答案整合失败",
    "answer_compiled": "答案编译完成",
    "answer_formatted": "答案整理完成",
    "answer_finalized": "最终答案已生成",
    "answer_unavailable": "没有可提交答案",
    "proof_prechecked": "证明预检完成",
    "proof_finalized": "最终证明已生成",
    "proof_finalization_rejected": "最终证明被拒绝",
    "proof_recovery_selected": "已选择证明恢复路线",
    "recovery_selected": "已选择恢复路线",
    "proof_route_adjusted": "证明能力路由已调整",
    "route_adjusted": "能力路由已调整",
    "checkpoint_restored": "已从检查点恢复",
    "workflow_failed": "解题流程异常终止",
    "solve_started": "开始解题",
    "solve_finished": "解题完成",
    "item_timeout": "单题执行超时",
    "item_timeout_failed": "超时清理失败",
    "runner_failed": "本地运行器执行失败",
}


STEP_LABELS: dict[str, str] = {
    "input": "题目输入",
    "extract": "题意抽取",
    "workflow_select": "流程选择",
    "route": "能力路由",
    "context": "技能上下文装载",
    "plan": "解题规划",
    "select_step": "步骤选择",
    "reason": "分步推理",
    "proof_reason": "证明推理",
    "execute": "工具执行",
    "commit_step": "步骤提交",
    "verify_step": "步骤检查",
    "verify_complete": "整题检查",
    "integrate": "答案整合",
    "format_answer": "答案整理",
    "finalize": "答案终结",
    "proof_finalize": "证明终结",
    "proof_precheck": "证明预检",
    "recover": "异常恢复",
    "proof_recover": "证明异常恢复",
    "reroute": "重新路由",
    "proof_reroute": "证明重新路由",
    "workflow": "解题流程",
    "graph_error": "流程异常处理",
    "runner": "本地运行器",
}


FIELD_LABELS: dict[str, str] = {
    "event_id": "事件编号",
    "step": "步骤",
    "event_type": "事件类型",
    "content": "详情",
    "value": "值",
    "idx": "题目编号",
    "problem": "题目",
    "problem_id": "题目标识",
    "run_id": "运行标识",
    "session_id": "会话标识",
    "subject": "所属学科",
    "problem": "完整待求解问题",
    "subfield_candidates": "候选子领域",
    "target": "求解目标",
    "answer_type": "答案类型",
    "parse_ok": "解析是否成功",
    "parse_error": "解析错误",
    "workflow": "解题流程",
    "subject": "学科",
    "subfield": "子领域",
    "methods": "候选方法",
    "tools": "可用工具",
    "task_type": "任务类型",
    "skill_name": "技能名称",
    "reference_files": "参考文件",
    "verifier_profile": "检查配置",
    "skill_confidence": "技能匹配置信度",
    "secondary_domains": "次要领域",
    "skill_review_required": "是否需要复核技能",
    "skill_candidates": "候选技能",
    "skill_routing_method": "技能路由方式",
    "skill_routing_reason": "技能路由依据",
    "skill_topic": "技能主题",
    "skill_topic_candidates": "候选技能主题",
    "skill_retrieval_candidates": "技能检索候选",
    "skill_routing_trace": "技能路由过程",
    "derived_skill": "派生技能",
    "derived_skill_candidates": "候选派生技能",
    "derived_routing_method": "派生技能路由方式",
    "derived_routing_reason": "派生技能路由依据",
    "safety_constraint_count": "安全约束数量",
    "round": "推理轮次",
    "action": "求解动作",
    "tool_call_count": "工具调用数量",
    "conclusion_count": "结论数量",
    "proof_part_count": "证明部分数量",
    "proof_cycle_phase": "证明循环阶段",
    "error_code": "错误代码",
    "error_type": "错误类型",
    "error": "错误信息",
    "message": "提示信息",
    "retryable": "是否可重试",
    "request_id": "调用编号",
    "tool_call_id": "工具调用编号",
    "tool_name": "工具名称",
    "arguments": "调用参数",
    "requests": "工具请求",
    "results": "工具结果",
    "status": "状态",
    "result": "结果",
    "result_status": "结果状态",
    "round_id": "推理轮次",
    "source": "来源",
    "success": "是否成功",
    "part_count": "答案部分数量",
    "answer": "答案",
    "final_answer": "最终答案",
    "answer_available": "答案是否可用",
    "answer_valid": "答案是否有效",
    "format_valid": "格式是否有效",
    "verification_status": "检查状态",
    "verification_type": "检查方式",
    "conclusions_count": "结论数量",
    "failure_count": "失败次数",
    "issues": "发现的问题",
    "warnings": "警告",
    "repair_hint": "修复提示",
    "reason": "原因",
    "reason_type": "原因类型",
    "recovery_action": "恢复动作",
    "decision": "决策",
    "step_id": "计划步骤编号",
    "plan_id": "计划编号",
    "plan_version": "计划版本",
    "step_count": "计划步骤数量",
    "strategy": "解题策略",
    "planner_attempt_count": "规划尝试次数",
    "critic_llm_enabled": "是否启用计划审查模型",
    "review_mode": "审查方式",
    "current_phase": "当前阶段",
    "attempt": "尝试次数",
    "pending_write_count": "待写入数量",
    "graph_version_before": "恢复前图版本",
    "graph_version_after": "恢复后图版本",
    "state_summary": "状态摘要",
    "elapsed_seconds": "耗时秒数",
    "timeout_seconds": "超时秒数",
    "cleanup_grace_seconds": "清理宽限秒数",
    "completion_reason": "结束原因",
    "output_file": "输出文件",
    "passed": "是否通过",
    "deterministic": "确定性检查",
    "gate": "检查门禁",
    "blockers": "阻塞原因",
    "unresolved_obligation_count": "未完成义务数量",
    "protocol_repair_attempted": "是否尝试协议修复",
    "deterministic_artifact_recovery": "是否恢复步骤产物",
    "initial_protocol_error": "初始协议错误",
    "recoverable": "是否可恢复",
    "suggested_action": "建议动作",
    "details": "错误详情",
    "validation_layer": "校验层级",
    "increments_math_failure": "是否计入数学失败",
    "affects_math_state": "是否影响数学状态",
    "replan_allowed": "是否允许重新规划",
    "confidence": "置信度",
    "method": "方法",
    "solution_summary": "解题摘要",
    "learning_hint": "检查建议",
    "checks": "检查记录",
    "engine": "执行引擎",
    "metadata": "附加信息",
    "policy_status": "结果状态",
    "policy_method": "生成方式",
    "policy_confidence": "结果置信度",
    "compiler_artifact": "答案编译结果",
    "calculation_task": "具体计算任务",
    "verified_input_data": "已确认输入数据",
    "required_output": "要求返回的计算产物",
    "execution_constraints": "执行限制",
    "code_summary": "代码执行摘要",
    "stdout": "程序标准输出",
    "purpose": "计算目的",
    "goal": "步骤目标",
    "dependencies": "依赖步骤",
    "attempt_id": "步骤尝试编号",
    "artifact_id": "步骤产物编号",
    "artifact_ids": "步骤产物编号",
    "current_artifact_ids": "当前步骤产物编号",
    "historical_artifact_count": "历史步骤产物数量",
    "planning_decision": "规划决策",
    "used_replans": "已重新规划次数",
    "max_replans": "最大重新规划次数",
    "planner_response_length": "规划响应长度",
    "planner_response_preview": "规划响应预览",
    "partial_progress": "是否取得部分进展",
    "verified_fact_ids": "已验证事实编号",
    "committed_fact_ids": "已提交事实编号",
    "root_obligations": "根目标义务",
    "unresolved_obligations": "未完成义务",
    "candidate_count": "候选答案数量",
    "selected_candidate_id": "选中候选答案编号",
    "node": "工作流节点",
    "version": "版本",
    "graph_version": "状态图版本",
    "changed_keys": "发生变化的内部状态",
    "parsed_subject": "解析后的所属学科",
    "latest_subject": "最近路由学科",
    "latest_subfield": "最近路由子领域",
    "route_count": "路由次数",
    "skill_context_loaded": "是否已装载技能上下文",
    "attempt_count": "求解尝试数量",
    "candidate_pool_count": "候选答案数量",
    "error_count": "累计错误数量",
    "hard_constraints_count": "硬约束数量",
    "has_verified_solution": "是否已有验证结果",
    "best_observed_candidate_id": "当前最佳候选编号",
    "active_tools_count": "当前可用工具数量",
    "verified_conclusions_count": "已验证结论数量",
    "failed_conclusions_count": "失败结论数量",
    "verification_report": "检查报告",
    "budgets": "剩余预算",
    "reroutes": "剩余重新路由次数",
    "policy_action": "当前求解动作",
    "current_strategy": "当前策略",
    "failed_strategies_count": "失败策略数量",
    "proof_obligations_count": "证明义务数量",
    "tool_feedback_count": "工具反馈数量",
}


STATUS_LABELS: dict[str, str] = {
    "success": "成功",
    "failed": "失败",
    "failure": "失败",
    "passed": "通过",
    "rejected": "已拒绝",
    "pending": "等待处理",
    "active": "处理中",
    "completed": "已完成",
    "blocked": "受阻",
    "incomplete": "不完整",
    "uncertain": "不确定",
    "verified": "已验证",
    "usable": "可使用",
    "working": "工作结论",
    "formatted": "已整理",
    "unavailable": "不可用",
    "disabled": "已关闭",
    "enabled": "已启用",
    "none": "无",
    "unknown": "未知",
    "deferred": "已延后",
    "llm_returned": "模型已返回",
    "answer_unavailable": "答案不可用",
}


ACTION_LABELS: dict[str, str] = {
    "call_tools": "调用工具",
    "submit_step_result": "提交当前步骤结果",
    "submit_answer": "提交最终答案",
    "request_reroute": "请求重新路由",
    "stop": "停止当前动作",
    "advance": "进入下一步骤",
    "integrate": "整合答案",
    "finalize": "生成最终结果",
    "finalize_unverified": "以未验证状态结束",
    "replan": "重新规划",
    "retry": "重试",
    "repair_action_request": "修复动作请求",
    "retry_current_step_without_committing_artifact": "重试当前步骤且不提交错误产物",
    "choose an allowed action": "选择当前允许的动作",
    "reduce_tool_calls": "减少本轮工具调用数量",
    "deterministic_runtime_recovery": "执行确定性运行恢复",
}


WORKFLOW_LABELS = {"general": "通用求解流程", "proof": "证明求解流程"}


SOURCE_LABELS = {
    "reason": "主推理模型",
    "proof_reason": "证明推理模型",
    "answer_formatter": "答案整理器",
    "formatted_answer": "已整理答案",
    "formatted_proof": "已整理证明",
    "verified_conclusions": "已验证结论",
    "verified_proof": "已验证证明",
    "best_effort_answer": "当前最佳答案",
    "best_available_candidate": "当前最佳候选答案",
    "answer_unavailable": "无可用答案",
    "node_boundary": "节点提交边界",
}


VERIFICATION_LABELS = {
    "deterministic_nonempty": "确定性非空检查",
    "consistency_check": "一致性检查",
    "none": "未启用独立检查器",
}


TASK_TYPE_LABELS = {
    "compute": "计算",
    "prove": "证明",
    "derive": "推导",
    "construct": "构造",
    "counterexample": "反例构造",
    "classify": "分类判断",
    "bound": "界的估计",
    "numeric": "数值答案",
    "expression": "表达式答案",
    "proof": "证明答案",
}


METHOD_LABELS = {
    "llm_generate_verify": "模型推理与结果检查",
    "answer_formatter": "答案整理器",
    "proof_workflow": "证明求解流程",
}


ERROR_CODE_LABELS: dict[str, str] = {
    "WORKFLOW_ERROR": "解题流程执行错误",
    "TOOL_NOT_FOUND": "工具不存在",
    "TOOL_NOT_ACTIVE": "工具当前不可用",
    "TOOL_EXECUTION_FAILED": "工具执行失败",
    "INVALID_ARGUMENTS": "调用参数无效",
    "PROTOCOL_PARSE_ERROR": "动作协议解析失败",
    "SCHEMA_VALIDATION_FAILED": "数据结构校验失败",
    "INVALID_ACTION": "求解动作无效",
    "ACTION_NOT_ALLOWED": "当前阶段不允许该动作",
    "TOOL_EVIDENCE_INVALID": "工具证据无效",
    "DEPENDENCY_INVALID": "步骤依赖无效",
    "BUDGET_EXHAUSTED": "调用预算已耗尽",
    "HARNESS_INVARIANT_VIOLATION": "运行状态约束被破坏",
    "ITEM_TIMEOUT": "单题执行超时",
    "PLAN_RESPONSE_TRUNCATED": "规划响应被截断",
    "NO_MATERIAL_PLAN_CHANGE": "重新规划没有实质变化",
    "RESOURCE_NOT_FOUND": "所需资源不存在",
    "TOOL_RESULT_MISSING": "工具结果缺失",
    "TOOL_DUPLICATE_FAILED_REQUEST": "重复提交已失败的工具请求",
    "TOOL_EVIDENCE_INVALID": "工具证据无效",
    "EVIDENCE_NOT_COMMITTED": "证据尚未提交",
    "MISSING_REQUIRED_EVIDENCE": "缺少必要证据",
    "CONCLUSION_DEPENDENCY_FAILED": "结论依赖不成立",
    "CONCLUSION_VERIFICATION_FAILED": "结论检查失败",
    "REROUTE_REQUIRED": "需要重新路由",
    "FINALIZATION_REJECTED": "最终结果被拒绝",
    "OUTPUT_SCHEMA_VIOLATION": "输出结构不符合要求",
    "STALE_GRAPH_VERSION": "状态图版本已经过期",
    "API_ERROR": "模型接口调用错误",
    "TRANSPORT_ERROR": "模型通信错误",
    "STALE_RESULT": "结果已经过期",
    "MATERIALIZATION_ERROR": "工具结果落盘失败",
    "RUNTIME_ERROR": "运行时错误",
    "MODEL_REQUEST_FAILED": "模型请求失败",
}


EXCEPTION_LABELS = {
    "NameError": "名称未定义错误",
    "TypeError": "类型错误",
    "ValueError": "数值或参数错误",
    "RuntimeError": "运行时错误",
    "KeyError": "字段缺失错误",
    "AttributeError": "属性缺失错误",
    "TimeoutError": "超时错误",
    "ConnectionError": "连接错误",
    "ToolTransactionInvariantError": "工具事务完整性错误",
}


VALIDATION_LAYER_LABELS = {
    "schema": "数据结构校验层",
    "state": "运行状态校验层",
    "semantic": "语义引用校验层",
}


def localize_trace_event(
    item: Dict[str, Any], compact_content: Dict[str, Any]
) -> Dict[str, Any]:
    """把一个内部事件渲染为中文诊断记录。"""

    event_type = str(item.get("event_type") or "")
    return {
        "事件编号": item.get("event_id", ""),
        "步骤": localize_step(str(item.get("step") or item.get("node") or "")),
        "事件类型": EVENT_LABELS.get(event_type, _unknown_identifier("事件", event_type)),
        "详情": localize_public_data(compact_content),
    }


def localize_public_data(value: Any, *, parent_key: str = "") -> Any:
    """递归翻译诊断字段名和有限状态值。"""

    if isinstance(value, dict):
        localized: dict[str, Any] = {}
        for raw_key, raw_value in value.items():
            key = str(raw_key)
            label = FIELD_LABELS.get(key, _unknown_identifier("字段", key))
            localized[label] = localize_public_data(raw_value, parent_key=key)
        return localized
    if isinstance(value, list):
        return [localize_public_data(item, parent_key=parent_key) for item in value]
    if isinstance(value, tuple):
        return [localize_public_data(item, parent_key=parent_key) for item in value]
    if isinstance(value, bool):
        return "是" if value else "否"
    if not isinstance(value, str):
        return value
    return _localize_text_value(value, parent_key=parent_key)


def restore_protocol_field_names(value: Any) -> Any:
    """恢复英文协议字段名，同时保留中文步骤和值。"""

    reverse_labels = {str(label): key for key, label in FIELD_LABELS.items()}
    if isinstance(value, dict):
        restored: dict[str, Any] = {}
        for raw_key, raw_value in value.items():
            key = reverse_labels.get(str(raw_key), str(raw_key))
            restored[key] = restore_protocol_field_names(raw_value)
        return restored
    if isinstance(value, list):
        return [restore_protocol_field_names(item) for item in value]
    return value


def build_public_result_summary(result: Any) -> dict[str, Any]:
    """只返回便于人工审查的小型结果摘要。"""

    data = result if isinstance(result, dict) else {}
    summary: dict[str, Any] = {
        "最终答案": str(data.get("final_answer") or data.get("answer") or "UNKNOWN"),
        "来源": _localize_text_value(str(data.get("source") or "unknown"), parent_key="source"),
    }
    optional = (
        ("subject", "学科"),
        ("subfield", "子领域"),
        ("policy_status", "结果状态"),
        ("policy_method", "生成方式"),
        ("method", "方法"),
        ("policy_confidence", "结果置信度"),
        ("confidence", "置信度"),
        ("conclusions_count", "结论数量"),
        ("solution_summary", "解题摘要"),
        ("learning_hint", "检查建议"),
    )
    for key, label in optional:
        value = data.get(key)
        if value in (None, "", [], {}):
            continue
        summary[label] = localize_public_data(value, parent_key=key)
    return restore_protocol_field_names(summary)


def localize_step(step: str) -> str:
    normalized = str(step or "").strip()
    if normalized in STEP_LABELS:
        return STEP_LABELS[normalized]
    match = re.fullmatch(r"proof_reason_(\d+)", normalized)
    if match:
        return f"证明推理第 {match.group(1)} 轮"
    match = re.fullmatch(r"step_(\d+)", normalized)
    if match:
        return f"计划步骤 {match.group(1)}"
    return _unknown_identifier("内部步骤", normalized)


def _localize_text_value(value: str, *, parent_key: str) -> str:
    text = str(value or "")
    normalized = text.strip()
    lowered = normalized.casefold()
    if parent_key in {"error_code", "completion_reason"}:
        return _error_code_label(normalized)
    if parent_key in {"error_type", "reason_type"}:
        return _error_type_label(normalized)
    if parent_key in {"error", "message", "parse_error", "repair_hint"}:
        return _translate_error_text(normalized)
    if parent_key in {
        "status",
        "result_status",
        "verification_status",
        "policy_status",
    }:
        return STATUS_LABELS.get(lowered, normalized)
    if parent_key in {"action", "decision", "recovery_action"}:
        return ACTION_LABELS.get(lowered, normalized)
    if parent_key == "suggested_action":
        return ACTION_LABELS.get(lowered, normalized)
    if parent_key == "workflow":
        return WORKFLOW_LABELS.get(lowered, normalized)
    if parent_key == "source":
        return SOURCE_LABELS.get(lowered, normalized)
    if parent_key in {"verification_type", "review_mode"}:
        return VERIFICATION_LABELS.get(lowered, normalized)
    if parent_key in {"task_type", "answer_type"}:
        return TASK_TYPE_LABELS.get(lowered, normalized)
    if parent_key in {"method", "policy_method"}:
        return METHOD_LABELS.get(lowered, normalized)
    if parent_key in {"subject", "subfield", "latest_subject", "latest_subfield"}:
        return "通用或尚未分类" if lowered == "general" else normalized
    if parent_key == "validation_layer":
        return VALIDATION_LAYER_LABELS.get(lowered, normalized)
    return text


def _error_code_label(code: str) -> str:
    normalized = str(code or "").strip().upper()
    if not normalized:
        return ""
    return ERROR_CODE_LABELS.get(normalized, "未分类系统错误")


def _error_type_label(error_type: str) -> str:
    normalized = str(error_type or "").strip()
    if not normalized:
        return ""
    if normalized in EXCEPTION_LABELS:
        return EXCEPTION_LABELS[normalized]
    code = normalized.upper()
    if code in ERROR_CODE_LABELS:
        return _error_code_label(code)
    return "未分类错误类型"


def _translate_error_text(text: str) -> str:
    if not text:
        return ""

    normalized = str(text or "").strip()
    lowered = normalized.casefold()

    if "classifiedrequesterror" in lowered and "cancelled by its watchdog" in lowered:
        return "请求超时：当前题目的总运行时间已用尽，解题流程被超时监控器取消。"
    if "the current problem was cancelled by its watchdog" in lowered:
        return "当前题目的总运行时间已用尽，解题流程被超时监控器取消。"
    if "request timed out" in lowered or "apitimeouterror" in lowered:
        return "模型请求超时。"
    if "rate limit" in lowered or "request too frequent" in lowered:
        return "模型接口限流，请求过于频繁。"

    if lowered.startswith("timeout:"):
        detail = normalized.split(":", 1)[1].strip()
        translated = _translate_error_text(detail)
        return f"请求超时：{translated}" if translated and translated != detail else "请求超时。"

    for exception_name, chinese_name in EXCEPTION_LABELS.items():
        prefix = f"{exception_name}:"
        if normalized.startswith(prefix):
            detail = normalized[len(prefix) :].strip()
            translated = _translate_error_text(detail) if detail else ""
            return f"{chinese_name}：{translated or detail}"

    fixed = {
        "Workflow execution failed.": "解题流程执行失败。",
        "No staged plan is available.": "当前没有可用的分步计划。",
        "Not all plan steps are completed.": "仍有计划步骤尚未完成。",
        "No usable step result is available.": "没有可使用的步骤结果。",
    }
    return fixed.get(normalized, normalized)

def _unknown_identifier(kind: str, value: str) -> str:
    normalized = str(value or "").strip()
    return f"{kind}（{normalized}）" if normalized else kind


__all__ = [
    "EVENT_LABELS",
    "FIELD_LABELS",
    "build_public_result_summary",
    "localize_public_data",
    "localize_step",
    "localize_trace_event",
]
