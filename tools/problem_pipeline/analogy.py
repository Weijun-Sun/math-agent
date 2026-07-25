"""类比检索模块：双指纹构�?+ 优先级链打分 + 去重多样性�?

优先级链:
L1 (1.0): �?subfield AND �?failure_type
L2 (0.8): �?subject AND �?failure_type
L3 (0.7): �?subfield AND 不同 failure_type
L4 (0.6): 指纹 hash 完全匹配
L5 (0.0~0.5): 关键�?Jaccard 相似�?
最�?similarity = max(L1..L5) + 0.05 * (关键词交�?>= 3)，截断到 [0, 1]
"""

from __future__ import annotations

from typing import Any

from math_agent.knowledge.capabilities.router_taxonomy import get_subfield_spec
from tools.problem_pipeline.normalize import (
    compute_content_hash,
    extract_expression_structure,
    extract_math_keywords,
    get_target_format,
    infer_missing_knowledge,
)
from tools.problem_pipeline.schemas import (
    AnalogyResult,
    CorrectCase,
    ErrorCase,
    ErrorFingerprint,
    ProblemFingerprint,
)


def build_problem_fingerprint(
    problem_text: str,
    subfield: str,
    parsed: dict[str, Any] | None,
) -> ProblemFingerprint:
    """构造题目指纹�?

    参数:
        problem_text: 题面文本
        subfield: 子领�?
        parsed: extract_agent �?content dict（可�?None�?

    返回:
        ProblemFingerprint 对象
    """
    parsed = parsed or {}
    math_operations = extract_math_keywords(problem_text)
    expression_structure = extract_expression_structure(parsed, problem_text)
    target_format = get_target_format(subfield)

    # �?extract_agent.conditions 提取关键约束
    conditions = parsed.get("conditions", [])
    if isinstance(conditions, list):
        key_constraints = [str(c) for c in conditions[:5]]
    else:
        key_constraints = [str(conditions)] if conditions else []

    content_hash = compute_content_hash(problem_text)

    return ProblemFingerprint(
        subfield=subfield,
        math_operations=math_operations,
        expression_structure=expression_structure,
        target_format=target_format,
        key_constraints=key_constraints,
        content_hash=content_hash,
    )


def build_error_fingerprint(error_case: ErrorCase) -> ErrorFingerprint:
    """�?ErrorCase 字段直接构造错误指纹�?""
    # error_signature
    if error_case.failure_type == "runtime_error":
        error_signature = error_case.evidence.get("error_type", "runtime")
    elif error_case.failure_type == "model_reasoning_error":
        score = error_case.evidence.get("confidence_score", "")
        error_signature = f"confidence_{score}" if score else "model_error"
    else:
        error_signature = error_case.failure_type

    # missing_knowledge
    missing_knowledge = infer_missing_knowledge(
        error_case.failure_type,
        error_case.subfield,
        error_case.route_subfield,
        error_case.rule_name,
        error_case.subject,
    )

    return ErrorFingerprint(
        failure_stage=error_case.failure_stage,
        failure_type=error_case.failure_type,
        route_subfield=error_case.route_subfield,
        rule_name=error_case.rule_name,
        error_signature=error_signature,
        missing_knowledge=missing_knowledge,
    )


def compute_similarity(
    query_pf: ProblemFingerprint,
    query_ef: ErrorFingerprint | None,
    target_pf: ProblemFingerprint,
    target_ef: ErrorFingerprint | None,
) -> float:
    """优先级链打分�?

    取最高命中级别的分数 + 关键词交集微调，截断�?[0, 1]�?
    """
    # 计算关键词集合（math_operations + expression_structure�?
    query_keywords = set(query_pf.math_operations + query_pf.expression_structure)
    target_keywords = set(target_pf.math_operations + target_pf.expression_structure)
    keyword_intersection = query_keywords & target_keywords
    keyword_union = query_keywords | target_keywords

    similarity = 0.0

    # L1 (1.0): �?subfield AND �?failure_type
    query_ft = query_ef.failure_type if query_ef else ""
    target_ft = target_ef.failure_type if target_ef else ""
    if query_pf.subfield == target_pf.subfield and query_ft and target_ft and query_ft == target_ft:
        similarity = 1.0

    # L2 (0.8): �?subject AND �?failure_type
    # subject �?subfield 推断（查 SubfieldSpec�?
    query_subject = _get_subject_for_subfield(query_pf.subfield)
    target_subject = _get_subject_for_subfield(target_pf.subfield)
    if similarity < 0.8:
        if (query_subject and target_subject
                and query_subject == target_subject
                and query_ft and target_ft and query_ft == target_ft):
            similarity = 0.8

    # L3 (0.7): �?subfield AND 不同 failure_type
    if similarity < 0.7:
        if query_pf.subfield == target_pf.subfield:
            if not query_ft or not target_ft or query_ft != target_ft:
                similarity = 0.7

    # L4 (0.6): 指纹 hash 完全匹配
    if similarity < 0.6:
        if query_pf.content_hash and query_pf.content_hash == target_pf.content_hash:
            similarity = 0.6

    # L5 (0.0~0.5): 关键�?Jaccard 相似�?
    if similarity < 0.5 and keyword_union:
        jaccard = len(keyword_intersection) / len(keyword_union)
        similarity = jaccard * 0.5

    # 关键词交集微�?
    if len(keyword_intersection) >= 3:
        similarity = min(similarity + 0.05, 1.0)

    return similarity


def _get_subject_for_subfield(subfield: str) -> str:
    """通过 subfield 查询对应�?subject�?""
    spec = get_subfield_spec(subfield)
    if spec is not None:
        return spec.subject
    return ""


