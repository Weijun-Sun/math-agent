"""閿欒妫€娴嬫牳蹇冩ā鍧楋細12 绫婚敊璇垎绫?+ suspected_error 妫€娴嬨€?

鎸変紭鍏堢骇閾鹃€愪竴妫€鏌ワ紝绗竴涓懡涓殑绫诲瀷鍗充负鏈€缁堝綊鍥犮€?
浼樺厛绾э細runtime 鈫?data 鈫?route 鈫?subfield 鈫?rule_missing 鈫?rule_not_triggered
鈫?rule_error 鈫?parse 鈫?extract 鈫?format 鈫?verify 鈫?model_reasoning锛堝厹搴曪級銆?

鍏抽敭璁捐鍐崇瓥锛?
- subject 涓嫳鏂囨贩鐢細鐢?normalize_problem_type() 褰掍竴鍖栧悗鍐嶆瘮杈?
- suspected_error 鐗╃悊鍒嗙锛氭棤鏍囧噯绛旀鏃跺崟鐙娴嬶紝涓嶆贩鍏ュ凡纭閿欓闆?
- 澶嶇敤 build_ledger 鐨?trace_events / trace_content / trace_contents_prefix
- 澶嶇敤 answer_check 鐨?answers_match / extract_answer / AnswerCheckResult
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from math_agent.verification.answer_check import AnswerCheckResult, answers_match, extract_answer
from math_agent.knowledge.capabilities.router_taxonomy import (
    classify_subfield,
    normalize_problem_type,
    rule_priority_for_subfield,
)
from math_agent.rule_tools.rule_solvers import RULE_CATALOG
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
# 妫€娴嬩笂涓嬫枃
# ============================================================

@dataclass
class _DetectionContext:
    """閿欒妫€娴嬩笂涓嬫枃锛屾寔鏈?classify_error 鎻愬彇鐨勬墍鏈?trace 鏁版嵁銆?""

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
    """浠庝笂涓嬫枃鍜屾娴嬬粨鏋滄瀯寤哄畬鏁寸殑 ErrorCase銆?""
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
# 缃俊搴﹁绠?
# ============================================================

def _compute_confidence(failure_type: str, evidence: dict[str, Any]) -> float:
    """鏍规嵁閿欒绫诲瀷鍜岃瘉鎹己搴﹁绠楃疆淇″害銆?

    鍩虹缃俊搴︽寜閿欒绫诲瀷纭畾锛岃瘉鎹瓧娈佃秺澶氳秺楂樸€?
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
    # 璇佹嵁瀛楁瓒婂锛岀疆淇″害瓒婇珮锛堟瘡涓瓧娈?+0.01锛屼笂闄?+0.05锛?
    evidence_bonus = min(len(evidence) * 0.01, 0.05)
    return min(base + evidence_bonus, 1.0)


# ============================================================
# 12 绫婚敊璇娴嬪嚱鏁帮紙鎸変紭鍏堢骇閾鹃『搴忥級
# ============================================================

def _check_runtime_error(ctx: _DetectionContext) -> ErrorCase | None:
    """浼樺厛绾?1: runtime_error 鈥?output.status == "error"銆?""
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
        f"杩愯鏃跺紓甯? {error_info.get('message', '鏈煡閿欒')}",
        evidence, confidence,
    )


def _check_data_error(ctx: _DetectionContext) -> ErrorCase | None:
    """浼樺厛绾?2: data_error 鈥?杈撳嚭缂哄け銆侀闈㈢己澶便€佹暟鎹湭楠岃瘉銆?""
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
            "杈撳嚭鏂囦欢缂哄け",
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
            "棰橀潰鏂囨湰缂哄け",
            evidence, confidence,
        )

    return None


