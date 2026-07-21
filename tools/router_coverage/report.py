"""报告渲染层：把 ``CoverageReport`` 渲染为 Markdown 与 JSON。"""

from __future__ import annotations

import json
from typing import Any

from tools.router_coverage.analyzer import (
    STATUS_COVERED,
    STATUS_GAP,
    STATUS_PARTIAL,
    CoverageReport,
)

_STATUS_BADGE = {
    STATUS_COVERED: "✅ COVERED",
    STATUS_PARTIAL: "🟡 PARTIAL",
    STATUS_GAP: "🔴 GAP",
}


def render_markdown(report: CoverageReport) -> str:
    """渲染 Markdown 报告。"""
    o = report.overview
    lines: list[str] = []

    # 1. 概览
    lines.append("# Router 覆盖差距报告")
    lines.append("")
    lines.append("## 1. 概览")
    lines.append("")
    lines.append(f"- **小类总数**：{o['total_subcategories']}")
    lines.append(f"- **COVERED**：{o['covered']}　**PARTIAL**：{o['partial']}　**GAP**：{o['gap']}")
    lines.append(f"- **整体覆盖率**：{o['overall_coverage_pct']}% （命中关键词 {o['matched_keywords']} / 总关键词 {o['total_keywords']}）")
    lines.append(f"- **数学大类数**：{o['total_majors']}（COVERED {o['covered_majors']} / PARTIAL {o['partial_majors']} / GAP {o['gap_majors']}）")
    lines.append(f"- **判定阈值**：coverage ≥ {report.threshold} 视为 COVERED")
    lines.append("")

    # 2. 数学大类覆盖率
    lines.append("## 2. 数学大类覆盖率")
    lines.append("")
    lines.append("| 数学大类 | 映射 router 大类 | 状态 | 小类数 | 覆盖小类数 |")
    lines.append("| --- | --- | --- | ---: | ---: |")
    for m in report.majors:
        mapped = "、".join(m.mapped_subjects) if m.mapped_subjects else "—"
        badge = _STATUS_BADGE.get(m.status, m.status)
        lines.append(
            f"| {m.major} | {mapped} | {badge} | {m.subcategory_count} | {m.covered_count} |"
        )
    lines.append("")

    # 3. 覆盖差距明细（非 COVERED）
    lines.append("## 3. 覆盖差距明细（非 COVERED 小类）")
    lines.append("")
    gaps = [s for s in report.subcategories if s.status != STATUS_COVERED]
    if not gaps:
        lines.append("_所有小类均已覆盖。_")
    else:
        lines.append("| 小类代码 | 数学小类 | 所属大类 | 状态 | 覆盖率 | 未命中关键词 |")
        lines.append("| --- | --- | --- | --- | ---: | --- |")
        for s in sorted(gaps, key=lambda x: (x.status != STATUS_GAP, x.major, x.code)):
            badge = _STATUS_BADGE.get(s.status, s.status)
            unmatched = "、".join(s.unmatched_keywords) if s.unmatched_keywords else "—"
            lines.append(
                f"| {s.code} | {s.name} | {s.major} | {badge} | {s.coverage:.0%} | {unmatched} |"
            )
    lines.append("")

    # 4. 未覆盖高频关键词 Top20
    lines.append("## 4. 未覆盖高频关键词 Top20")
    lines.append("")
    if not report.top_unmatched:
        lines.append("_无未命中关键词。_")
    else:
        lines.append("| 排名 | 关键词 | 出现频次 |")
        lines.append("| ---: | --- | ---: |")
        for i, (low, cnt, raw) in enumerate(report.top_unmatched, start=1):
            display = raw if raw.lower() != low else low
            lines.append(f"| {i} | {display} | {cnt} |")
    lines.append("")

    # 5. 建议
    lines.append("## 5. 建议")
    lines.append("")
    s = report.suggestions

    lines.append("### 5.1 完全 GAP 的数学大类（建议新增 subject）")
    lines.append("")
    add = s.get("add_subjects_for_gap_majors", [])
    if not add:
        lines.append("_无完全 GAP 的大类。_")
    else:
        lines.append("| 数学大类 | 建议 subject id | 建议 label |")
        lines.append("| --- | --- | --- |")
        for item in add:
            labels = "、".join(item["suggested_labels"])
            lines.append(f"| {item['major']} | `{item['suggested_subject_id']}` | {labels} |")
    lines.append("")

    lines.append("### 5.2 需要扩充关键词 / patterns 的 subject")
    lines.append("")
    expand = s.get("expand_subjects", [])
    if not expand:
        lines.append("_无。_")
    else:
        lines.append("| subject | 被引用次数 | 服务但未完全覆盖的大类 |")
        lines.append("| --- | ---: | --- |")
        for item in expand:
            majors_str = "、".join(item["gap_or_partial_majors"])
            lines.append(f"| `{item['subject']}` | {item['ref_count']} | {majors_str} |")
    lines.append("")

    lines.append("### 5.3 未被任何小类引用的 router subject（反向检查）")
    lines.append("")
    unref = s.get("unreferenced_subjects", [])
    if not unref:
        lines.append("_所有 subject 均被知识库关键词引用。_")
    else:
        lines.append("、".join(f"`{u}`" for u in unref))
    lines.append("")

    return "\n".join(lines)


def render_json(report: CoverageReport) -> str:
    """渲染 JSON 报告（``ensure_ascii=False`` 保留中文）。"""
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, sort_keys=False)
