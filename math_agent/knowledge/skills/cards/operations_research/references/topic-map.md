# 运筹学专题路由

按目标而非表面关键词选择唯一主专题；交叉结构只作为辅助方法。

<a id="modeling"></a>
## 决策变量、目标与约束建模 (`modeling`)

- 识别：formulate model、resource allocation、schedule、capacity
- 主线：定义变量及单位→写目标→逐条翻译约束→变量域→检查遗漏/重复
- 必查条件：线性、整数、网络或随机假设必须与业务语义一致
- 独立校验：量纲、可行样例、极端场景和每条约束方向

<a id="linear-programming"></a>
## 线性规划与单纯形 (`linear-programming`)

- 识别：linear program、simplex、basic feasible solution、reduced cost
- 主线：标准化→找基可行解→枢轴改善→最优/无界/不可行判定
- 必查条件：变量符号、等式/不等式方向、退化和人工变量处理明确
- 独立校验：原始可行性、约化成本符号、目标单调改善

<a id="duality"></a>
## LP对偶与灵敏度 (`duality`)

- 识别：dual price、complementary slackness、shadow price、sensitivity
- 主线：按规范写对偶→弱/强对偶→互补松弛求解→允许范围灵敏度
- 必查条件：原问题方向与变量符号决定对偶约束；强对偶需存在有限最优
- 独立校验：原对偶目标相等、每对互补变量乘积为0

<a id="transport-assignment"></a>
## 运输、转运与指派 (`transport-assignment`)

- 识别：transportation table、assignment、Hungarian、supply demand
- 主线：平衡供需→构造初始基→位势/闭回路改进；指派用Hungarian
- 必查条件：不平衡需虚拟点；禁运边需显式处理；退化基补零变量
- 独立校验：行列供需总量、基变量数m+n-1、总成本复算

<a id="networks"></a>
## 最短路、生成树、最大流与最小费用流 (`networks`)

- 识别：shortest path、maximum flow、minimum cut、min-cost flow
- 主线：按边权/容量选Dijkstra/Bellman-Ford/增广路/势；保存前驱与割
- 必查条件：Dijkstra需非负边权；流守恒与容量；负环决定无界/最短路不存在
- 独立校验：路径边连续、流守恒、最大流值等于最小割容量

<a id="integer-programming"></a>
## 整数规划与0-1优化 (`integer-programming`)

- 识别：integer、binary、branch and bound、cutting plane、knapsack
- 主线：先LP松弛取界→分支/割平面→维护 incumbent 与界→证明最优
- 必查条件：大M要有有效有限界；逻辑约束方向正确；整数性不可由四舍五入保证
- 独立校验：解满足整数与原约束，上下界闭合

<a id="dynamic-programming"></a>
## 动态规划与多阶段决策 (`dynamic-programming`)

- 识别：Bellman equation、stage、state、policy、shortest path recursion
- 主线：定义状态/决策/转移/成本→写Bellman递推→边界→回溯策略
- 必查条件：状态包含未来所需全部信息；最优性原理和阶段结构成立
- 独立校验：小规模枚举、边界状态和策略回代

<a id="queueing-inventory"></a>
## 排队、库存与随机运筹 (`queueing-inventory`)

- 识别：M/M/1、arrival rate、service rate、Little's law、EOQ、newsvendor
- 主线：识别到达/服务/容量→稳态平衡→性能量；库存写订购/持有/缺货成本
- 必查条件：M/M/1稳态需λ<μ；Little定律需稳定长期平均；EOQ参数假设明确
- 独立校验：概率归一、利用率<1、L=λW量纲一致、成本曲线边界合理

<a id="decision-games"></a>
## 决策分析与矩阵博弈 (`decision-games`)

- 识别：expected utility、decision tree、minimax、zero-sum game
- 主线：列状态/行动/收益→期望效用/后验更新→支配策略→混合策略LP
- 必查条件：概率和效用尺度明确；零和与一般和博弈区分
- 独立校验：混合概率归一、鞍点上下值一致