def _check_route_error(ctx: _DetectionContext) -> ErrorCase | None:
    """浼樺厛绾?3: route_error 鈥?褰掍竴鍖栧悗鐨?subject 涓?meta_route.subject 涓嶄竴鑷淬€?""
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
        f"澶х被璺敱閿欒: 鏈熸湜 {expected_subject}锛屽疄闄呰矾鐢卞埌 {route_subject}",
        evidence, confidence,
    )


def _check_subfield_error(ctx: _DetectionContext) -> ErrorCase | None:
    """浼樺厛绾?4: subfield_error 鈥?subject 姝ｇ‘浣?subfield 涓嶄竴鑷淬€?""
    meta_route = ctx.meta_route
    route_subfield = meta_route.get("subfield", "")
    expected_subfield = ctx.expected_subfield

    if not route_subfield:
        return None
    # subject 蹇呴』姝ｇ‘锛堝凡閫氳繃 route_error 妫€鏌ワ級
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
        f"瀛愰鍩熻矾鐢遍敊璇? 鏈熸湜 {expected_subfield}锛屽疄闄呰矾鐢卞埌 {route_subfield}",
        evidence, confidence,
    )


def _check_rule_missing(ctx: _DetectionContext) -> ErrorCase | None:
    """浼樺厛绾?5: rule_missing 鈥?rule_priority 涓虹┖鎴栬鍒欎笉鍦?RULE_CATALOG 涓€?""
    meta_route = ctx.meta_route
    rule_priority = meta_route.get("rule_priority", [])
    if not isinstance(rule_priority, list):
        rule_priority = list(rule_priority) if rule_priority else []

    # rule_priority 涓虹┖
    if not rule_priority:
        evidence = {
            "route_rule_priority": [],
            "expected_rules": rule_priority_for_subfield(ctx.expected_subfield),
        }
        confidence = _compute_confidence("rule_missing", evidence)
        return _build_error_case(
            ctx, "rule_missing", "rule",
            f"瀛愰鍩?{ctx.expected_subfield} 缂哄皯瑙勫垯瀹氫箟锛坮ule_priority 涓虹┖锛?,
            evidence, confidence,
        )

    # 妫€鏌?rule_priority 涓殑瑙勫垯鏄惁鍦?RULE_CATALOG 涓?
    missing_in_catalog = [r for r in rule_priority if r not in RULE_CATALOG]
    if missing_in_catalog:
        evidence = {
            "route_rule_priority": rule_priority,
            "missing_in_catalog": missing_in_catalog,
        }
        confidence = _compute_confidence("rule_missing", evidence)
        return _build_error_case(
            ctx, "rule_missing", "rule",
            f"瑙勫垯 {missing_in_catalog} 鏈湪 RULE_CATALOG 涓畾涔?,
            evidence, confidence,
        )

    return None


def _check_rule_not_triggered(ctx: _DetectionContext) -> ErrorCase | None:
    """浼樺厛绾?6: rule_not_triggered 鈥?rule_priority 闈炵┖浣?trace 涓棤 rule_solver step銆?

    鐗逛緥锛氬鏋?problem_type 鍚?unknown锛屽垯瑙ｆ瀽澶辫触鏄牴鍥狅紝
    搴旂敱 parse_error锛堜紭鍏堢骇 8锛夊鐞嗭紝姝ゅ杩斿洖 None 璁╁嚭銆?
    """
    meta_route = ctx.meta_route
    rule_priority = meta_route.get("rule_priority", [])
    if not isinstance(rule_priority, list):
        rule_priority = list(rule_priority) if rule_priority else []

    if not rule_priority:
        return None

    # rule_solver 瀛樺湪璇存槑瑙勫垯琚Е鍙戜簡
    if ctx.rule_solver:
        return None

    # 濡傛灉 problem_type 鍚?unknown锛宲arse_error 鏄牴鍥?
    problem_type = ctx.extract_agent.get("problem_type", [])
    if isinstance(problem_type, str):
        problem_type = [problem_type]
    problem_type_text = ",".join(str(t) for t in problem_type).lower()
    if not problem_type_text or "unknown" in problem_type_text:
        return None  # 璁?parse_error 澶勭悊

    evidence = {
        "rule_priority": rule_priority,
        "rule_solver_present": False,
    }
    confidence = _compute_confidence("rule_not_triggered", evidence)
    return _build_error_case(
        ctx, "rule_not_triggered", "rule",
        "瑙勫垯浼樺厛绾ч潪绌轰絾 rule_solver 鏈瑙﹀彂锛坧attern 涓嶅尮閰嶏級",
        evidence, confidence,
    )


def _check_rule_error(ctx: _DetectionContext) -> ErrorCase | None:
    """浼樺厛绾?7: rule_error 鈥?rule_solver 琚Е鍙戜絾绛旀閿欒銆?""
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
        f"瑙勫垯 {rule_name} 璁＄畻閿欒: 瑙勫垯缁欏嚭 {rule_answer}锛屾湡鏈?{ctx.expected}",
        evidence, confidence,
    )


