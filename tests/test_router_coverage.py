"""router_coverage 工具的冒烟测试。

不依赖那 3 个外部 Excel 文件：用 openpyxl 在临时目录构造最小知识库，
验证 loader（解析 / 合并 / 别名）+ analyzer（匹配 / 状态 / 聚合 / 建议）的基本逻辑。
"""

from __future__ import annotations

import openpyxl
import pytest

from tools.router_coverage.analyzer import (
    STATUS_COVERED,
    STATUS_GAP,
    STATUS_PARTIAL,
    analyze,
)
from tools.router_coverage.loader import (
    RouterIndex,
    load_knowledge_base,
    parse_keywords,
)

# ---------------------------------------------------------------------------
# 构造临时工作簿
# ---------------------------------------------------------------------------
_RULE_HEADERS = ["规则ID", "优先级", "数学大类", "数学小类", "小类代码", "触发关键词"]
_ENHANCE_HEADERS = ["增强ID", "类型", "数学大类", "数学小类", "小类代码", "别名或结构特征"]


def _build_workbook(path, rules, aliases=None):
    """用给定规则 / 别名构造一个最小 Excel（含题目分类规则 + 路由增强两个 sheet）。"""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "题目分类规则"
    ws["A1"] = "题目分类规则"  # 合并标题占位（读取时扫描跳过）
    ws["A2"] = "说明占位"
    for i, h in enumerate(_RULE_HEADERS, start=1):
        ws.cell(row=4, column=i, value=h)
    r = 5
    for rule in rules:
        ws.cell(row=r, column=1, value=rule.get("id", ""))
        ws.cell(row=r, column=2, value=rule.get("priority", ""))
        ws.cell(row=r, column=3, value=rule["major"])
        ws.cell(row=r, column=4, value=rule["name"])
        ws.cell(row=r, column=5, value=rule["code"])
        ws.cell(row=r, column=6, value=rule["keywords"])
        r += 1

    ws2 = wb.create_sheet("路由增强")
    ws2["A1"] = "分类路由增强项"
    for i, h in enumerate(_ENHANCE_HEADERS, start=1):
        ws2.cell(row=4, column=i, value=h)
    rr = 5
    for al in aliases or []:
        ws2.cell(row=rr, column=1, value=al.get("id", ""))
        ws2.cell(row=rr, column=2, value="英文别名组")
        ws2.cell(row=rr, column=3, value=al.get("major", ""))
        ws2.cell(row=rr, column=4, value=al.get("name", ""))
        ws2.cell(row=rr, column=5, value=al["code"])
        ws2.cell(row=rr, column=6, value=al["alias"])
        rr += 1

    wb.save(path)
    wb.close()


# ---------------------------------------------------------------------------
# parse_keywords
# ---------------------------------------------------------------------------
def test_parse_keywords_basic():
    assert parse_keywords("命题；proposition；逻辑") == ["命题", "proposition", "逻辑"]


def test_parse_keywords_case_insensitive_dedup():
    # 大小写视为同一关键词，保留首个原始形态
    assert parse_keywords("Logic；logic；LOGIC") == ["Logic"]


def test_parse_keywords_all_separators():
    assert parse_keywords("a，b；c,d") == ["a", "b", "c", "d"]


def test_parse_keywords_empty():
    assert parse_keywords("") == []
    assert parse_keywords(None) == []
    assert parse_keywords("  ；； ") == []


# ---------------------------------------------------------------------------
# RouterIndex 匹配
# ---------------------------------------------------------------------------
def _mock_router():
    return RouterIndex.from_specs(
        subjects=[
            {"subject": "linear_algebra", "labels": ("线性代数", "linear algebra"), "patterns": (r"matrix",)},
            {"subject": "discrete_math", "labels": ("离散数学", "discrete math"), "patterns": (r"graph|logic",)},
        ],
        subfields=[
            {"subfield": "eigen", "subject": "linear_algebra", "labels": ("特征值",), "patterns": (r"eigen",)},
        ],
    )


def test_router_match_label_and_pattern_and_subfield():
    router = _mock_router()
    assert router.match_keyword("线性代数") == {"linear_algebra"}
    assert router.match_keyword("matrix") == {"linear_algebra"}  # pattern
    assert router.match_keyword("graph") == {"discrete_math"}  # pattern
    assert router.match_keyword("特征值") == {"linear_algebra"}  # subfield label -> subject
    assert router.match_keyword("triangle") == set()  # 未命中