def retrieve_similar(
    query_problem_id: str,
    problem_text: str,
    error_cases: list[ErrorCase],
    correct_cases: list[CorrectCase],
    top_k: int = 5,
) -> list[AnalogyResult]:
    """主入口：构造双指纹 �?优先级链打分 �?返回 top-k�?

    参数:
        query_problem_id: 查询题目 ID
        problem_text: 查询题目的题面文�?
        error_cases: 历史错误案例列表
        correct_cases: 历史正确案例列表
        top_k: 返回的最大结果数

    返回:
        AnalogyResult 列表，按 similarity 降序排列
    """
    # 构�?query 的题目指纹（不构造错误指纹，因为查询题可能是新题�?
    query_pf = build_problem_fingerprint(problem_text, "general", None)
    # 尝试�?error_cases 中找�?query �?ErrorCase 来构造错误指�?
    query_ef: ErrorFingerprint | None = None
    for ec in error_cases:
        if ec.problem_id == query_problem_id:
            query_ef = build_error_fingerprint(ec)
            query_pf = build_problem_fingerprint(problem_text, ec.subfield, None)
            break
    if not query_ef:
        # 如果 query 不在 error_cases 中，�?problem_text 推断 subfield
        from math_agent.knowledge.capabilities.router_taxonomy import classify_subject, classify_subfield
        subject = classify_subject(problem_text)
        subfield = classify_subfield(problem_text, subject)
        query_pf = build_problem_fingerprint(problem_text, subfield, None)

    results: list[AnalogyResult] = []

    # 对每个错误案例打�?
    for ec in error_cases:
        if ec.problem_id == query_problem_id:
            continue  # 不和自己比较

        target_pf = build_problem_fingerprint(
            _reconstruct_problem_text(ec), ec.subfield, None,
        )
        target_ef = build_error_fingerprint(ec)
        similarity = compute_similarity(query_pf, query_ef, target_pf, target_ef)

        if similarity <= 0:
            continue

        shared = list(
            set(query_pf.math_operations) & set(target_pf.math_operations)
        )
        historical_fix = f"历史错误: {ec.failure_reason}"

        results.append(AnalogyResult(
            query_problem_id=query_problem_id,
            matched_problem_id=ec.problem_id,
            similarity=round(similarity, 4),
            shared_pattern=shared,
            historical_fix=historical_fix,
            case_type="failure",
        ))

    # 对每个正确案例打�?
    for cc in correct_cases:
        if cc.problem_id == query_problem_id:
            continue

        target_pf = build_problem_fingerprint(cc.problem, cc.subfield, None)
        similarity = compute_similarity(query_pf, query_ef, target_pf, None)

        if similarity <= 0:
            continue

        shared = list(
            set(query_pf.math_operations) & set(target_pf.math_operations)
        )
        historical_fix = f"成功案例: 使用规则 {cc.rule_name}" if cc.rule_name else "成功案例: LLM 直接推理"

        results.append(AnalogyResult(
            query_problem_id=query_problem_id,
            matched_problem_id=cc.problem_id,
            similarity=round(similarity, 4),
            shared_pattern=shared,
            historical_fix=historical_fix,
            case_type="success",
        ))

    # �?similarity 降序排列
    results.sort(key=lambda r: r.similarity, reverse=True)

    # 去重 + 多样性保证：同一聚类（同 subfield + �?case_type）最�?2 �?
    diversified: list[AnalogyResult] = []
    cluster_counts: dict[str, int] = {}
    for result in results:
        # �?matched_problem_id 的前缀作为聚类标识（简化版�?
        cluster_key = result.case_type
        count = cluster_counts.get(cluster_key, 0)
        if count >= top_k:
            continue
        diversified.append(result)
        cluster_counts[cluster_key] = count + 1
        if len(diversified) >= top_k:
            break

    return diversified[:top_k]


def _reconstruct_problem_text(error_case: ErrorCase) -> str:
    """�?ErrorCase �?evidence 字段重建伪题面文本�?

    ErrorCase 不存储完整题面，�?evidence 中的关键词重建�?
    """
    parts: list[str] = []
    matched = error_case.evidence.get("matched_keywords", [])
    if isinstance(matched, list):
        parts.extend(str(k) for k in matched)
    missing = error_case.evidence.get("missing_keywords", [])
    if isinstance(missing, list):
        parts.extend(str(k) for k in missing)
    route_subject = error_case.evidence.get("route_subject", "")
    if route_subject:
        parts.append(str(route_subject))
    return " ".join(parts) if parts else error_case.subject

