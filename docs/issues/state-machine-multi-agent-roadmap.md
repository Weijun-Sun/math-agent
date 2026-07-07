# Issue: 将复杂数学解题系统升级为“状态机 + 多专家 Agent”

## 背景

当前项目已经有：

- 关键词路由
- 窄规则求解
- policy 生成
- verifier 投票
- trace / ledger / 错题分析

但整体仍偏“单个求解 Agent + 若干增强组件”的组织方式。为了更稳地处理复杂数学题，需要把系统进一步收敛成：

- 每个 Agent 只负责一类明确任务
- 所有中间结果结构化保存
- 验证失败后可以定位错误、换路线、补条件、重新证明

目标不是让多个模型自由聊天，而是落地一个可回退、可归因、可评测的状态机系统。

## 本轮已落地

- `user_agent.py`
  - 新增 `MathState`
  - 新增结构化 `extract_agent`
  - 路由升级为 `subroutes / need_tools / fallback`
  - 规则上下文升级为 `applicable_rules / forbidden_steps`
  - verifier 升级为 JSON verdict，兼容旧 A/B
  - 新增失败后 route-adjust 的循环骨架
- `main.py`
  - 新增 baseline/enhanced 实验开关
- `tools/evaluation/build_ledger.py`
  - 新增 `parsed_problem_type / route_subroutes / verifier_issue_count / state_attempt_count / state_error_count`
- `tools/evaluation/compare_runs.py`
  - 新增 baseline vs enhanced 对比脚本，输出 `gain_type`

## 目标架构

```text
题目输入
  ↓
抽取 Agent：识别题型、变量、条件、目标
  ↓
路由 Agent：决定用哪些解题路径
  ↓
规则 Agent：提供定理、公式、变形规则、约束检查
  ↓
生成 Agent：生成解法、推导、计算过程
  ↓
验证 Agent：检查逻辑、代数、数值、边界条件
  ↓
若失败：回退到路由 / 规则 / 生成
  ↓
最终答案 + 可读证明
```

共享状态：

```json
{
  "raw_problem": "...",
  "parsed": {},
  "routes": [],
  "rules": [],
  "attempts": [],
  "verified_solution": null,
  "errors": [],
  "history": []
}
```

## 下一步任务

1. 扩展抽取 Agent
- 补齐 `geometry / inequality / polynomial / function / sequence` 等 problem_type
- 增强隐含条件识别
- 稳定 `variables / conditions / target / domain` 输出

2. 扩展路由 Agent
- 从当前关键词路由扩到 18 个左右子领域
- 每题保留 2-4 条候选路线
- 支持 lemma 级拆分与二次路由

3. 扩展规则 Agent
- 微积分：简单导数、定积分、经典极限
- 线代：行列式、秩、迹、三角/对角矩阵特征值
- 数论：gcd、模逆元、CRT、欧拉函数、幂模
- 组合概率：组合数、排列数、硬币概率、骰子期望、子集数
- 抽象代数：循环群生成元、`Z/nZ` 可逆元个数

4. 扩展验证 Agent
- 统一 JSON verdict schema
- 支持 step-level issue 和 repair_hint
- 增加数值抽样 / 符号一致性检查接口

5. 对比评测闭环
- 跑 baseline：关规则、关 verifier、单次生成
- 跑 enhanced：开规则、开 verifier、多候选、多轮回退
- 使用 `tools/evaluation/compare_runs.py` 标注：
  - `native_solved`
  - `enhanced_gain`
  - `enhanced_regression`
  - `still_unsolved`

## 验收标准

- trace 中稳定出现：
  - `extract_agent`
  - `route_agent`
  - `rule_agent`
  - `policy_call_*`
  - `verifier_call_*`
  - `route_adjust`
  - `finalize`
- ledger 能读到新增结构化字段
- baseline / enhanced 可直接通过 CLI 跑出两路结果
- compare 报告能按 `gain_type` 和 `subject` 汇总
- 至少一个 enhanced case 能被明确归因为 `rule_gain` / `verifier_gain` / `consensus_gain` / `extract_gain`

## 建议命令

```bash
.venv310/bin/python main.py \
  --input_file data/dev_extra.jsonl \
  --output_dir baseline_outputs_dev_extra_new \
  --disable_rules \
  --disable_verifier \
  --policy_sample_times 1 \
  --max_rounds 1

.venv310/bin/python main.py \
  --input_file data/dev_extra.jsonl \
  --output_dir enhanced_outputs_dev_extra_new \
  --policy_sample_times 3 \
  --max_rounds 2

.venv310/bin/python tools/evaluation/compare_runs.py \
  --input_file data/dev_extra.jsonl \
  --base_dir baseline_outputs_dev_extra_new \
  --enhanced_dir enhanced_outputs_dev_extra_new \
  --report_out reports/ledgers/dev_extra_compare.jsonl \
  --summary_out reports/ledgers/dev_extra_compare_summary.json
```

## 备注

- 目前样例集已通过，说明状态机骨架没有破坏已有规则路径。
- 这不是最终版多专家系统，而是第一轮工程落地：先把状态结构、trace、ledger、实验对比搭起来，再逐步加规则和验证能力。