def test_router_match_substring_label():
    # ASCII label 必须作为独立整词出现，子串不再命中（消除 algebra ⊂ abstract algebra 误命中）
    router = RouterIndex.from_specs(
        subjects=[{"subject": "x", "labels": ("abstract algebra",), "patterns": ()}]
    )
    assert router.match_keyword("abstract algebra") == {"x"}
    assert router.match_keyword("algebra") == set()


def test_router_ascii_whole_word_boundary():
    # 纯 ASCII：label / pattern 必须是关键词中的独立整词，消除子串误命中。
    router = RouterIndex.from_specs(
        subjects=[
            {"subject": "complex_analysis", "labels": ("complex analysis",), "patterns": (r"residue|complex",)},
            {"subject": "abstract_algebra", "labels": ("abstract algebra",), "patterns": (r"group|ring|field",)},
            {"subject": "number_theory", "labels": ("number theory",), "patterns": ()},
            {"subject": "discrete_math", "labels": ("discrete math",), "patterns": (r"graph|logic",)},
        ],
        subfields=[
            {"subfield": "ord", "subject": "number_theory", "labels": ("order",), "patterns": ()},
        ],
    )
    # 整词命中：保留
    assert router.match_keyword("graph theory") == {"discrete_math"}   # graph 整词（pattern）
    assert router.match_keyword("partial order") == {"number_theory"}    # order 整词（label）
    assert router.match_keyword("abstract algebra") == {"abstract_algebra"}  # algebra 整词（label）
    assert router.match_keyword("residue") == {"complex_analysis"}      # residue 整词（pattern）
    # 子串误命中：消除
    assert router.match_keyword("complexity") == set()   # complex ⊄ complexity
    assert router.match_keyword("turing machine") == set()  # ring ⊄ turing
    assert router.match_keyword("cosets") == set()        # set ⊄ cosets


def test_router_cjk_substring_kept():
    # 中文（CJK）仍保留双向子串匹配；CJK pattern 分支也保持子串。
    router = RouterIndex.from_specs(
        subjects=[{"subject": "pde", "labels": ("微分方程",), "patterns": (r"微分|偏微分",)}]
    )
    assert router.match_keyword("微分") == {"pde"}        # 微分 ⊂ 微分方程（label）
    assert router.match_keyword("微分方程") == {"pde"}  # 相等
    assert router.match_keyword("偏微分方程") == {"pde"}  # 偏微分方程 ⊃ 偏微分（pattern 分支子串）


# ---------------------------------------------------------------------------
# loader：解析 / 合并 / 别名 / 跳过空行
# ---------------------------------------------------------------------------
def test_load_rules_and_aliases(tmp_path):
    p = tmp_path / "kb.xlsx"
    _build_workbook(
        p,
        rules=[
            {"id": "R1", "major": "高等代数", "name": "矩阵理论", "code": "HA-MAT", "keywords": "矩阵；matrix"},
            {"id": "R2", "major": "离散数学", "name": "图论", "code": "DM-GRAPH", "keywords": "图论；graph"},
            {"id": "R3", "major": "几何", "name": "点线面", "code": "GE-PL", "keywords": "三角形；triangle"},
        ],
        aliases=[
            {"id": "A1", "major": "离散数学", "name": "图论", "code": "DM-GRAPH", "alias": "topology；network"},
        ],
    )
    kb = load_knowledge_base([str(p)])
    assert set(kb.keys()) == {"HA-MAT", "DM-GRAPH", "GE-PL"}
    # 别名已并入对应小类
    assert "topology" in [k.lower() for k in kb["DM-GRAPH"].keywords]


def test_merge_across_files(tmp_path):
    p1 = tmp_path / "a.xlsx"
    p2 = tmp_path / "b.xlsx"
    _build_workbook(p1, [{"id": "R1", "major": "M", "name": "N1", "code": "C1", "keywords": "alpha；beta"}])
    _build_workbook(p2, [{"id": "R2", "major": "M", "name": "N1", "code": "C1", "keywords": "gamma"}])
    kb = load_knowledge_base([str(p1), str(p2)])
    assert kb["C1"].keywords == ["alpha", "beta", "gamma"]
    assert set(kb["C1"].source_files) == {"a.xlsx", "b.xlsx"}


