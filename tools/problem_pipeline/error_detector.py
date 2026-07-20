"""错误检测核心模块：12 类错误分类 + suspected_error 检测。

按优先级链逐一检查，第一个命中的类型即为最终归因。
优先级：runtime → data → route → subfield → rule_missing → rule_not_triggered
→ rule_error → parse → extract → format → verify → model_reasoning（兜底）。

关键设计决策：
- subject 中英文混用：用 normalize_problem_type() 归一化后再比较
- suspected_error 物理分离：无标准答案时单独检测，不混入已确认错题集
- 复用 build_ledger 的 trace_events / trace_content / trace_contents_prefix
- 复用 answer_check 的 answers_match / extract_answer / AnswerCheckResult
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from agent_core.answer_check import AnswerCheckResult, answers_match, extract_answer
from agent_core.router_taxonomy import (
    classify_subfield,
    normalize_problem_type,
    rule_priority_for_subfield,
)
from agent_core.rule_solvers import RULE_CATALOG
from tools.evaluation.build_ledger import (
    trace_content,
    trace_contents_prefix,
    trace_events,
)
from tools.evaluation.eval_sample import load_output
from tools.problem_pipeline.normalize import (
    compute_content_hash,
    normalize_subject,
    normalize_subfield,
)
from tools.problem_pipeline.schemas import (
    CONFIRMED_ERROR_TYPES,
    CorrectCase,
    ErrorCase,
    RouteMismatch,
    SuspectedError,
)


# ============================================================
# 检测上下文
# ============================================================

@dataclass
class _DetectionContext:
    """错误检测上下文，持有 classify_error 提取的所有 trace 数据。"""

    item: dict[str, Any]
    output: dict[str, Any] | None
    trace: list[dict[str, Any]]
    meta_route: dict[str, Any] = field(default_factory=dict)
    extract_agent: dict[str, Any] = field(default_factory=dict)
    rule_solver: dict[str, Any] = field(default_factory=dict)
    selected: dict[str, Any] = field(default_factory=dict)
    finalize: dict[str, Any] = field(default_factory=dict)
    policy_calls: list[dict[str, Any]] = field(default_factory=list)
    verifier_calls: list[dict[str, Any]] = field(default_factory=list)
    check: AnswerCheckResult | None = None
    expected: str = ""
    final_response: str = ""
    normalized_subject: str = "general"
    expected_subfield: str = "general"
    problem_id: str = ""
    problem_text: str = ""


def _build_error_case(
    ctx: _DetectionContext,
    failure_type: str,
    failure_stage: str,
    failure_reason: str,
    evidence: dict[str, Any],
    confidence: float,
) -> ErrorCase:
    """从上下文和检测结果构建完整的 ErrorCase。"""
    prediction = ""
    if ctx.check is not None:
        prediction = ctx.check.extracted_answer
    elif ctx.final_response:
        prediction = extract_answer(ctx.final_response)
    return ErrorCase(
        problem_id=ctx.problem_id,
        expected=ctx.expected,
        prediction=prediction,
        subject=ctx.normalized_subject,
        subfield=ctx.expected_subfield,
        route_subject=ctx.meta_route.get("subject", ""),
        route_subfield=ctx.meta_route.get("subfield", ""),
        rule_name=ctx.rule_solver.get("rule", ""),
        failure_stage=failure_stage,
        failure_type=failure_type,
        failure_reason=failure_reason,
        evidence=evidence,
        confidence=confidence,
    )


# ============================================================
# 置信度计算
# ============================================================

def _compute_confidence(failure_type: str, evidence: dict[str, Any]) -> float:
    """根据错误类型和证据强度计算置信度。

    基础置信度按错误类型确定，证据字段越多越高。
    """
    base_confidence: dict[str, float] = {
        "runtime_error": 0.95,
        "data_error": 0.98,
        "route_error": 0.85,
        "subfield_error": 0.80,
        "rule_missing": 0.80,
        "rule_not_triggered": 0.85,
        "rule_error": 0.90,
        "parse_error": 0.75,
        "extract_error": 0.70,
        "format_error": 0.65,
        "verify_error": 0.75,
        "model_reasoning_error": 0.50,
    }
    base = base_confidence.get(failure_type, 0.5)
    # 证据字段越多，置信度越高（每个字段 +0.01，上限 +0.05）
    evidence_bonus = min(len(evidence) * 0.01, 0.05)
    return min(base + evidence_bonus, 1.0)


# ============================================================
# 12 类错误检测函数（按优先级链顺序）
# ============================================================

def _check_runtime_error(ctx: _DetectionContext) -> ErrorCase | None:
    """优先级 1: runtime_error — output.status == "error"。"""
    output = ctx.output
    if output is None:
        return None
    if output.get("status") != "error":
        return None
    error_info = output.get("error", {})
    if not isinstance(error_info, dict):
        error_info = {}
    evidence = {
        "error_type": error_info.get("type", ""),
        "error_message": error_info.get("message", ""),
    }
    confidence = _compute_confidence("runtime_error", evidence)
    return _build_error_case(
        ctx, "runtime_error", "runtime",
        f"运行时异常: {error_info.get('message', '未知错误')}",
        evidence, confidence,
    )


def _check_data_error(ctx: _DetectionContext) -> ErrorCase | None:
    """优先级 2: data_error — 输出缺失、题面缺失、数据未验证。"""
    item = ctx.item
    problem_text = item.get("problem", "")
    verification_status = item.get("verification_status", "verified")

    if ctx.output is None:
        evidence = {
            "missing_field": "output",
            "verification_status": verification_status,
        }
        confidence = _compute_confidence("data_error", evidence)
        return _build_error_case(
            ctx, "data_error", "data",
            "输出文件缺失",
            evidence, confidence,
        )

    if not problem_text:
        evidence = {
            "missing_field": "problem",
            "verification_status": verification_status,
        }
        confidence = _compute_confidence("data_error", evidence)
        return _build_error_case(
            ctx, "data_error", "data",
            "题面文本缺失",
            evidence, confidence,
        )

    return None


def _check_route_error(ctx: _DetectionContext) -> ErrorCase | None:
    """优先级 3: route_error — 归一化后的 subject 与 meta_route.subject 不一致。"""
    meta_route = ctx.meta_route
    route_subject = meta_route.get("subject", "")
    expected_subject = ctx.normalized_subject

    if not route_subject:
        return None
    if route_subject == expected_subject:
        return None

    evidence = {
        "trace_steps": ["meta_route"],
        "route_subject": route_subject,
        "expected_subject": expected_subject,
    }
    confidence = _compute_confidence("route_error", evidence)
    return _build_error_case(
        ctx, "route_error", "route",
        f"大类路由错误: 期望 {expected_subject}，实际路由到 {route_subject}",
        evidence, confidence,
    )


def _check_subfield_error(ctx: _DetectionContext) -> ErrorCase | None:
    """优先级 4: subfield_error — subject 正确但 subfield 不一致。"""
    meta_route = ctx.meta_route
    route_subfield = meta_route.get("subfield", "")
    expected_subfield = ctx.expected_subfield

    if not route_subfield:
        return None
    # subject 必须正确（已通过 route_error 检查）
    if route_subfield == expected_subfield:
        return None

    evidence = {
        "route_subfield": route_subfield,
        "expected_subfield": expected_subfield,
        "route_subject": meta_route.get("subject", ""),
    }
    confidence = _compute_confidence("subfield_error", evidence)
    return _build_error_case(
        ctx, "subfield_error", "route",
        f"子领域路由错误: 期望 {expected_subfield}，实际路由到 {route_subfield}",
        evidence, confidence,
    )


def _check_rule_missing(ctx: _DetectionContext) -> ErrorCase | None:
    """优先级 5: rule_missing — rule_priority 为空或规则不在 RULE_CATALOG 中。"""
    meta_route = ctx.meta_route
    rule_priority = meta_route.get("rule_priority", [])
    if not isinstance(rule_priority, list):
        rule_priority = list(rule_priority) if rule_priority else []

    # rule_priority 为空
    if not rule_priority:
        evidence = {
            "route_rule_priority": [],
            "expected_rules": rule_priority_for_subfield(ctx.expected_subfield),
        }
        confidence = _compute_confidence("rule_missing", evidence)
        return _build_error_case(
            ctx, "rule_missing", "rule",
            f"子领域 {ctx.expected_subfield} 缺少规则定义（rule_priority 为空）",
            evidence, confidence,
        )

    # 检查 rule_priority 中的规则是否在 RULE_CATALOG 中
    missing_in_catalog = [r for r in rule_priority if r not in RULE_CATALOG]
    if missing_in_catalog:
        evidence = {
            "route_rule_priority": rule_priority,
            "missing_in_catalog": missing_in_catalog,
        }
        confidence = _compute_confidence("rule_missing", evidence)
        return _build_error_case(
            ctx, "rule_missing", "rule",
            f"规则 {missing_in_catalog} 未在 RULE_CATALOG 中定义",
            evidence, confidence,
        )

    return None


def _check_rule_not_triggered(ctx: _DetectionContext) -> ErrorCase | None:
    """优先级 6: rule_not_triggered — rule_priority 非空但 trace 中无 rule_solver step。

    特例：如果 problem_type 含 unknown，则解析失败是根因，
    应由 parse_error（优先级 8）处理，此处返回 None 让出。
    """
    meta_route = ctx.meta_route
    rule_priority = meta_route.get("rule_priority", [])
    if not isinstance(rule_priority, list):
        rule_priority = list(rule_priority) if rule_priority else []

    if not rule_priority:
        return None

    # rule_solver 存在说明规则被触发了
    if ctx.rule_solver:
        return None

    # 如果 problem_type 含 unknown，parse_error 是根因
    problem_type = ctx.extract_agent.get("problem_type", [])
    if isinstance(problem_type, str):
        problem_type = [problem_type]
    problem_type_text = ",".join(str(t) for t in problem_type).lower()
    if not problem_type_text or "unknown" in problem_type_text:
        return None  # 让 parse_error 处理

    evidence = {
        "rule_priority": rule_priority,
        "rule_solver_present": False,
    }
    confidence = _compute_confidence("rule_not_triggered", evidence)
    return _build_error_case(
        ctx, "rule_not_triggered", "rule",
        "规则优先级非空但 rule_solver 未被触发（pattern 不匹配）",
        evidence, confidence,
    )


def _check_rule_error(ctx: _DetectionContext) -> ErrorCase | None:
    """优先级 7: rule_error — rule_solver 被触发但答案错误。"""
    if not ctx.rule_solver:
        return None
    if ctx.check is None or ctx.check.gold_match:
        return None

    rule_name = ctx.rule_solver.get("rule", "")
    rule_answer = ctx.rule_solver.get("answer", "")
    evidence = {
        "rule_name": rule_name,
        "rule_answer": rule_answer,
        "expected": ctx.expected,
        "match_type": ctx.check.match_type if ctx.check else "",
    }
    confidence = _compute_confidence("rule_error", evidence)
    return _build_error_case(
        ctx, "rule_error", "rule",
        f"规则 {rule_name} 计算错误: 规则给出 {rule_answer}，期望 {ctx.expected}",
        evidence, confidence,
    )


def _check_parse_error(ctx: _DetectionContext) -> ErrorCase | None:
    """优先级 8: parse_error — 无 rule_solver 且 problem_type 含 unknown 或为空。"""
    if ctx.rule_solver:
        return None  # 有 rule_solver 不走 LLM 路径

    parsed = ctx.extract_agent
    problem_type = parsed.get("problem_type", [])
    if isinstance(problem_type, str):
        problem_type = [problem_type]

    problem_type_text = ",".join(str(t) for t in problem_type).lower()
    if not problem_type_text or "unknown" in problem_type_text:
        evidence = {
            "parsed_problem_type": problem_type,
            "parsed_target": parsed.get("target", ""),
            "parsed_possible_methods": parsed.get("possible_methods", []),
        }
        confidence = _compute_confidence("parse_error", evidence)
        return _build_error_case(
            ctx, "parse_error", "model",
            f"题目解析失败: problem_type={problem_type}",
            evidence, confidence,
        )

    return None


def _check_extract_error(ctx: _DetectionContext) -> ErrorCase | None:
    """优先级 9: extract_error — 答案在文本中但抽取失败。"""
    if ctx.check is None or ctx.check.gold_match:
        return None
    if ctx.check.match_type != "none":
        return None

    expected = ctx.expected
    # 答案太短容易误判
    if len(expected.strip()) <= 2:
        return None

    # 检查答案是否在 final_response 中（大小写不敏感）
    final_response_lower = ctx.final_response.lower()
    expected_lower = expected.strip().lower()
    if expected_lower not in final_response_lower:
        return None

    evidence = {
        "final_response_preview": ctx.final_response[:200],
        "extracted_answer": ctx.check.extracted_answer,
        "expected": expected,
    }
    confidence = _compute_confidence("extract_error", evidence)
    return _build_error_case(
        ctx, "extract_error", "extract",
        f"答案抽取失败: 正确答案 '{expected}' 在输出文本中但未被正确抽取",
        evidence, confidence,
    )


def _check_format_error(ctx: _DetectionContext) -> ErrorCase | None:
    """优先级 10: format_error — 仅格式差异，归一化后可匹配。"""
    if ctx.check is None or ctx.check.gold_match:
        return None
    if ctx.check.match_type != "text":
        return None
    if ctx.check.failure_type != "text_mismatch":
        return None

    # 尝试额外格式归一化
    norm_pred = ctx.check.normalized_prediction
    norm_gold = ctx.check.normalized_gold

    # 去括号
    pred_clean = norm_pred.strip("[](){}")
    gold_clean = norm_gold.strip("[](){}")
    # 统一分隔符
    pred_clean = pred_clean.replace(",", ", ").replace("  ", " ")
    gold_clean = gold_clean.replace(",", ", ").replace("  ", " ")

    if pred_clean == gold_clean:
        evidence = {
            "normalized_prediction": norm_pred,
            "normalized_gold": norm_gold,
            "match_type": "text",
        }
        confidence = _compute_confidence("format_error", evidence)
        return _build_error_case(
            ctx, "format_error", "format",
            f"答案格式差异: 预测 '{norm_pred}' 与期望 '{norm_gold}' 仅格式不同",
            evidence, confidence,
        )

    return None


def _check_verify_error(ctx: _DetectionContext) -> ErrorCase | None:
    """优先级 11: verify_error — verifier 判断与实际答案正确性矛盾。"""
    if not ctx.verifier_calls:
        return None
    if ctx.check is None or ctx.check.gold_match:
        return None

    # 检查 verifier 是否放行了错误候选
    selected = ctx.selected
    verifier_score = selected.get("verifier_score", "")
    issue_count = sum(len(v.get("issues", [])) for v in ctx.verifier_calls)
    valid_verdicts = [v for v in ctx.verifier_calls if v.get("valid") is True]
    invalid_verdicts = [v for v in ctx.verifier_calls if v.get("valid") is False]

    # 条件 1: 有 valid=True 但答案错误
    # 条件 2: verifier_issue_count > 0 且答案错误
    # 条件 3: verifier 否决了正确候选
    is_verify_error = bool(valid_verdicts) or issue_count > 0

    if not is_verify_error:
        return None

    evidence = {
        "verifier_verdicts": [v.get("verdict", "") for v in ctx.verifier_calls],
        "verifier_issue_count": issue_count,
        "selected_verifier_score": verifier_score,
        "valid_count": len(valid_verdicts),
        "invalid_count": len(invalid_verdicts),
    }
    confidence = _compute_confidence("verify_error", evidence)
    return _build_error_case(
        ctx, "verify_error", "verify",
        f"验证器判断异常: issue_count={issue_count}, valid={len(valid_verdicts)}, invalid={len(invalid_verdicts)}",
        evidence, confidence,
    )


def _check_model_reasoning_error(ctx: _DetectionContext) -> ErrorCase | None:
    """优先级 12: model_reasoning_error — 兜底：LLM 推理本身出错。"""
    if ctx.check is None or ctx.check.gold_match:
        return None

    selected = ctx.selected
    evidence = {
        "selected_answer": selected.get("answer", ""),
        "confidence_score": selected.get("confidence_score", ""),
        "consensus_score": selected.get("consensus_score", ""),
        "verifier_score": selected.get("verifier_score", ""),
        "candidate_count": len(ctx.policy_calls),
    }
    confidence = _compute_confidence("model_reasoning_error", evidence)
    return _build_error_case(
        ctx, "model_reasoning_error", "model",
        "LLM 推理错误（兜底归因）",
        evidence, confidence,
    )


# ============================================================
# 主入口函数
# ============================================================

def _prepare_context(item: dict[str, Any], output: dict[str, Any] | None) -> _DetectionContext:
    """从 item 和 output 提取所有 trace 数据，构建检测上下文。"""
    idx = item.get("idx", "")
    problem_id = str(idx) if idx != "" else item.get("id", "")
    problem_text = item.get("problem", "")
    expected = item.get("answer", "")
    subject_raw = item.get("subject", "unknown")
    normalized_subject = normalize_subject(subject_raw)

    trace = trace_events(output)
    meta_route = trace_content(trace, "meta_route")
    extract_agent = trace_content(trace, "extract_agent")
    rule_solver = trace_content(trace, "rule_solver")
    selected = trace_content(trace, "select_final_response")
    finalize = trace_content(trace, "finalize")
    policy_calls = trace_contents_prefix(trace, "policy_call_")
    verifier_calls = trace_contents_prefix(trace, "verifier_call_")

    final_response = ""
    if output is not None:
        final_response = output.get("final_response", "")

    # 计算 expected_subfield
    item_subfield = item.get("subfield", "")
    if item_subfield:
        expected_subfield = normalize_subfield(item_subfield, normalized_subject)
    else:
        expected_subfield = classify_subfield(problem_text, normalized_subject)

    return _DetectionContext(
        item=item,
        output=output,
        trace=trace,
        meta_route=meta_route,
        extract_agent=extract_agent,
        rule_solver=rule_solver,
        selected=selected,
        finalize=finalize,
        policy_calls=policy_calls,
        verifier_calls=verifier_calls,
        check=None,
        expected=expected,
        final_response=final_response,
        normalized_subject=normalized_subject,
        expected_subfield=expected_subfield,
        problem_id=problem_id,
        problem_text=problem_text,
    )


def classify_error(
    item: dict[str, Any],
    output: dict[str, Any] | None,
    trace: list[dict[str, Any]],
) -> ErrorCase | None:
    """单题错误分类核心逻辑，按 12 类优先级链逐一检查。

    参数:
        item: 题目记录（含 idx, problem, answer, subject 等）
        output: load_output 返回的输出 dict（None 表示输出缺失）
        trace: trace_events 返回的 trace 列表

    返回:
        ErrorCase（若分类为错误）或 None（若答案正确）
    """
    ctx = _prepare_context(item, output)

    # 优先级 1: runtime_error
    result = _check_runtime_error(ctx)
    if result is not None:
        return result

    # 优先级 2: data_error（输出缺失、题面缺失）
    result = _check_data_error(ctx)
    if result is not None:
        return result

    # 题面存在且有输出，进行 answers_match
    options = item.get("options") or item.get("metadata", {}).get("options") if isinstance(item.get("metadata"), dict) else item.get("options")
    ctx.check = answers_match(ctx.final_response, ctx.expected, options=options)

    # 答案正确，不是错误
    if ctx.check.gold_match:
        return None

    # 优先级 3: route_error
    result = _check_route_error(ctx)
    if result is not None:
        return result

    # 优先级 4: subfield_error
    result = _check_subfield_error(ctx)
    if result is not None:
        return result

    # 优先级 5: rule_missing
    result = _check_rule_missing(ctx)
    if result is not None:
        return result

    # 优先级 6: rule_not_triggered
    result = _check_rule_not_triggered(ctx)
    if result is not None:
        return result

    # 优先级 7: rule_error
    result = _check_rule_error(ctx)
    if result is not None:
        return result

    # 优先级 8: parse_error
    result = _check_parse_error(ctx)
    if result is not None:
        return result

    # 优先级 9: extract_error
    result = _check_extract_error(ctx)
    if result is not None:
        return result

    # 优先级 10: format_error
    result = _check_format_error(ctx)
    if result is not None:
        return result

    # 优先级 11: verify_error
    result = _check_verify_error(ctx)
    if result is not None:
        return result

    # 优先级 12: model_reasoning_error（兜底）
    result = _check_model_reasoning_error(ctx)
    if result is not None:
        return result

    # 理论上不会走到这里（兜底总会命中），但防御性返回 None
    return None


def detect_errors(items: list[dict[str, Any]], output_dir: Path) -> list[ErrorCase]:
    """主入口：遍历 items，对每题分类错误类型，返回 ErrorCase 列表。

    跳过无标准答案的题（由 detect_suspected_errors 处理）。
    """
    error_cases: list[ErrorCase] = []
    for item in items:
        expected = item.get("answer")
        if not expected:
            continue  # 无标准答案 → detect_suspected_errors 处理

        idx = item.get("idx", "")
        output = load_output(output_dir, idx)
        trace = trace_events(output)
        error_case = classify_error(item, output, trace)
        if error_case is not None:
            error_cases.append(error_case)
    return error_cases


def detect_suspected_errors(
    items: list[dict[str, Any]], output_dir: Path,
) -> list[SuspectedError]:
    """无标准答案场景：检测疑似错误。

    检测手段（全部触发则 confidence 更高）：
    1. 双求解器不一致（rule_solver vs select_final_response）
    2. verifier 约束未满足
    3. 多次采样不一致
    4. finalize 异常
    """
    suspected: list[SuspectedError] = []
    for item in items:
        expected = item.get("answer")
        if expected:
            continue  # 有标准答案的题由 detect_errors 处理

        idx = item.get("idx", "")
        problem_id = str(idx) if idx != "" else item.get("id", "")
        output = load_output(output_dir, idx)
        if output is None:
            continue  # 输出缺失不归为疑似错误

        trace = trace_events(output)
        rule_solver = trace_content(trace, "rule_solver")
        selected = trace_content(trace, "select_final_response")
        finalize = trace_content(trace, "finalize")
        verifier_calls = trace_contents_prefix(trace, "verifier_call_")
        policy_calls = trace_contents_prefix(trace, "policy_call_")

        detection_methods: list[str] = []
        evidence: dict[str, Any] = {}

        # 手段 1: 双求解器不一致
        rule_answer = rule_solver.get("answer", "")
        llm_answer = selected.get("answer", "")
        if rule_answer and llm_answer and rule_answer != llm_answer:
            detection_methods.append("dual_solver_mismatch")
            evidence["rule_answer"] = rule_answer
            evidence["llm_answer"] = llm_answer

        # 手段 2: verifier 约束未满足
        verifier_issues: list[str] = []
        for v in verifier_calls:
            issues = v.get("issues", [])
            if isinstance(issues, list):
                verifier_issues.extend(str(i) for i in issues)
            if v.get("valid") is False:
                verifier_issues.append("verifier_invalid")
        if verifier_issues:
            detection_methods.append("verifier_constraint_unmet")
            evidence["verifier_issues"] = verifier_issues

        # 手段 3: 多次采样不一致
        sample_answers = [
            str(p.get("answer", "")) for p in policy_calls if p.get("answer")
        ]
        unique_answers = list(dict.fromkeys(sample_answers))
        if len(unique_answers) >= 2:
            detection_methods.append("multi_sample_inconsistency")
            evidence["sample_answers"] = unique_answers
            evidence["unique_count"] = len(unique_answers)

        # 手段 4: finalize 异常
        final_response = finalize.get("final_response", "")
        if not final_response or final_response.upper() == "UNKNOWN":
            detection_methods.append("finalize_anomaly")
            evidence["final_response"] = final_response or "UNKNOWN"

        if not detection_methods:
            continue

        # confidence = 0.4 + 0.15 * 触发手段数（最多 1.0）
        confidence = min(0.4 + 0.15 * len(detection_methods), 1.0)

        suspected.append(SuspectedError(
            problem_id=problem_id,
            confidence=confidence,
            detection_methods=detection_methods,
            evidence=evidence,
        ))
    return suspected


def detect_route_mismatches(
    items: list[dict[str, Any]], output_dir: Path,
) -> list[RouteMismatch]:
    """检测「答案正确但 router 误路由」的信号（route mismatch）。

    与 detect_errors / detect_suspected_errors 平行、独立运行：
    classify_error 在答案正确时直接 return None（L576-578），导致 route_error
    检查（L580-583）永远不被触发，使「答案对但路由错」的题被漏报。本函数专门
    捕捉这类盲区，作为 router 改进候选规则的来源信号，不改动既有返回语义。

    仅针对有标准答案且答案正确的题；若 router 实际路由到的 subject 与归一化后的
    期望 subject 不一致，则记录一条 RouteMismatch。
    """
    mismatches: list[RouteMismatch] = []
    for item in items:
        expected = item.get("answer")
        if not expected:
            continue  # 无标准答案 → 无法确认 gold_match（由 detect_suspected_errors 处理）

        idx = item.get("idx", "")
        output = load_output(output_dir, idx)
        if output is None:
            continue  # 输出缺失无法判断答案是否匹配

        trace = trace_events(output)
        ctx = _prepare_context(item, output)

        # 完全复用 classify_error（L573-574）的 answers_match 写法，避免行为漂移
        options = item.get("options") or item.get("metadata", {}).get("options") if isinstance(item.get("metadata"), dict) else item.get("options")
        ctx.check = answers_match(ctx.final_response, ctx.expected, options=options)

        # 只收集「答案正确」的题（答案错误已由 detect_errors 处理为 route_error 等）
        if not ctx.check.gold_match:
            continue

        route_subject = ctx.meta_route.get("subject", "")
        # router 必须确实路由到了某个 subject，且该 subject 与期望不一致
        if not route_subject:
            continue
        if route_subject == ctx.normalized_subject:
            continue

        # severity：已知真实 subject（非 general）→ high（确认 router 漏了）；
        # 否则 low（expected 是 general，无法确认 router 是否真错，仅软信号）。
        severity = "high" if ctx.normalized_subject != "general" else "low"

        evidence = {
            "trace_steps": ["meta_route"],
            "route_subject": route_subject,
            "expected_subject": ctx.normalized_subject,
        }
        confidence = _compute_confidence("route_error", evidence)

        mismatches.append(RouteMismatch(
            problem_id=str(idx) if idx != "" else item.get("id", ""),
            subject=item.get("subject", ""),
            expected_subject=ctx.normalized_subject,
            route_subject=route_subject,
            route_subfield=ctx.meta_route.get("subfield", ""),
            problem=ctx.problem_text,
            expected=ctx.expected,
            prediction=ctx.final_response,
            severity=severity,
            failure_type="route_mismatch",
            evidence=evidence,
            confidence=confidence,
        ))
    return mismatches


def extract_correct_cases(
    items: list[dict[str, Any]], output_dir: Path,
) -> list[CorrectCase]:
    """提取正确案例（answers_match 判定正确），供 rule_miner 找反例和 analogy 检索。"""
    correct_cases: list[CorrectCase] = []
    for item in items:
        expected = item.get("answer")
        if not expected:
            continue

        idx = item.get("idx", "")
        problem_id = str(idx) if idx != "" else item.get("id", "")
        output = load_output(output_dir, idx)
        if output is None:
            continue
        if output.get("status") == "error":
            continue

        final_response = output.get("final_response", "")
        options = item.get("options") or item.get("metadata", {}).get("options") if isinstance(item.get("metadata"), dict) else item.get("options")
        check = answers_match(final_response, expected, options=options)
        if not check.gold_match:
            continue

        trace = trace_events(output)
        meta_route = trace_content(trace, "meta_route")
        rule_solver = trace_content(trace, "rule_solver")
        subject_raw = item.get("subject", "unknown")
        normalized_subject = normalize_subject(subject_raw)

        item_subfield = item.get("subfield", "")
        if item_subfield:
            expected_subfield = normalize_subfield(item_subfield, normalized_subject)
        else:
            expected_subfield = classify_subfield(
                item.get("problem", ""), normalized_subject,
            )

        problem_text = item.get("problem", "")
        content_hash = compute_content_hash(problem_text)

        correct_cases.append(CorrectCase(
            problem_id=problem_id,
            problem=problem_text,
            subject=normalized_subject,
            subfield=expected_subfield,
            route_subject=meta_route.get("subject", ""),
            route_subfield=meta_route.get("subfield", ""),
            answer=expected,
            rule_name=rule_solver.get("rule", ""),
            content_hash=content_hash,
        ))
    return correct_cases
