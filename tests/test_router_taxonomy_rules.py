"""router_taxonomy 采纳规则聚焦回归测试。

背景：engineer 在 agent_core/router_taxonomy.py 的 discrete_math 与
operations_research 两个 SubjectSpec 的 patterns 元组中**追加**了新关键词
（数据扩充，未改函数逻辑，未改候选规则状态）：
  - discrete_math（规则 route_discrete_math_general_001）支撑探针 216/217/218/219
  - operations_research（规则 route_operations_research_general_002）支撑探针 221/223

本文件用确定性代理 classify_subject 覆盖三个维度：
  (a) 采纳规则正向断言 —— 8 道目标探针应路由到对应大类
      （round-1: 216/217/218/219/221/223；222 由 calculus subfield
       回退抢走修复为 operations_research；225 由 abstract_algebra 裸"域"
       误命中修复为 general）
  (b) 冲突回归断言 —— 新增关键词不得劫持其它大类的题
  (c) 残余误路由快照 —— 4 道不在本次 scope 的题采纳后应保持原样（基线锁定）
      （210/211/213/215；222 已于上轮修复移出，225 已于本轮修复移出）
  (d) route_mismatch 数量从 12 降到 4 的数据驱动断言（222 上轮修复，225 本轮修复）

测试依赖项目自带解释器与 data/probe_gap.jsonl，不触发任何 LLM 调用。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_core.router_taxonomy import classify_subject, normalize_problem_type

# ---------------------------------------------------------------------------
# 数据加载
# ---------------------------------------------------------------------------
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_PROBE_GAP_PATH = _PROJECT_ROOT / "data" / "probe_gap.jsonl"
_HISTORICAL_MISMATCH_PATH = (
    _PROJECT_ROOT / "data" / "knowledge" / "probe_route_mismatches.jsonl"
)


def _load_probes() -> dict[int, dict]:
    """读取 data/probe_gap.jsonl，按 idx 建索引。"""
    probes: dict[int, dict] = {}
    for line in _PROBE_GAP_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        item = json.loads(line)
        probes[item["idx"]] = item
    return probes


PROBES = _load_probes()

# 本次采纳后预期**仅剩**的 4 道残余误路由（与历史基线 12 道对比，消失 8 道；
# 其中 222 于上轮（probe 222 整数规划题）修复、225 于本轮（probe 225 向量空间
# 维数题）修复，均已从残余集移出）
EXPECTED_RESIDUAL_IDS = {210, 211, 213, 215}
# 历史基线（采纳前）共 12 道
HISTORICAL_BASELINE_IDS = {
    210, 211, 213, 215, 216, 217, 218, 219, 221, 222, 223, 225,
}
# 本次采纳应修复的 6 道目标题
ADOPTED_FIXED_IDS = {216, 217, 218, 219, 221, 223}


# ---------------------------------------------------------------------------
# (a) 采纳规则正向断言
# ---------------------------------------------------------------------------
class TestAdoptedRulePositive:
    """8 道目标探针在采纳新关键词后应正确路由到对应大类。

    含 round-1 的 6 道（216/217/218/219/221/223）、上轮修复的 probe 222
    （整数规划题，原先被 calculus subfield 回退抢走），以及本轮修复的 probe 225
    （向量空间维数题，原先被 abstract_algebra 裸"域"误命中"实数域"抢走）。
    """

    @pytest.mark.parametrize(
        "idx,expected",
        [
            (216, "discrete_math"),   # 渐近上界 O(n^k)
            (217, "discrete_math"),   # 正则语言
            (218, "discrete_math"),   # 最少 DFA 状态数
            (219, "discrete_math"),   # Cayley 公式 / 树
            (221, "operations_research"),  # EOQ 最优订货量
            (223, "operations_research"),  # makespan 总完工时间
            # probe 222：整数规划 max z=3x+2y... 之前 subject 层全 0 分，
            # 走 subfield 回退被 calculus 的 derivatives_extrema（命中 "max z="）
            # 抢走路由到 calculus；本轮补充 OR subject 级精确词 "整数规划/
            # integer programming" 后 subject 层得分 14 > 0，直接短路回退，
            # 稳定路由到 operations_research。
            (222, "operations_research"),
            # probe 225：实数域上的向量空间 R^3 的维数。题面"实数域"被
            # abstract_algebra 的裸"域"误命中，抢走路由到 abstract_algebra。
            # 将 abstract_algebra patterns 中的裸"域"收紧为"域论"后，subject 层
            # 全 0 分，走 subfield 回退 → classify_subfield 返回 general → 落到
            # general（=expected，因 subject 标签"高等代数"normalize 为 general）。
            (225, "general"),
        ],
    )
    def test_adopted_rule_routes_to_expected(self, idx: int, expected: str) -> None:
        actual = classify_subject(PROBES[idx]["problem"])
        assert actual == expected, f"probe {idx}: 期望 {expected}，实际 {actual}"


# ---------------------------------------------------------------------------
# (b) 冲突回归断言：新增关键词不得劫持其它大类的题
# ---------------------------------------------------------------------------
class TestConflictRegression:
    """关键！证明新增关键词没有把其它大类的标准题劫持走。

    说明：PDE 例 "求解偏微分方程 u_t = u_xx" 当前仍被路由到
    ordinary_differential_equations，而非 partial_differential_equations。
    根因是历史遗留的 "微分方程" 关键词与 ODE 重叠（即残余 210 的同一种根因，
    PDE/ODE 关键词重叠），**并非本次采纳的新关键词导致**，也不在本次 scope 内。
    此处将其锁定为基线，避免误报采纳引入回归；理想路由 partial_differential_equations
    作为已知缺陷已在 data/knowledge/probe_adopt_rules_report.md 记录。
    """

    @pytest.mark.parametrize(
        "problem,expected",
        [
            ("求 f(x)=x^3 的导数", "calculus"),
            ("求解常微分方程 dy/dx = y", "ordinary_differential_equations"),
            # 已知残余（与 210 同源）：PDE/ODE 关键词重叠，不在本次 scope
            ("求解偏微分方程 u_t = u_xx", "ordinary_differential_equations"),
            ("求对称群 S3 的阶", "abstract_algebra"),
            ("求矩阵 [[1,2],[3,4]] 的行列式", "linear_algebra"),
            ("求 gcd(12,18)", "number_theory"),
            ("从 5 人中选 2 人的组合数", "combinatorics"),
        ],
    )
    def test_no_hijack(self, problem: str, expected: str) -> None:
        assert classify_subject(problem) == expected


# ---------------------------------------------------------------------------
# (c) 残余误路由快照：4 道不在本次 scope 的题，采纳后应保持原样
# ---------------------------------------------------------------------------
class TestResidualRouteSnapshot:
    """锁定当前已知不在本次 scope 的 4 道，便于未来回归捕获漂移。

    （probe 222 整数规划题已于上轮修复、probe 225 向量空间维数题已于本轮修复，
    均移出本快照，见 TestAdoptedRulePositive）
    """

    @pytest.mark.parametrize(
        "idx,expected",
        [
            (210, "ordinary_differential_equations"),  # 偏微分方程→ODE（PDE/ODE 重叠）
            (211, "abstract_algebra"),                 # 摄动法→抽象代数（FA 缺模式）
            (213, "abstract_algebra"),                 # Heine-Borel→抽象代数（FA 缺模式）
            (215, "general"),                          # 勒贝格测度→general
            # 注：probe 222（整数规划→calculus）已于上轮修复、probe 225
            # （向量空间维数→abstract_algebra）已于本轮修复，均移出残余快照，
            # 见 TestAdoptedRulePositive 的正向用例。
        ],
    )
    def test_residual_stable(self, idx: int, expected: str) -> None:
        actual = classify_subject(PROBES[idx]["problem"])
        assert actual == expected, f"probe {idx}: 基线漂移，期望 {expected}，实际 {actual}"


# ---------------------------------------------------------------------------
# (d) route_mismatch 数量 12 -> 4 的数据驱动断言
# ---------------------------------------------------------------------------
class TestRouteMismatchAfterAdoption:
    """用 classify_subject 作为确定性代理，复现 route_mismatch 前后对比。"""

    def test_historical_baseline_was_twelve(self) -> None:
        """历史基线 probe_route_mismatches.jsonl 应含 12 条。"""
        ids: set[str] = set()
        for line in _HISTORICAL_MISMATCH_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            ids.add(json.loads(line)["problem_id"])
        assert ids == {str(i) for i in HISTORICAL_BASELINE_IDS}
        assert len(ids) == 12

    def test_mismatch_drops_to_four(self) -> None:
        """本轮（probe 225 修复）后 mismatch 应降到 4 条，且 225 必须消失。

        历史基线 12 条 → round-1 采纳后 6 条 → 222 修复后 5 条 → 本轮 225 修复后 4 条。
        """
        mismatched: list[int] = []
        for idx, item in PROBES.items():
            expected = normalize_problem_type(item["subject"])
            actual = classify_subject(item["problem"])
            if expected != actual:
                mismatched.append(idx)

        assert set(mismatched) == EXPECTED_RESIDUAL_IDS
        assert len(mismatched) == 4
        # 目标题必须全部修复，不得再出现在 mismatch 中
        assert EXPECTED_RESIDUAL_IDS.isdisjoint(ADOPTED_FIXED_IDS)
        # probe 222/225 已修复，必须不再出现在 mismatch 中
        assert 222 not in mismatched
        assert 225 not in mismatched

    def test_fixed_probes_no_longer_mismatch(self) -> None:
        """逐条确认 6 道目标题采纳后 expected == actual。"""
        for idx in ADOPTED_FIXED_IDS:
            expected = normalize_problem_type(PROBES[idx]["subject"])
            actual = classify_subject(PROBES[idx]["problem"])
            assert expected == actual, f"probe {idx}: 采纳后仍未修复，期望 {expected}，实际 {actual}"
