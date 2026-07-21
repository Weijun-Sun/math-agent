"""匹配与差距计算层。

把知识库的每个关键词与 router 的 subject / subfield 规格做匹配，逐小类、逐大类
聚合覆盖率，并产出结构化结果 ``CoverageReport``。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from tools.router_coverage.loader import RouterIndex, SubcategorySpec

# 状态常量
STATUS_GAP = "GAP"
STATUS_PARTIAL = "PARTIAL"
STATUS_COVERED = "COVERED"

# 完全 GAP 大类的建议 subject id 硬映射（仅作建议示例，命中即采用）。
_MAJOR_TO_SUGGESTED = {
    "高等代数": "advanced_algebra",
    "回归分析": "regression_analysis",
    "线性回归": "linear_regression",
}


@dataclass
class KeywordStat:
    """单个关键词的匹配情况。"""

    keyword: str
    lower: str
    matched_subjects: tuple[str, ...]
    covered: bool


@dataclass
class SubcategoryResult:
    """单个小类的覆盖分析结果。"""

    code: str
    major: str
    name: str
    total_kw: int
    matched_kw: int
    coverage: float
    status: str
    matched_subjects: tuple[str, ...]
    unmatched_keywords: tuple[str, ...]
    keyword_stats: tuple[KeywordStat, ...] = field(default_factory=tuple)


@dataclass
class MajorResult:
    """单个数学大类的聚合结果。"""

    major: str
    status: str
    subcategory_count: int
    covered_count: int
    mapped_subjects: tuple[str, ...]


@dataclass
class CoverageReport:
    """整体覆盖差距报告（结构化，可直接序列化）。"""

    threshold: float
    overview: dict[str, Any]
    majors: list[MajorResult]
    subcategories: list[SubcategoryResult]
    top_unmatched: list[tuple[str, int, str]]
    unreferenced_subjects: list[str]
    suggestions: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        """转换为纯 dict，便于 JSON 序列化。"""
        return {
            "threshold": self.threshold,
            "overview": self.overview,
            "majors": [vars(m) for m in self.majors],
            "subcategories": [
                {
                    "code": s.code,
                    "major": s.major,
                    "name": s.name,
                    "total_kw": s.total_kw,
                    "matched_kw": s.matched_kw,
                    "coverage": s.coverage,
                    "status": s.status,
                    "matched_subjects": list(s.matched_subjects),
                    "unmatched_keywords": list(s.unmatched_keywords),
                    "keyword_stats": [
                        {
                            "keyword": k.keyword,
                            "lower": k.lower,
                            "matched_subjects": list(k.matched_subjects),
                            "covered": k.covered,
                        }
                        for k in s.keyword_stats
                    ],
                }
                for s in self.subcategories
            ],
            "top_unmatched": [
                {"keyword": k, "count": c, "raw": r} for (k, c, r) in self.top_unmatched
            ],
            "unreferenced_subjects": list(self.unreferenced_subjects),
            "suggestions": self.suggestions,
        }


def _classify_status(total: int, matched: int, threshold: float) -> str:
    """根据总数 / 命中数与阈值给出小类状态。"""
    if total == 0:
        return STATUS_GAP
    coverage = matched / total
    if coverage >= threshold:
        return STATUS_COVERED
    if coverage == 0.0:
        return STATUS_GAP
    return STATUS_PARTIAL


def _slugify(major: str) -> str:
    """为 GAP 大类生成一个建议 subject id（ascii 优先，否则回退中文）。"""
    if major in _MAJOR_TO_SUGGESTED:
        return _MAJOR_TO_SUGGESTED[major]
    ascii_part = "".join(ch if ch.isascii() and (ch.isalnum() or ch == "_") else "" for ch in major)
    if ascii_part:
        return ascii_part.lower()
    return "new_" + major


def analyze(
    kb: dict[str, SubcategorySpec],
    router: RouterIndex,
    threshold: float = 0.5,
) -> CoverageReport:
    """对知识库执行覆盖差距分析。

    Args:
        kb: ``小类代码 -> SubcategorySpec``（通常由 ``load_knowledge_base`` 产出）。
        router: 已加载的 ``RouterIndex``。
        threshold: 判定 COVERED 的覆盖率阈值（默认 0.5）。

    Returns:
        完整的 ``CoverageReport`` 结构化结果。
    """
    sub_results: list[SubcategoryResult] = []
    unmatched_freq: dict[str, int] = {}
    unmatched_raw: dict[str, str] = {}
    subject_refs: dict[str, int] = {sid: 0 for sid in router.subject_ids()}
    major_map: dict[str, list[SubcategoryResult]] = {}

    for code, spec in kb.items():
        kw_stats: list[KeywordStat] = []
        matched_subjects: set[str] = set()
        unmatched: list[str] = []
        matched_kw = 0

        for kw in spec.keywords:
            subj = router.match_keyword(kw)
            covered = len(subj) > 0
            kw_stats.append(
                KeywordStat(
                    keyword=kw,
                    lower=kw.lower(),
                    matched_subjects=tuple(sorted(subj)),
                    covered=covered,
                )
            )
            if covered:
                matched_kw += 1
                matched_subjects |= subj
                for s in subj:
                    subject_refs[s] = subject_refs.get(s, 0) + 1
            else:
                unmatched.append(kw)
                low = kw.lower()
                unmatched_freq[low] = unmatched_freq.get(low, 0) + 1
                unmatched_raw[low] = kw

        total = len(spec.keywords)
        coverage = (matched_kw / total) if total else 0.0
        status = _classify_status(total, matched_kw, threshold)
        res = SubcategoryResult(
            code=code,
            major=spec.major or "（未指定）",
            name=spec.name,
            total_kw=total,
            matched_kw=matched_kw,
            coverage=round(coverage, 4),
            status=status,
            matched_subjects=tuple(sorted(matched_subjects)),
            unmatched_keywords=tuple(unmatched),
            keyword_stats=tuple(kw_stats),
        )
        sub_results.append(res)
        major_map.setdefault(res.major, []).append(res)

    # ---- 大类聚合 ----
    majors: list[MajorResult] = []
    for major, subs in major_map.items():
        direct = router.match_keyword(major)
        mapped: set[str] = set(direct)
        covered_count = 0
        all_gap = True
        for s in subs:
            mapped |= set(s.matched_subjects)
            if s.status == STATUS_COVERED:
                covered_count += 1
                all_gap = False
            elif s.status == STATUS_PARTIAL:
                all_gap = False

        if direct or covered_count > 0:
            status = STATUS_COVERED
        elif all_gap:
            status = STATUS_GAP
        else:
            status = STATUS_PARTIAL

        majors.append(
            MajorResult(
                major=major,
                status=status,
                subcategory_count=len(subs),
                covered_count=covered_count,
                mapped_subjects=tuple(sorted(mapped)),
            )
        )
    majors.sort(key=lambda m: (m.status != STATUS_GAP, m.major))

    # ---- 概览 ----
    total_subs = len(sub_results)
    covered = sum(1 for s in sub_results if s.status == STATUS_COVERED)
    partial = sum(1 for s in sub_results if s.status == STATUS_PARTIAL)
    gap = sum(1 for s in sub_results if s.status == STATUS_GAP)
    total_kw_all = sum(s.total_kw for s in sub_results)
    matched_kw_all = sum(s.matched_kw for s in sub_results)
    overall_cov = (matched_kw_all / total_kw_all * 100) if total_kw_all else 0.0

    overview = {
        "total_subcategories": total_subs,
        "covered": covered,
        "partial": partial,
        "gap": gap,
        "total_keywords": total_kw_all,
        "matched_keywords": matched_kw_all,
        "overall_coverage_pct": round(overall_cov, 2),
        "total_majors": len(majors),
        "covered_majors": sum(1 for m in majors if m.status == STATUS_COVERED),
        "gap_majors": sum(1 for m in majors if m.status == STATUS_GAP),
        "partial_majors": sum(1 for m in majors if m.status == STATUS_PARTIAL),
    }

    # ---- 未覆盖高频关键词 Top20 ----
    top_unmatched = sorted(
        ((low, cnt, unmatched_raw[low]) for low, cnt in unmatched_freq.items()),
        key=lambda x: (-x[1], x[0]),
    )[:20]

    # ---- 反向检查：未被任何小类引用的 router subject ----
    unreferenced = [sid for sid, c in subject_refs.items() if c == 0]

    # ---- 建议 ----
    gap_majors = [m.major for m in majors if m.status == STATUS_GAP]
    partial_majors = [m.major for m in majors if m.status == STATUS_PARTIAL]
    subjects_to_expand: list[dict[str, Any]] = []
    for sid in router.subject_ids():
        refs = subject_refs.get(sid, 0)
        served = [
            m.major for m in majors if sid in m.mapped_subjects and m.status != STATUS_COVERED
        ]
        if refs > 0 and served:
            subjects_to_expand.append(
                {"subject": sid, "ref_count": refs, "gap_or_partial_majors": served}
            )

    suggestions = {
        "add_subjects_for_gap_majors": [
            {
                "major": m,
                "suggested_subject_id": _slugify(m),
                "suggested_labels": [m],
            }
            for m in gap_majors
        ],
        "expand_subjects": subjects_to_expand,
        "partial_majors": partial_majors,
        "unreferenced_subjects": unreferenced,
    }

    return CoverageReport(
        threshold=threshold,
        overview=overview,
        majors=majors,
        subcategories=sub_results,
        top_unmatched=top_unmatched,
        unreferenced_subjects=unreferenced,
        suggestions=suggestions,
    )