def _check_parse_error(ctx: _DetectionContext) -> ErrorCase | None:
    """浼樺厛绾?8: parse_error 鈥?鏃?rule_solver 涓?problem_type 鍚?unknown 鎴栦负绌恒€?""
    if ctx.rule_solver:
        return None  # 鏈?rule_solver 涓嶈蛋 LLM 璺緞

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
            f"棰樼洰瑙ｆ瀽澶辫触: problem_type={problem_type}",
            evidence, confidence,
        )

    return None


def _check_extract_error(ctx: _DetectionContext) -> ErrorCase | None:
    """浼樺厛绾?9: extract_error 鈥?绛旀鍦ㄦ枃鏈腑浣嗘娊鍙栧け璐ャ€?""
    if ctx.check is None or ctx.check.gold_match:
        return None
    if ctx.check.match_type != "none":
        return None

    expected = ctx.expected
    # 绛旀澶煭瀹规槗璇垽
    if len(expected.strip()) <= 2:
        return None

    # 妫€鏌ョ瓟妗堟槸鍚﹀湪 final_response 涓紙澶у皬鍐欎笉鏁忔劅锛?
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
        f"绛旀鎶藉彇澶辫触: 姝ｇ‘绛旀 '{expected}' 鍦ㄨ緭鍑烘枃鏈腑浣嗘湭琚纭娊鍙?,
        evidence, confidence,
    )


def _check_format_error(ctx: _DetectionContext) -> ErrorCase | None:
    """浼樺厛绾?10: format_error 鈥?浠呮牸寮忓樊寮傦紝褰掍竴鍖栧悗鍙尮閰嶃€?""
    if ctx.check is None or ctx.check.gold_match:
        return None
    if ctx.check.match_type != "text":
        return None
    if ctx.check.failure_type != "text_mismatch":
        return None

    # 灏濊瘯棰濆鏍煎紡褰掍竴鍖?
    norm_pred = ctx.check.normalized_prediction
    norm_gold = ctx.check.normalized_gold

    # 鍘绘嫭鍙?
    pred_clean = norm_pred.strip("[](){}")
    gold_clean = norm_gold.strip("[](){}")
    # 缁熶竴鍒嗛殧绗?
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
            f"绛旀鏍煎紡宸紓: 棰勬祴 '{norm_pred}' 涓庢湡鏈?'{norm_gold}' 浠呮牸寮忎笉鍚?,
            evidence, confidence,
        )

    return None


def _check_verify_error(ctx: _DetectionContext) -> ErrorCase | None:
    """浼樺厛绾?11: verify_error 鈥?verifier 鍒ゆ柇涓庡疄闄呯瓟妗堟纭€х煕鐩俱€?""
    if not ctx.verifier_calls:
        return None
    if ctx.check is None or ctx.check.gold_match:
        return None

    # 妫€鏌?verifier 鏄惁鏀捐浜嗛敊璇€欓€?
    selected = ctx.selected
    verifier_score = selected.get("verifier_score", "")
    issue_count = sum(len(v.get("issues", [])) for v in ctx.verifier_calls)
    valid_verdicts = [v for v in ctx.verifier_calls if v.get("valid") is True]
    invalid_verdicts = [v for v in ctx.verifier_calls if v.get("valid") is False]

    # 鏉′欢 1: 鏈?valid=True 浣嗙瓟妗堥敊璇?
    # 鏉′欢 2: verifier_issue_count > 0 涓旂瓟妗堥敊璇?
    # 鏉′欢 3: verifier 鍚﹀喅浜嗘纭€欓€?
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
        f"楠岃瘉鍣ㄥ垽鏂紓甯? issue_count={issue_count}, valid={len(valid_verdicts)}, invalid={len(invalid_verdicts)}",
        evidence, confidence,
    )


