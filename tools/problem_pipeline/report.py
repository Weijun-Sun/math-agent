"""汇总报告生成模块：错误类型分布、各 subfield 错误率、高频聚类、候选规则清单。

输出 Markdown 格式报告，含可执行的 Next Actions。
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from typing import Any

from tools.problem_pipeline.schemas import (
    Cluster,
    CorrectCase,
    ErrorCase,
    RuleCandidate,
)


def _error_type_distribution(error_cases: list[ErrorCase]) -> list[tuple[str, int]]:
    """统计错误类型分布，按计数降序。"""
    counts = Counter(ec.failure_type for ec in error_cases)
    return sorted(counts.items(), key=lambda x: (-x[1], x[0]))


def _subfield_error_rate(
    error_cases: list[ErrorCase],
    correct_cases: list[CorrectCase],
) -> list[tuple[str, int, int, float]]:
    """计算各 subfield 错误率。

    返回: [(subfield, error_count, correct_count, error_rate)]
    """
    error_by_subfield: dict[str, int] = defaultdict(int)
    correct_by_subfield: dict[str, int] = defaultdict(int)

    for ec in error_cases:
        error_by_subfield[ec.subfield] += 1
    for cc in correct_cases:
        correct_by_subfield[cc.subfield] += 1

    all_subfields = set(error_by_subfield) | set(correct_by_subfield)
    result: list[tuple[str, int, int, float]] = []
    for subfield in sorted(all_subfields):
        err_count = error_by_subfield[subfield]
        correct_count = correct_by_subfield[subfield]
        total = err_count + correct_count
        rate = err_count / total if total > 0 else 0.0
        result.append((subfield, err_count, correct_count, rate))

    # 按错误率降序
    result.sort(key=lambda x: (-x[3], x[0]))
    return result


def generate_report(
    error_cases: list[ErrorCase],
    correct_cases: list[CorrectCase],
    clusters: list[Cluster],
    rule_candidates: list[RuleCandidate],
    suspected_errors: list[Any] | None = None,
) -> str:
    """生成 Markdown 汇总报告。

    参数:
        error_cases: 错误案例列表
        correct_cases: 正确案例列表
        clusters: 聚类列表
        rule_candidates: 候选规则列表
        suspected_errors: 疑似错误列表（可选）

    返回:
        Markdown 格式的报告字符串
    """
    lines: list[str] = []

    # 标题
    lines.append("# Problem Pipeline 分析报告")
    lines.append("")

    # 概览
    total_errors = len(error_cases)
    total_correct = len(correct_cases)
    total = total_errors + total_correct
    accuracy = total_correct / total if total > 0 else 0.0
    suspected_count = len(suspected_errors) if suspected_errors else 0

    lines.append("## 概览")
    lines.append("")
    lines.append(f"- 总题数: {total}")
    lines.append(f"- 正确: {total_correct}")
    lines.append(f"- 错误: {total_errors}")
    lines.append(f"- 疑似错误: {suspected_count}")
    lines.append(f"- 准确率: {accuracy:.2%}")
    lines.append("")

    # 错误类型分布
    lines.append("## 错误类型分布")
    lines.append("")
    distribution = _error_type_distribution(error_cases)
    if distribution:
        lines.append("| failure_type | 数量 | 占比 |")
        lines.append("| --- | ---: | ---: |")
        for ft, count in distribution:
            pct = count / total_errors * 100 if total_errors > 0 else 0.0
            lines.append(f"| `{ft}` | {count} | {pct:.1f}% |")
    else:
        lines.append("无错误案例。")
    lines.append("")

    # 各 subfield 错误率
    lines.append("## 各子领域错误率")
    lines.append("")
    subfield_rates = _subfield_error_rate(error_cases, correct_cases)
    if subfield_rates:
        lines.append("| subfield | 错误 | 正确 | 错误率 |")
        lines.append("| --- | ---: | ---: | ---: |")
        for subfield, err, correct, rate in subfield_rates:
            lines.append(f"| `{subfield}` | {err} | {correct} | {rate:.1%} |")
    else:
        lines.append("无 subfield 数据。")
    lines.append("")

    # 高频聚类
    lines.append("## 高频错误聚类")
    lines.append("")
    top_clusters = clusters[:10]  # 最多展示 10 个
    if top_clusters:
        for cluster in top_clusters:
            cf = cluster.common_features
            common_route = cf.get("common_route_subfield", "N/A")
            common_rule = cf.get("common_rule_name", "N/A")
            avg_conf = cf.get("avg_confidence", 0.0)
            missing = cf.get("missing_knowledge", "N/A")
            lines.append(f"### `{cluster.cluster_id}` ({cluster.member_count} 题)")
            lines.append(f"- failure_type: `{cluster.failure_type}`")
            lines.append(f"- common_route_subfield: `{common_route}`")
            lines.append(f"- common_rule_name: `{common_rule}`")
            lines.append(f"- avg_confidence: {avg_conf}")
            lines.append(f"- missing_knowledge: `{missing}`")
            lines.append(f"- members: {', '.join(cluster.members[:5])}" +
                         ("..." if len(cluster.members) > 5 else ""))
            lines.append("")
    else:
        lines.append("无高频聚类。")
        lines.append("")

    # 候选规则清单
    lines.append("## 候选规则清单")
    lines.append("")
    if rule_candidates:
        for rule in rule_candidates:
            action = rule.proposed_action
            lines.append(f"### `{rule.rule_id}` (confidence={rule.confidence}, support={rule.support})")
            lines.append(f"- scope: `{rule.scope}`")
            lines.append(f"- failure_type: `{rule.failure_type}`")
            lines.append(f"- trigger: {rule.trigger}")
            lines.append(f"- proposed_action: `{action.get('target_file', '')}` / `{action.get('target_component', '')}`")
            lines.append(f"- supporting_cases: {', '.join(rule.supporting_cases[:5])}" +
                         ("..." if len(rule.supporting_cases) > 5 else ""))
            if rule.counterexamples:
                lines.append(f"- counterexamples: {', '.join(rule.counterexamples)}")
            else:
                lines.append("- counterexamples: 无")
            lines.append(f"- status: `{rule.status}`")
            lines.append("")
    else:
        lines.append("无候选规则（未达到 support >= 3 门槛）。")
        lines.append("")

    # Next Actions
    lines.append("## Next Actions")
    lines.append("")
    if distribution:
        # 取最多的错误类型
        top_type = distribution[0][0]
        top_count = distribution[0][1]
        lines.append(f"1. **优先处理 `{top_type}`**（{top_count} 题）— 最常见的错误类型。")

        # 找对应的候选规则
        matching_rules = [r for r in rule_candidates if r.failure_type == top_type]
        if matching_rules:
            best_rule = matching_rules[0]
            action = best_rule.proposed_action
            lines.append(f"   - 候选规则 `{best_rule.rule_id}` 建议：修改 `{action.get('target_file', '')}` 的 `{action.get('target_component', '')}`。")
        else:
            lines.append(f"   - 当前无对应候选规则，需进一步分析根因。")

    if subfield_rates:
        worst_subfield = subfield_rates[0]
        if worst_subfield[3] > 0.3:
            lines.append(f"2. **关注子领域 `{worst_subfield[0]}`** — 错误率 {worst_subfield[3]:.0%}（{worst_subfield[1]} 错 / {worst_subfield[2]} 对）。")

    if suspected_errors:
        lines.append(f"3. **审查 {len(suspected_errors)} 条疑似错误** — 需人工确认答案。")

    if not distribution and not rule_candidates:
        lines.append("- 无错误案例，可扩展测试集或运行更难的数据分割。")

    lines.append("")
    lines.append("---")
    lines.append("*本报告由 problem_pipeline 自动生成，候选规则 status 均为 needs_review，需人工评审后采纳。*")

    return "\n".join(lines)


def write_report(path, report_text: str) -> None:
    """将报告写入文件。"""
    from pathlib import Path
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report_text + "\n", encoding="utf-8")


def write_jsonl(path, records: list) -> None:
    """将记录列表写入 JSONL 文件。"""
    from pathlib import Path
    import json
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            data = record.to_dict() if hasattr(record, "to_dict") else record
            f.write(json.dumps(data, ensure_ascii=False) + "\n")
