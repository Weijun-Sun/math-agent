---
name: solve-statistical-inference
description: Solve statistical inference problems on sampling distributions, sufficiency, point estimation, maximum likelihood, confidence intervals, hypothesis tests, likelihood ratios, asymptotics, and Bayesian inference. Use when observed data are used to learn an unknown parameter or choose between statistical hypotheses.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 统计推断竞赛解题 Skill

运行时标识：`statistical_inference`  
比赛类别：`统计推断`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 由样本估计未知参数、构造置信区间、检验假设或比较决策规则。
- 题面出现似然、充分统计量、Fisher信息、p值、功效、后验或先验。

不要误激活：

- 参数已知且只求随机变量概率或分布，转概率论。
- 以线性模型系数、ANOVA表、残差诊断为核心，转线性回归。

## 固定解题流程

1. 忠实抄录对象、定义域、参数范围、初始或边界条件、目标和答案类型，不补造题设。
2. 用定义而不是孤立关键词判断主板块；若问题跨域，按决定最终结论的数学结构选主 Skill。
3. 把目标改写为标准对象或标准方程，并先列出候选方法所需的全部假设。
4. 选择信息损失最少、验证路径最短的方法；解析推导优先，数值与工具计算作为可复算证据。
5. 分步推导并记录分支条件、等号条件、唯一性条件以及任何除法、换序、极限交换的合法性。
6. 至少使用两种独立检查：定义回代、边界/初值、小规模特例、量纲/符号、结构不变量或第二种算法。
7. 先给可判分的最终结论，再给必要推导；证明题保留关键方向，构造题验证全部约束。

## 专题路由

| 专题 | 范围 | 识别信号 | 最短主线 |
|---|---|---|---|
| `sampling-sufficiency` | 抽样分布、充分性与完备性 | sufficient、complete statistic、factorization、ancillary | 写联合密度/pmf→因子分解找统计量→按定义判充分/完备 |
| `point-estimation` | 矩估计与最大似然 | method of moments、maximum likelihood、score | 写参数空间和likelihood→取log→求内部临界点并检查边界/不可微点 |
| `estimator-quality` | 无偏、一致、有效与风险 | unbiased、MSE、consistent、efficient、UMVU、Fisher information | 算偏差/方差/MSE→用LLN或概率界证一致→用信息界或充分完备统计量判最优 |
| `confidence-intervals` | 枢轴量与置信区间 | confidence interval、pivot、coverage、sample size | 构造分布不含参数的枢轴量→写概率事件→按参数单调性反解 |
| `hypothesis-tests` | 经典检验、p值与错误概率 | null/alternative、p-value、type I/II、power、critical region | 定H0/H1→选统计量和拒绝域→校准size→算p值/功效 |
| `np-lrt` | Neyman-Pearson与似然比检验 | most powerful、likelihood ratio、UMP、GLRT | 简单对简单按LR排序；复合问题找单调似然比或构造广义LR |
| `asymptotics` | 渐近分布与大样本推断 | asymptotic normal、delta method、Wald、score test | 确定一致估计→Taylor/CLT→Delta/Slutsky→标准化统计量 |
| `bayesian` | Bayesian参数推断 | prior、posterior、conjugate、Bayes estimator、credible interval | prior×likelihood→识别核并归一化→按损失取后验决策→预测积分 |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

- 符号微分可求score/Hessian/Fisher信息，但必须独立检查支撑和正则性。
- 精确分布优先于渐近近似；若用近似说明样本量和误差来源。
- 数值优化记录参数变换、边界、初值与全局性检查。

工具失败、解析不适用或规模超限时，必须返回结构化“不适用”并改走理论推理；不得编造计算结果。

## 验证与提交

读取 [`references/verification-and-output.md`](references/verification-and-output.md)，
逐项检查本板块的不变量、易错前提、边界条件和答案格式。覆盖范围、交界与知识来源见
[`references/coverage-map.md`](references/coverage-map.md)。

答案契约：

- 跟随题目语言作答；中英文混合题默认中文。
- 第一段给最终答案；选择题给选项和值，数值题给精确值并按需附近似值。
- 每次首次调用定理时说明本题为何满足其关键条件。
- 分类讨论必须穷尽且互斥；条件不足时给条件化结论，不臆造缺失信息。
- 证明题明确必要性、充分性或双向；反例题同时验证题设与反例破坏的结论。
- JSON 最终字段只放可判分答案，解释与校验放在独立字段，禁止输出 UNKNOWN 或占位语。

## Intern-S 竞赛运行契约

- 每题只注入最相关的一个专题切片；完整知识仍保存在本 Skill 与 `references/`，不重复塞入上下文。
- 读题、工具选择、验证和答案整理使用短输出并关闭 thinking；只有无确定性工具的证明或综合推理才启用深度 thinking。
- 原生 Tool Call 可用时直接调用注册工具；官方最小 Client 不暴露 tools 时退化为单个紧凑 MathMCP JSON，禁止混入解释文本。
- 发生截断、协议解析失败或工具失败时保留已验证事实，只重做当前最小目标；不得从头复述整条推理链。
- 提交前执行本领域定理条件、边界/反例、独立复算和答案格式四类检查，并保证 `answer_available`、`format_valid` 与真实状态一致。