def _check_model_reasoning_error(ctx: _DetectionContext) -> ErrorCase | None:
    """浼樺厛绾?12: model_reasoning_error 鈥?鍏滃簳锛歀LM 鎺ㄧ悊鏈韩鍑洪敊銆?""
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
        "LLM 鎺ㄧ悊閿欒锛堝厹搴曞綊鍥狅級",
        evidence, confidence,
    )


# ============================================================
# 涓诲叆鍙ｅ嚱鏁?
# ============================================================

def _prepare_context(item: dict[str, Any], output: dict[str, Any] | None) -> _DetectionContext:
    """浠?item 鍜?output 鎻愬彇鎵€鏈?trace 鏁版嵁锛屾瀯寤烘娴嬩笂涓嬫枃銆?""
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

    # 璁＄畻 expected_subfield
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
    """鍗曢閿欒鍒嗙被鏍稿績閫昏緫锛屾寜 12 绫讳紭鍏堢骇閾鹃€愪竴妫€鏌ャ€?

    鍙傛暟:
        item: 棰樼洰璁板綍锛堝惈 idx, problem, answer, subject 绛夛級
        output: load_output 杩斿洖鐨勮緭鍑?dict锛圢one 琛ㄧず杈撳嚭缂哄け锛?
        trace: trace_events 杩斿洖鐨?trace 鍒楄〃

    杩斿洖:
        ErrorCase锛堣嫢鍒嗙被涓洪敊璇級鎴?None锛堣嫢绛旀姝ｇ‘锛?
    """
    ctx = _prepare_context(item, output)

    # 浼樺厛绾?1: runtime_error
    result = _check_runtime_error(ctx)
    if result is not None:
        return result

    # 浼樺厛绾?2: data_error锛堣緭鍑虹己澶便€侀闈㈢己澶憋級
    result = _check_data_error(ctx)
    if result is not None:
        return result

    # 棰橀潰瀛樺湪涓旀湁杈撳嚭锛岃繘琛?answers_match
    options = item.get("options") or item.get("metadata", {}).get("options") if isinstance(item.get("metadata"), dict) else item.get("options")
    ctx.check = answers_match(ctx.final_response, ctx.expected, options=options)

    # 绛旀姝ｇ‘锛屼笉鏄敊璇?
    if ctx.check.gold_match:
        return None

    # 浼樺厛绾?3: route_error
    result = _check_route_error(ctx)
    if result is not None:
        return result

    # 浼樺厛绾?4: subfield_error
    result = _check_subfield_error(ctx)
    if result is not None:
        return result

    # 浼樺厛绾?5: rule_missing
    result = _check_rule_missing(ctx)
    if result is not None:
        return result

    # 浼樺厛绾?6: rule_not_triggered
    result = _check_rule_not_triggered(ctx)
    if result is not None:
        return result

    # 浼樺厛绾?7: rule_error
    result = _check_rule_error(ctx)
    if result is not None:
        return result

    # 浼樺厛绾?8: parse_error
    result = _check_parse_error(ctx)
    if result is not None:
        return result

    # 浼樺厛绾?9: extract_error
    result = _check_extract_error(ctx)
    if result is not None:
        return result

    # 浼樺厛绾?10: format_error
    result = _check_format_error(ctx)
    if result is not None:
        return result

    # 浼樺厛绾?11: verify_error
    result = _check_verify_error(ctx)
    if result is not None:
        return result

    # 浼樺厛绾?12: model_reasoning_error锛堝厹搴曪級
    result = _check_model_reasoning_error(ctx)
    if result is not None:
        return result

    # 鐞嗚涓婁笉浼氳蛋鍒拌繖閲岋紙鍏滃簳鎬讳細鍛戒腑锛夛紝浣嗛槻寰℃€ц繑鍥?None
    return None


