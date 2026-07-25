"""router_taxonomy 采纳规则聚焦回归测试�?

背景：engineer �?math_agent/router_taxonomy.py 的多�?SubjectSpec �?
patterns 元组�?*追加**了新关键词（数据扩充，未改函数逻辑，未改候选规则状态）�?
  - discrete_math（规�?route_discrete_math_general_001）支撑探�?216/217/218/219
  - operations_research（规�?route_operations_research_general_002）支撑探�?221/223
  - partial_differential_equations（PDE 长词优先）支撑探�?210
  - ordinary_differential_equations（追�?摄动"）支撑探�?211
  - functional_analysis（追�?Heine-Borel"）支撑探�?213
  - calculus（追�?勒贝格测�?）支撑探�?215

本文件用确定性代�?classify_subject 覆盖三个维度�?
  (a) 采纳规则正向断言 —�?12 道目标探针应路由到对应大�?
      （round-1: 216/217/218/219/221/223�?22 �?calculus subfield
       回退抢走修复�?operations_research�?25 �?abstract_algebra �?�?
       误命中修复为 general；本�? 210/211/213/215 四道残余全部修复�?
  (b) 冲突回归断言 —�?新增关键词不得劫持其它大类的�?
  (c) 残余误路由快�?—�?残余已清零，无残余锁�?
  (d) route_mismatch 数量�?12 降到 0 的数据驱动断言
      �?22 上轮修复�?25 上轮修复，本�?210/211/213/215 全部修复�?

测试依赖项目自带解释器与 data/probe_gap.jsonl，不触发任何 LLM 调用�?
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from math_agent.knowledge.capabilities.router_taxonomy import classify_subject, normalize_problem_type

# ---------------------------------------------------------------------------
# 数据加载
# ---------------------------------------------------------------------------
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_PROBE_GAP_PATH = _PROJECT_ROOT / "data" / "probe_gap.jsonl"
_HISTORICAL_MISMATCH_PATH = (
    _PROJECT_ROOT / "data" / "knowledge" / "probe_route_mismatches.jsonl"
)


def _load_probes() -> dict[int, dict]:
    """读取 data/probe_gap.jsonl，按 idx 建索引�?""
    probes: dict[int, dict] = {}
    for line in _PROBE_GAP_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        item = json.loads(line)
        probes[item["idx"]] = item
    return probes


PROBES = _load_probes()

# 残余误路由已全部清零（与历史基线 12 道对比，全部消失�?22 于上�?
# 修复�?25 于上轮修复，210/211/213/215 于本轮全部修复）
EXPECTED_RESIDUAL_IDS: set[int] = set()
# 历史基线（采纳前）共 12 �?
HISTORICAL_BASELINE_IDS = {
    210, 211, 213, 215, 216, 217, 218, 219, 221, 222, 223, 225,
}
# 本次采纳应修复的 10 道目标题�? + 4 本轮残余�?
ADOPTED_FIXED_IDS = {210, 211, 213, 215, 216, 217, 218, 219, 221, 223}


# ---------------------------------------------------------------------------
# (a) 采纳规则正向断言
# ---------------------------------------------------------------------------
class TestAdoptedRulePositive:
    """12 道目标探针在采纳新关键词后应正确路由到对应大类�?

    �?round-1 �?6 道（216/217/218/219/221/223）、上轮修复的 probe 222
    （整数规划题，原先被 calculus subfield 回退抢走）、上轮修复的 probe 225
    （向量空间维数题，原先被 abstract_algebra �?�?误命�?实数�?抢走），
    以及本轮修复�?4 道残余（210/211/213/215）�?
    """

    @pytest.mark.parametrize(
        "idx,expected",
        [
            (216, "discrete_math"),   # 渐近上界 O(n^k)
            (217, "discrete_math"),   # 正则语言
            (218, "discrete_math"),   # 最�?DFA 状态数
            (219, "discrete_math"),   # Cayley 公式 / �?
            (221, "operations_research"),  # EOQ 最优订货量
            (223, "operations_research"),  # makespan 总完工时�?
            # probe 222：整数规�?max z=3x+2y... 之前 subject 层全 0 分，
            # �?subfield 回退�?calculus �?derivatives_extrema（命�?"max z="�?
            # 抢走路由�?calculus；本轮补�?OR subject 级精确词 "整数规划/
            # integer programming" �?subject 层得�?14 > 0，直接短路回退�?
            # 稳定路由�?operations_research�?
            (222, "operations_research"),
            # probe 225：实数域上的向量空间 R^3 的维数。题�?实数�?�?
            # abstract_algebra 的裸"�?误命中，抢走路由�?abstract_algebra�?
            # �?abstract_algebra patterns 中的�?�?收紧�?域论"后，subject �?
            # �?0 分，�?subfield 回退 �?classify_subfield 返回 general �?落到
            # general�?expected，因 subject 标签"高等代数"normalize �?general）�?
            (225, "general"),
            # probe 210：偏微分方程类型判断。PDE pattern "偏微分方程|偏微�?（长在前�?
            # �?weight 5 > ODE �?"微分方程" weight 4，PDE �?15 > ODE 14�?
            (210, "partial_differential_equations"),
            # probe 211：正则摄动法求根。ODE patterns �?"摄动|perturbation" �?
            # subject 层得�?12 > 0，短�?subfield 回退，稳定路由到 ODE�?
            (211, "ordinary_differential_equations"),
            # probe 213：Heine-Borel 紧性判断。FA patterns �?"Heine-Borel" �?
            # subject 层得�?19 > 0，短路回退，稳定路由到 functional_analysis�?
            (213, "functional_analysis"),
            # probe 215：勒贝格测度。calculus patterns �?"勒贝格测度|Lebesgue" �?
            # subject 层得�?15 > 0，短路回退，稳定路由到 calculus（与 normalize 一致）�?
            (215, "calculus"),
        ],
    )
    def test_adopted_rule_routes_to_expected(self, idx: int, expected: str) -> None:
        actual = classify_subject(PROBES[idx]["problem"])
        assert actual == expected, f"probe {idx}: 期望 {expected}，实�?{actual}"


