"""候选规则挖掘模块：聚类 → 统计高频特征 → 生成 trigger/action → 找反例 → 算置信度。

候选规则只生成建议（status=needs_review），绝不自动修改生产代码。
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from tools.problem_pipeline.error_cluster import cluster_errors, compute_common_features
from tools.problem_pipeline.schemas import (
    Cluster,
    CorrectCase,
    ErrorCase,
    RouteMismatch,
    RuleCandidate,
)


# proposed_action 映射表：failure_type → (target_file, target_component)
_PROPOSED_ACTION_MAP: dict[str, dict[str, str]] = {
    "route_error": {
        "target_file": "agent_core/router_taxonomy.py",
        "target_component": "SubjectSpec.patterns",
    },
    "subfield_error": {
        "target_file": "agent_core/router_taxonomy.py",
        "target_component": "SubfieldSpec.patterns",
    },
    "rule_missing": {
        "target_file": "agent_core/rule_solvers.py",
        "target_component": "RULE_CATALOG",
    },
    "rule_not_triggered": {
        "target_file": "agent_core/router_taxonomy.py",
        "target_component": "SubfieldSpec.patterns",
    },
    "rule_error": {
        "target_file": "agent_core/rule_solvers.py",
        "target_component": "solver_function",
    },
    "parse_error": {
        "target_file": "agent_core/router_taxonomy.py",
        "target_component": "SubjectSpec.patterns",
    },
    "model_reasoning_error": {
        "target_file": "agent_core/user_agent.py",
        "target_component": "policy_call",
    },
    "verify_error": {
        "target_file": "agent_core/user_agent.py",
        "target_component": "verifier_call",
    },
    "extract_error": {
        "target_file": "agent_core/answer_check.py",
        "target_component": "extract_answer",
    },
    "format_error": {
        "target_file": "agent_core/answer_check.py",
        "target_component": "normalize_text",
    },
    "data_error": {
        "target_file": "data/",
        "target_component": "pipeline",
    },
    "runtime_error": {
        "target_file": "agent_core/",
        "target_component": "error_handling",
    },
}

# 进入门槛
_MIN_SUPPORT: int = 3
_MIN_CONFIDENCE: float = 0.5
_MAX_CONFIDENCE: float = 0.95
# 路由信号稀疏（答案正确题本就少），支持度阈值低于普通错误的 3
_MIN_ROUTE_SUPPORT: int = 2


def generate_trigger(cluster_subfield: str, failure_type: str,
                     common_features: dict[str, Any]) -> str:
    """根据聚类特征生成可程序化判定的触发条件描述。

    参数:
        cluster_subfield: 聚类的子领域
        failure_type: 错误类型
        common_features: 共同特征 dict

    返回:
        触发条件描述字符串
    """
    common_route = common_features.get("common_route_subfield", "")
    common_rule = common_features.get("common_rule_name", "")
    keyword_freq = common_features.get("keyword_frequency", {})

    # 取频率最高的关键词
    top_keywords: list[str] = []
    if keyword_freq:
        sorted_keywords = sorted(keyword_freq.items(), key=lambda x: x[1], reverse=True)
        top_keywords = [k for k, v in sorted_keywords if v >= 2][:5]

    parts: list[str] = []
    if failure_type == "subfield_error" and common_route:
        parts.append(f"题目路由到 {common_route} 但应属于 {cluster_subfield}")
    elif failure_type == "route_error" and common_route:
        parts.append(f"在 {cluster_subfield} 领域题目大类路由错误（路由到 {common_route}）")
    elif failure_type == "rule_missing":
        parts.append(f"子领域 {cluster_subfield} 缺少规则定义")
    elif failure_type == "rule_not_triggered" and common_rule:
        parts.append(f"规则 {common_rule} 因 pattern 不匹配未被触发")
    elif failure_type == "rule_error" and common_rule:
        parts.append(f"规则 {common_rule} 计算结果错误")
    elif failure_type == "parse_error":
        parts.append(f"题目解析失败，problem_type 含 unknown")
    elif failure_type == "extract_error":
        parts.append("答案抽取失败，正确答案在文本中但未被抽取")
    elif failure_type == "format_error":
        parts.append("答案格式不匹配（仅格式差异）")
    elif failure_type == "verify_error":
        parts.append("验证器判断与实际答案正确性矛盾")
    elif failure_type == "model_reasoning_error":
        parts.append(f"LLM 在 {cluster_subfield} 推理错误")
    else:
        parts.append(f"在 {cluster_subfield} 领域出现 {failure_type}")

    if top_keywords:
        parts.append(f"（关键词: {', '.join(top_keywords)}）")

    return " ".join(parts)


def generate_proposed_action(failure_type: str, scope: str) -> dict[str, str]:
    """根据 failure_type 从映射表生成 proposed_action。

    参数:
        failure_type: 错误类型
        scope: 规则作用范围（通常是 subfield）

    返回:
        包含 target_file 和 target_component 的 dict
    """
    action = _PROPOSED_ACTION_MAP.get(failure_type, {
        "target_file": "agent_core/",
        "target_component": "general",
    })
    # 深拷贝避免修改映射表
    return {
        "target_file": action["target_file"],
        "target_component": action["target_component"],
        "scope": scope,
    }


def find_counterexamples(
    trigger_keywords: list[str],
    failure_type: str,
    scope: str,
    correct_cases: list[CorrectCase],
) -> list[str]:
    """在历史正确题中找反例。

    如果正确案例中存在满足触发条件但答案正确的题，即为反例。

    参数:
        trigger_keywords: 触发条件关键词
        failure_type: 错误类型
        scope: 规则作用范围
        correct_cases: 历史正确案例

    返回:
        反例的 problem_id 列表
    """
    counterexamples: list[str] = []
    for cc in correct_cases:
        # 检查是否在同一 scope（subfield）中
        if cc.subfield != scope:
            continue

        # 检查是否满足触发条件（关键词匹配）
        # 如果正确案例在同一子领域且包含触发关键词，说明触发条件不够精确
        problem_lower = cc.problem.lower()
        matched_any = any(kw.lower() in problem_lower for kw in trigger_keywords)
        if matched_any:
            counterexamples.append(cc.problem_id)
            if len(counterexamples) >= 5:
                break  # 最多找 5 个反例

    return counterexamples


def compute_rule_confidence(
    support: int,
    counterexample_count: int,
    avg_case_confidence: float,
) -> float:
    """计算候选规则的置信度。

    公式: confidence = (support / (support + counterexample_count)) * avg_case_confidence
    截断到 [0, _MAX_CONFIDENCE]。

    参数:
        support: 支持案例数
        counterexample_count: 反例数
        avg_case_confidence: 案例平均置信度

    返回:
        规则置信度 [0, 0.95]
    """
    if support == 0:
        return 0.0
    precision = support / (support + counterexample_count)
    confidence = precision * avg_case_confidence
    return min(confidence, _MAX_CONFIDENCE)


def mine_rules(
    error_cases: list[ErrorCase],
    correct_cases: list[CorrectCase],
    route_mismatches: list[RouteMismatch] | None = None,
) -> list[RuleCandidate]:
    """主入口：从错误案例挖掘候选规则。

    流程:
    1. 对 error_cases 聚类
    2. 对每个聚类统计高频特征
    3. 生成 trigger 和 proposed_action
    4. 在 correct_cases 中找反例
    5. 计算置信度
    6. 门槛检查（support >= 3, confidence >= 0.5）
    7. 输出 status=needs_review 的 RuleCandidate

    此外，若存在 route_mismatches（答案正确但 router 误路由的信号），则独立
    聚合为 router 改进候选规则（failure_type="route_mismatch"），与支持度阈值
    _MIN_ROUTE_SUPPORT 判定，即使 error_cases 为空也能产出候选。

    参数:
        error_cases: 错误案例列表
        correct_cases: 正确案例列表（用于找反例）
        route_mismatches: 「答案正确但路由错」信号列表（可选）

    返回:
        RuleCandidate 列表
    """
    candidates: list[RuleCandidate] = []
    # rule_seq 在路由分支与错误分支间共用，避免 rule_id 冲突
    rule_seq = 0

    # ============================================================
    # 路由分支：聚合 route_mismatch 信号（独立于 error-case 聚类路径）
    # ============================================================
    if route_mismatches:
        # 按 (expected_subject, route_subject) 分组
        groups: dict[tuple[str, str], list[RouteMismatch]] = defaultdict(list)
        for m in route_mismatches:
            groups[(m.expected_subject, m.route_subject)].append(m)

        for (expected_subject, route_subject), members in groups.items():
            if len(members) < _MIN_ROUTE_SUPPORT:
                continue

            member_count = len(members)
            scope = expected_subject or "general"

            trigger = (
                f"{member_count} 个 {expected_subject or '未知大类'} 类题被错误路由到 "
                f"{route_subject}（答案正确但路由错）"
            )
            if expected_subject == "general":
                trigger += "，建议确认是否需在 router_taxonomy.py 新增 subject 覆盖该中文大类"
            else:
                trigger += f"，建议为 {expected_subject} 在 SubjectSpec.patterns 中新增/扩充关键词"

            proposed_action = {
                "target_file": "agent_core/router_taxonomy.py",
                "target_component": "SubjectSpec.patterns",
                "scope": scope,
            }
            confidence = round(min(0.9, 0.4 + 0.1 * member_count), 4)

            rule_seq += 1
            rule_id = f"route_{expected_subject or 'general'}_{route_subject}_{rule_seq:03d}"

            candidates.append(RuleCandidate(
                rule_id=rule_id,
                scope=scope,
                failure_type="route_mismatch",
                trigger=trigger,
                proposed_action=proposed_action,
                supporting_cases=[m.problem_id for m in members],
                counterexamples=[],
                support=member_count,
                confidence=confidence,
                status="needs_review",
            ))

    # 无错误案例时，仅产出路由候选规则（若有）
    if not error_cases:
        candidates.sort(key=lambda r: r.confidence, reverse=True)
        return candidates

    # 1. 聚类
    clusters = cluster_errors(error_cases)

    # 如果聚类后仍有不足 2 人的单题，降级为按 (subfield, failure_type) 分组
    if not clusters:
        # 降级处理：不按指纹 hash，直接按 subfield + failure_type 聚
        groups: dict[tuple[str, str], list[ErrorCase]] = defaultdict(list)
        for ec in error_cases:
            groups[(ec.subfield, ec.failure_type)].append(ec)

        for (subfield, failure_type), members in groups.items():
            if len(members) < 1:
                continue
            common_features = compute_common_features(members)
            fp_hash = f"fallback_{subfield}_{failure_type}"
            clusters.append(Cluster(
                cluster_id=f"{subfield}_{failure_type}_{fp_hash[:8]}",
                subfield=subfield,
                failure_type=failure_type,
                members=[m.problem_id for m in members],
                member_count=len(members),
                common_features=common_features,
                fingerprint_hash=fp_hash,
            ))

    for cluster in clusters:
        # 2. 门槛检查：support >= 3
        support = cluster.member_count
        if support < _MIN_SUPPORT:
            continue

        scope = cluster.subfield
        failure_type = cluster.failure_type
        common_features = cluster.common_features

        # 3. 生成 trigger
        trigger = generate_trigger(scope, failure_type, common_features)

        # 4. 生成 proposed_action
        proposed_action = generate_proposed_action(failure_type, scope)

        # 5. 找反例
        keyword_freq = common_features.get("keyword_frequency", {})
        trigger_keywords = list(keyword_freq.keys()) if keyword_freq else [scope]
        counterexamples = find_counterexamples(
            trigger_keywords, failure_type, scope, correct_cases,
        )

        # 6. 计算置信度
        avg_confidence = common_features.get("avg_confidence", 0.5)
        confidence = compute_rule_confidence(
            support, len(counterexamples), avg_confidence,
        )

        # 7. 门槛检查：confidence >= 0.5
        if confidence < _MIN_CONFIDENCE:
            continue

        # 生成 rule_id
        rule_seq += 1
        rule_id = f"{scope}_{failure_type}_{rule_seq:03d}"

        candidates.append(RuleCandidate(
            rule_id=rule_id,
            scope=scope,
            failure_type=failure_type,
            trigger=trigger,
            proposed_action=proposed_action,
            supporting_cases=cluster.members,
            counterexamples=counterexamples,
            support=support,
            confidence=round(confidence, 4),
            status="needs_review",
        ))

    # 按 confidence 降序排列
    candidates.sort(key=lambda r: r.confidence, reverse=True)
    return candidates