def detect_errors(items: list[dict[str, Any]], output_dir: Path) -> list[ErrorCase]:
    """涓诲叆鍙ｏ細閬嶅巻 items锛屽姣忛鍒嗙被閿欒绫诲瀷锛岃繑鍥?ErrorCase 鍒楄〃銆?

    璺宠繃鏃犳爣鍑嗙瓟妗堢殑棰橈紙鐢?detect_suspected_errors 澶勭悊锛夈€?
    """
    error_cases: list[ErrorCase] = []
    for item in items:
        expected = item.get("answer")
        if not expected:
            continue  # 鏃犳爣鍑嗙瓟妗?鈫?detect_suspected_errors 澶勭悊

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
    """鏃犳爣鍑嗙瓟妗堝満鏅細妫€娴嬬枒浼奸敊璇€?

    妫€娴嬫墜娈碉紙鍏ㄩ儴瑙﹀彂鍒?confidence 鏇撮珮锛夛細
    1. 鍙屾眰瑙ｅ櫒涓嶄竴鑷达紙rule_solver vs select_final_response锛?
    2. verifier 绾︽潫鏈弧瓒?
    3. 澶氭閲囨牱涓嶄竴鑷?
    4. finalize 寮傚父
    """
    suspected: list[SuspectedError] = []
    for item in items:
        expected = item.get("answer")
        if expected:
            continue  # 鏈夋爣鍑嗙瓟妗堢殑棰樼敱 detect_errors 澶勭悊

        idx = item.get("idx", "")
        problem_id = str(idx) if idx != "" else item.get("id", "")
        output = load_output(output_dir, idx)
        if output is None:
            continue  # 杈撳嚭缂哄け涓嶅綊涓虹枒浼奸敊璇?

        trace = trace_events(output)
        rule_solver = trace_content(trace, "rule_solver")
        selected = trace_content(trace, "select_final_response")
        finalize = trace_content(trace, "finalize")
        verifier_calls = trace_contents_prefix(trace, "verifier_call_")
        policy_calls = trace_contents_prefix(trace, "policy_call_")

        detection_methods: list[str] = []
        evidence: dict[str, Any] = {}

        # 鎵嬫 1: 鍙屾眰瑙ｅ櫒涓嶄竴鑷?
        rule_answer = rule_solver.get("answer", "")
        llm_answer = selected.get("answer", "")
        if rule_answer and llm_answer and rule_answer != llm_answer:
            detection_methods.append("dual_solver_mismatch")
            evidence["rule_answer"] = rule_answer
            evidence["llm_answer"] = llm_answer

        # 鎵嬫 2: verifier 绾︽潫鏈弧瓒?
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

        # 鎵嬫 3: 澶氭閲囨牱涓嶄竴鑷?
        sample_answers = [
            str(p.get("answer", "")) for p in policy_calls if p.get("answer")
        ]
        unique_answers = list(dict.fromkeys(sample_answers))
        if len(unique_answers) >= 2:
            detection_methods.append("multi_sample_inconsistency")
            evidence["sample_answers"] = unique_answers
            evidence["unique_count"] = len(unique_answers)

        # 鎵嬫 4: finalize 寮傚父
        final_response = finalize.get("final_response", "")
        if not final_response or final_response.upper() == "UNKNOWN":
            detection_methods.append("finalize_anomaly")
            evidence["final_response"] = final_response or "UNKNOWN"

        if not detection_methods:
            continue

        # confidence = 0.4 + 0.15 * 瑙﹀彂鎵嬫鏁帮紙鏈€澶?1.0锛?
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
    """妫€娴嬨€岀瓟妗堟纭絾 router 璇矾鐢便€嶇殑淇″彿锛坮oute mismatch锛夈€?

    涓?detect_errors / detect_suspected_errors 骞宠銆佺嫭绔嬭繍琛岋細
    classify_error 鍦ㄧ瓟妗堟纭椂鐩存帴 return None锛圠576-578锛夛紝瀵艰嚧 route_error
    妫€鏌ワ紙L580-583锛夋案杩滀笉琚Е鍙戯紝浣裤€岀瓟妗堝浣嗚矾鐢遍敊銆嶇殑棰樿婕忔姤銆傛湰鍑芥暟涓撻棬
    鎹曟崏杩欑被鐩插尯锛屼綔涓?router 鏀硅繘鍊欓€夎鍒欑殑鏉ユ簮淇″彿锛屼笉鏀瑰姩鏃㈡湁杩斿洖璇箟銆?

    浠呴拡瀵规湁鏍囧噯绛旀涓旂瓟妗堟纭殑棰橈紱鑻?router 瀹為檯璺敱鍒扮殑 subject 涓庡綊涓€鍖栧悗鐨?
    鏈熸湜 subject 涓嶄竴鑷达紝鍒欒褰曚竴鏉?RouteMismatch銆?
    """
    mismatches: list[RouteMismatch] = []
    for item in items:
        expected = item.get("answer")
        if not expected:
            continue  # 鏃犳爣鍑嗙瓟妗?鈫?鏃犳硶纭 gold_match锛堢敱 detect_suspected_errors 澶勭悊锛?

        idx = item.get("idx", "")
        output = load_output(output_dir, idx)
        if output is None:
            continue  # 杈撳嚭缂哄け鏃犳硶鍒ゆ柇绛旀鏄惁鍖归厤

        trace = trace_events(output)
        ctx = _prepare_context(item, output)

        # 瀹屽叏澶嶇敤 classify_error锛圠573-574锛夌殑 answers_match 鍐欐硶锛岄伩鍏嶈涓烘紓绉?
        options = item.get("options") or item.get("metadata", {}).get("options") if isinstance(item.get("metadata"), dict) else item.get("options")
        ctx.check = answers_match(ctx.final_response, ctx.expected, options=options)

        # 鍙敹闆嗐€岀瓟妗堟纭€嶇殑棰橈紙绛旀閿欒宸茬敱 detect_errors 澶勭悊涓?route_error 绛夛級
        if not ctx.check.gold_match:
            continue

        route_subject = ctx.meta_route.get("subject", "")
        # router 蹇呴』纭疄璺敱鍒颁簡鏌愪釜 subject锛屼笖璇?subject 涓庢湡鏈涗笉涓€鑷?
        if not route_subject:
            continue
        if route_subject == ctx.normalized_subject:
            continue

        # severity锛氬凡鐭ョ湡瀹?subject锛堥潪 general锛夆啋 high锛堢‘璁?router 婕忎簡锛夛紱
        # 鍚﹀垯 low锛坋xpected 鏄?general锛屾棤娉曠‘璁?router 鏄惁鐪熼敊锛屼粎杞俊鍙凤級銆?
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
    """鎻愬彇姝ｇ‘妗堜緥锛坅nswers_match 鍒ゅ畾姝ｇ‘锛夛紝渚?rule_miner 鎵惧弽渚嬪拰 analogy 妫€绱€?""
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

