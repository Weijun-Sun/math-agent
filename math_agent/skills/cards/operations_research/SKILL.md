---
name: solve-operations-research
description: Solve operations research problems involving linear programming, simplex and duality, transportation and assignment, network flows, integer and zero-one optimization, dynamic programming, queueing, inventory, decision analysis, and game models. Use when a decision, resource allocation, network, or stochastic service system must be formulated and optimized under constraints.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 运筹学竞赛解题 Skill

运行时标识：`operations_research`  
比赛类别：`运筹学`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 题面要求在资源、网络、排程、库存或服务约束下最小化/最大化目标。
- 出现线性规划、对偶、运输/指派、最短路、最大流、整数/0-1、动态规划或排队。

不要误激活：

- 无现实决策结构的纯函数极值与KKT理论可转非基础及进阶课程。
- 只求图的组合性质而无优化目标时转离散数学。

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
| `modeling` | 决策变量、目标与约束建模 | formulate model、resource allocation、schedule、capacity | 定义变量及单位→写目标→逐条翻译约束→变量域→检查遗漏/重复 |
| `linear-programming` | 线性规划与单纯形 | linear program、simplex、basic feasible solution、reduced cost | 标准化→找基可行解→枢轴改善→最优/无界/不可行判定 |
| `duality` | LP对偶与灵敏度 | dual price、complementary slackness、shadow price、sensitivity | 按规范写对偶→弱/强对偶→互补松弛求解→允许范围灵敏度 |
| `transport-assignment` | 运输、转运与指派 | transportation table、assignment、Hungarian、supply demand | 平衡供需→构造初始基→位势/闭回路改进；指派用Hungarian |
| `networks` | 最短路、生成树、最大流与最小费用流 | shortest path、maximum flow、minimum cut、min-cost flow | 按边权/容量选Dijkstra/Bellman-Ford/增广路/势；保存前驱与割 |
| `integer-programming` | 整数规划与0-1优化 | integer、binary、branch and bound、cutting plane、knapsack | 先LP松弛取界→分支/割平面→维护 incumbent 与界→证明最优 |
| `dynamic-programming` | 动态规划与多阶段决策 | Bellman equation、stage、state、policy、shortest path recursion | 定义状态/决策/转移/成本→写Bellman递推→边界→回溯策略 |
| `queueing-inventory` | 排队、库存与随机运筹 | M/M/1、arrival rate、service rate、Little's law、EOQ、newsvendor | 识别到达/服务/容量→稳态平衡→性能量；库存写订购/持有/缺货成本 |
| `decision-games` | 决策分析与矩阵博弈 | expected utility、decision tree、minimax、zero-sum game | 列状态/行动/收益→期望效用/后验更新→支配策略→混合策略LP |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

- 优化工具输入必须包含目标方向、变量界和整数域，并回读状态码。
- 任何最优解都输出可行性残差、目标值和对偶/割/界证书。
- 小规模模型用枚举或另一算法独立复核；求解器失败不得输出缓存候选。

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
