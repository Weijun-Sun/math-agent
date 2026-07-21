"""错误聚类模块：三级聚类 → 共同特征统计。

聚类层级：
1. 按 subfield 分组
2. 在每组内按 failure_type 分组
3. 在每 (subfield, failure_type) 组内按指纹 hash 聚类
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from typing import Any

from tools.problem_pipeline.normalize import (
    extract_expression_structure,
    extract_math_keywords,
    infer_missing_knowledge,
)
from tools.problem_pipeline.schemas import Cluster, ErrorCase


def compute_fingerprint_hash(error_case: ErrorCase, problem_text: str) -> str:
    """计算单条 ErrorCase 的指纹 hash。

    将题目关键词 + 表达式结构 + 错误类型 + route_subfield + rule_name
    拼接后取 sha256 前 8 位。
    """
    keywords = extract_math_keywords(problem_text)
    structures = extract_expression_structure({}, problem_text)

    # 拼接关键字段
    parts = [
        error_case.subfield,
        error_case.failure_type,
        error_case.route_subfield,
        error_case.rule_name,
        ",".join(sorted(keywords)),
        ",".join(sorted(structures)),
    ]
    combined = "|".join(parts)
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()[:8]


def compute_common_features(members: list[ErrorCase]) -> dict[str, Any]:
    """统计聚类成员的共同特征。

    返回包含以下字段的 dict:
    - common_route_subfield: 共同的 route_subfield
    - common_rule_name: 共同的 rule_name
    - common_subject: 共同的 subject
    - avg_confidence: 平均置信度
    - keyword_frequency: 关键词频率统计
    - missing_knowledge: 推断的缺失知识点
    """
    if not members:
        return {}

    # 共同 route_subfield
    route_subfields = [m.route_subfield for m in members if m.route_subfield]
    common_route_subfield = ""
    if route_subfields:
        subfield_counts: dict[str, int] = defaultdict(int)
        for rs in route_subfields:
            subfield_counts[rs] += 1
        # 取出现频率最高的
        common_route_subfield = max(subfield_counts, key=subfield_counts.get)

    # 共同 rule_name
    rule_names = [m.rule_name for m in members if m.rule_name]
    common_rule_name = ""
    if rule_names:
        rule_counts: dict[str, int] = defaultdict(int)
        for rn in rule_names:
            rule_counts[rn] += 1
        common_rule_name = max(rule_counts, key=rule_counts.get)

    # 共同 subject
    subjects = [m.subject for m in members if m.subject]
    common_subject = ""
    if subjects:
        subject_counts: dict[str, int] = defaultdict(int)
        for s in subjects:
            subject_counts[s] += 1
        common_subject = max(subject_counts, key=subject_counts.get)

    # 平均置信度
    avg_confidence = sum(m.confidence for m in members) / len(members)

    # 关键词频率统计（从 evidence 中提取）
    keyword_freq: dict[str, int] = defaultdict(int)
    for m in members:
        matched = m.evidence.get("matched_keywords", [])
        if isinstance(matched, list):
            for kw in matched:
                keyword_freq[str(kw)] += 1
        missing = m.evidence.get("missing_keywords", [])
        if isinstance(missing, list):
            for kw in missing:
                keyword_freq[str(kw)] += 1

    # 推断缺失知识点
    first_member = members[0]
    missing_knowledge = infer_missing_knowledge(
        first_member.failure_type,
        first_member.subfield,
        first_member.route_subfield,
        first_member.rule_name,
        first_member.subject,
    )

    return {
        "common_route_subfield": common_route_subfield,
        "common_rule_name": common_rule_name,
        "common_subject": common_subject,
        "avg_confidence": round(avg_confidence, 4),
        "keyword_frequency": dict(keyword_freq),
        "missing_knowledge": missing_knowledge,
        "member_count": len(members),
    }


def cluster_errors(error_cases: list[ErrorCase]) -> list[Cluster]:
    """主入口：按 subfield → failure_type → 指纹 hash 三级聚类。

    过滤掉 member_count < 2 的聚类。
    """
    if not error_cases:
        return []

    # 第一级：按 subfield 分组
    by_subfield: dict[str, list[ErrorCase]] = defaultdict(list)
    for ec in error_cases:
        by_subfield[ec.subfield].append(ec)

    clusters: list[Cluster] = []

    for subfield, subfield_group in by_subfield.items():
        # 第二级：按 failure_type 分组
        by_failure_type: dict[str, list[ErrorCase]] = defaultdict(list)
        for ec in subfield_group:
            by_failure_type[ec.failure_type].append(ec)

        for failure_type, ft_group in by_failure_type.items():
            # 第三级：按指纹 hash 聚类
            by_hash: dict[str, list[ErrorCase]] = defaultdict(list)
            for ec in ft_group:
                # 使用 problem_id 作为 problem_text 的代理（error_case 不存储完整题面）
                # 用 evidence 中的信息构造伪文本用于关键词提取
                pseudo_text = ec.evidence.get("matched_keywords", [])
                if isinstance(pseudo_text, list):
                    pseudo_text = " ".join(str(k) for k in pseudo_text)
                else:
                    pseudo_text = str(pseudo_text)
                fp_hash = compute_fingerprint_hash(ec, pseudo_text)
                by_hash[fp_hash].append(ec)

            for fp_hash, members in by_hash.items():
                # 过滤 member_count < 2
                if len(members) < 2:
                    continue

                member_ids = [m.problem_id for m in members]
                common_features = compute_common_features(members)
                cluster_id = f"{subfield}_{failure_type}_{fp_hash}"

                clusters.append(Cluster(
                    cluster_id=cluster_id,
                    subfield=subfield,
                    failure_type=failure_type,
                    members=member_ids,
                    member_count=len(members),
                    common_features=common_features,
                    fingerprint_hash=fp_hash,
                ))

    # 按 member_count 降序排列
    clusters.sort(key=lambda c: c.member_count, reverse=True)
    return clusters