# ---------------------------------------------------------------------------
# (b) 冲突回归断言：新增关键词不得劫持其它大类的题
# ---------------------------------------------------------------------------
class TestConflictRegression:
    """关键！证明新增关键词没有把其它大类的标准题劫持走�?

    PDE �?"求解偏微分方�?u_t = u_xx" 现在正确路由�?
    partial_differential_equations（本轮将 PDE pattern 改为
    "偏微分方程|偏微�? 长词优先，使 weight 5 > ODE �?"微分方程" weight 4�?
    PDE �?15 > ODE 14，修复了残余 210 同源根因）�?
    """

    @pytest.mark.parametrize(
        "problem,expected",
        [
            ("�?f(x)=x^3 的导�?, "calculus"),
            ("求解常微分方�?dy/dx = y", "ordinary_differential_equations"),
            ("求解偏微分方�?u_t = u_xx", "partial_differential_equations"),
            ("求对称群 S3 的阶", "abstract_algebra"),
            ("求矩�?[[1,2],[3,4]] 的行列式", "linear_algebra"),
            ("�?gcd(12,18)", "number_theory"),
            ("�?5 人中�?2 人的组合�?, "combinatorics"),
        ],
    )
    def test_no_hijack(self, problem: str, expected: str) -> None:
        assert classify_subject(problem) == expected


# ---------------------------------------------------------------------------
# (c) 残余误路由快照：残余已全部清�?
# ---------------------------------------------------------------------------
class TestResidualRouteSnapshot:
    """残余误路由快照�?

    本轮�?4 道残余（210/211/213/215）全部修复后，残余集已清零�?
    此处保留�?parametrize 列表与注释，记录完整修复历程�?
      - probe 210（偏微分方程→ODE）：PDE pattern 改为长词优先
      - probe 211（摄动法→抽象代数）：ODE patterns 追加"摄动"
      - probe 213（Heine-Borel→抽象代数）：FA patterns 追加"Heine-Borel"
      - probe 215（勒贝格测度→general）：calculus patterns 追加"勒贝格测�?
    """

    @pytest.mark.parametrize(
        "idx,expected",
        [
            # 残余已全部修复，无锁定条目�?
        ],
    )
    def test_residual_stable(self, idx: int, expected: str) -> None:
        actual = classify_subject(PROBES[idx]["problem"])
        assert actual == expected, f"probe {idx}: 基线漂移，期�?{expected}，实�?{actual}"


# ---------------------------------------------------------------------------
# (d) route_mismatch 数量 12 -> 0 的数据驱动断言
# ---------------------------------------------------------------------------
class TestRouteMismatchAfterAdoption:
    """�?classify_subject 作为确定性代理，复现 route_mismatch 前后对比�?""

    def test_historical_baseline_was_twelve(self) -> None:
        """历史基线 probe_route_mismatches.jsonl 应含 12 条�?""
        ids: set[str] = set()
        for line in _HISTORICAL_MISMATCH_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            ids.add(json.loads(line)["problem_id"])
        assert ids == {str(i) for i in HISTORICAL_BASELINE_IDS}
        assert len(ids) == 12

    def test_mismatch_drops_to_zero(self) -> None:
        """本轮�? 道残余全部修复）�?mismatch 应降�?0 条�?

        历史基线 12 �?�?round-1 采纳�?6 �?�?222 修复�?5 �?�?225 修复�?4 �?
        �?本轮 210/211/213/215 全部修复�?0 条�?
        """
        mismatched: list[int] = []
        for idx, item in PROBES.items():
            expected = normalize_problem_type(item["subject"])
            actual = classify_subject(item["problem"])
            if expected != actual:
                mismatched.append(idx)

        assert set(mismatched) == EXPECTED_RESIDUAL_IDS
        assert len(mismatched) == 0
        # 目标题必须全部修复，不得再出现在 mismatch �?
        assert EXPECTED_RESIDUAL_IDS.isdisjoint(ADOPTED_FIXED_IDS)
        # probe 210/211/213/215/222/225 已修复，必须不再出现�?mismatch �?
        assert 210 not in mismatched
        assert 211 not in mismatched
        assert 213 not in mismatched
        assert 215 not in mismatched
        assert 222 not in mismatched
        assert 225 not in mismatched

    def test_fixed_probes_no_longer_mismatch(self) -> None:
        """逐条确认 10 道目标题采纳�?expected == actual�?""
        for idx in ADOPTED_FIXED_IDS:
            expected = normalize_problem_type(PROBES[idx]["subject"])
            actual = classify_subject(PROBES[idx]["problem"])
            assert expected == actual, f"probe {idx}: 采纳后仍未修复，期望 {expected}，实�?{actual}"

