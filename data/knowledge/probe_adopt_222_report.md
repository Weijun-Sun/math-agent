# Probe 222 采纳修复复测报告（route_mismatch 6 → 5）
## 结论
- 上一轮真实重跑 `probe_route_mismatches_rerun.jsonl` 共 **6 条** mismatch：210 / 211 / 213 / 215 / 222 / 225。
- 本轮采纳 `operations_research` 新增 subject 级精确词 `整数规划|integer programming` 后，
  用确定性代理 `classify_subject` 复算 16 道探针，**mismatch 降至 5 条**。
- **probe 222 已修复并移出 mismatch**（期望 operations_research，实际 operations_research）。
- 本轮残余 mismatch：`[210, 211, 213, 215, 225]`。
- 本轮修复集合（从上一轮 6 条中消失）：`[222]`。
- 度量口径：`expected = normalize_problem_type(item['subject'])`（取自 `data/probe_gap.jsonl`），`actual = classify_subject(item['problem'])`；`mismatch` 当二者不等。

## 残余 5 条身份与待闭环候选
- **probe 210**：PDE/ODE 关键词重叠：偏微分方程被 '微分方程' 历史关键词抢到 ordinary_differential_equations
- **probe 211**：functional_analysis 缺模式：正则摄动法无对应 pattern，被 abstract_algebra 抢走
- **probe 213**：functional_analysis 缺模式：Heine-Borel 紧性无对应 pattern，被 abstract_algebra 抢走
- **probe 215**：general 无模式：勒贝格测度无对应 pattern，落到 general
- **probe 225**：'域' 误命中：real 域/向量空间维数触发 abstract_algebra 的 '域' 关键词，被抢走

## 说明
- 本修复仅补充 OR 的 subject 级精确组合词，未改动函数逻辑，也未引入对其它探针的劫持（见 `tests/test_router_taxonomy_rules.py::TestConflictRegression`）。
- 残余 5 条（210/211/213/215/225）均不在本次 scope，仍待各自候选规则闭环（PDE/ODE 重叠、FA 模式缺失、general 无模式、'域' 误命中）。
- 详细逐题复测结果见同目录 `probe_route_mismatch_after_222.jsonl`（共 16 行，含 problem_id / expected / actual / mismatch / subject / problem）。