def test_skip_empty_rule_id(tmp_path):
    p = tmp_path / "kb.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "题目分类规则"
    ws["A1"] = "题目分类规则"
    for i, h in enumerate(_RULE_HEADERS, start=1):
        ws.cell(row=4, column=i, value=h)
    ws.cell(row=5, column=1, value="R1")
    ws.cell(row=5, column=3, value="M")
    ws.cell(row=5, column=4, value="N1")
    ws.cell(row=5, column=5, value="C1")
    ws.cell(row=5, column=6, value="alpha")
    # 第 6 行规则ID 为空 -> 应跳过
    ws.cell(row=6, column=3, value="M")
    ws.cell(row=6, column=5, value="C2")
    ws.cell(row=6, column=6, value="beta")
    ws.cell(row=7, column=1, value="R2")
    ws.cell(row=7, column=3, value="M")
    ws.cell(row=7, column=4, value="N2")
    ws.cell(row=7, column=5, value="C2")
    ws.cell(row=7, column=6, value="beta")
    wb.save(p)
    wb.close()
    kb = load_knowledge_base([str(p)])
    assert set(kb.keys()) == {"C1", "C2"}


# ---------------------------------------------------------------------------
# analyzer：端到端
# ---------------------------------------------------------------------------
def test_analyze_end_to_end(tmp_path):
    p = tmp_path / "kb.xlsx"
    _build_workbook(
        p,
        rules=[
            {"id": "R1", "major": "高等代数", "name": "矩阵理论", "code": "HA-MAT", "keywords": "矩阵；matrix"},
            {"id": "R2", "major": "离散数学", "name": "图论", "code": "DM-GRAPH", "keywords": "离散；discrete；graph；logic"},
            {"id": "R3", "major": "几何", "name": "点线面", "code": "GE-PL", "keywords": "三角形；triangle"},
        ],
        aliases=[
            {"id": "A1", "major": "离散数学", "name": "图论", "code": "DM-GRAPH", "alias": "topology；network"},
        ],
    )
    kb = load_knowledge_base([str(p)])
    router = _mock_router()
    report = analyze(kb, router, threshold=0.5)

    by_code = {s.code: s for s in report.subcategories}
    # 小类状态
    assert by_code["HA-MAT"].status == STATUS_COVERED
    assert by_code["DM-GRAPH"].status == STATUS_COVERED
    assert by_code["GE-PL"].status == STATUS_GAP

    # 整体覆盖率（基于 mock router：linear_algebra 的 label 为「线性代数」不含「矩阵」，
    # discrete_math 的 label 为「discrete math」——收紧后「矩阵」「discrete」不再子串命中，
    # 仅整词/patterns 命中）：
    #   HA-MAT 矩阵(未)/matrix(命中) -> 1/2
    #   DM-GRAPH 离散(整词⊂离散数学)/graph/logic 命中 3，discrete/topology/network 未命中 -> 3/6
    #   GE-PL 三角形/triangle 未命中 -> 0/2
    #   合计命中 4 / 总 10 = 40%
    assert report.overview["total_subcategories"] == 3
    assert report.overview["overall_coverage_pct"] == pytest.approx(40.0, abs=0.05)

    # 大类聚合
    by_major = {m.major: m for m in report.majors}
    assert by_major["几何"].status == STATUS_GAP
    assert by_major["高等代数"].status == STATUS_COVERED  # 子小类 COVERED
    assert by_major["离散数学"].status == STATUS_COVERED

    # 反向检查：两个 subject 都被引用
    assert report.unreferenced_subjects == []

    # 建议：几何为完全 GAP 大类
    gap_majors = [g["major"] for g in report.suggestions["add_subjects_for_gap_majors"]]
    assert "几何" in gap_majors

    # Top 未覆盖关键词含 triangle
    unmatched_kw = {k for (k, _c, _r) in report.top_unmatched}
    assert "triangle" in unmatched_kw


def test_status_threshold_boundary():
    router = RouterIndex.from_specs(
        subjects=[{"subject": "x", "labels": ("kw",), "patterns": ()}]
    )
    from tools.router_coverage.loader import SubcategorySpec

    kb_covered = {"C": SubcategorySpec(code="C", major="M", name="n", keywords=["kw", "other"])}
    rep = analyze(kb_covered, router, threshold=0.5)
    # 1/2 = 0.5 >= 0.5 -> COVERED
    assert rep.subcategories[0].status == STATUS_COVERED

    kb_partial = {"C": SubcategorySpec(code="C", major="M", name="n", keywords=["kw", "a", "b"])}
    rep2 = analyze(kb_partial, router, threshold=0.5)
    # 1/3 -> PARTIAL
    assert rep2.subcategories[0].status == STATUS_PARTIAL
