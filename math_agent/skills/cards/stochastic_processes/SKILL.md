---
name: solve-stochastic-processes
description: Solve stochastic process problems involving Poisson and renewal processes, discrete or continuous Markov chains, branching and stationary processes, Brownian motion, Ito calculus, stochastic differential equations, martingales, stopping times, and optional stopping. Use when random variables evolve over time or state and pathwise, transition, filtration, or long-run structure determines the answer.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 随机过程竞赛解题 Skill

运行时标识：`stochastic_processes`  
比赛类别：`随机过程`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 随机变量组成按时间、空间或状态演化的族；
- 出现到达/更新、Markov转移、平稳与谱、Brown运动、随机积分、SDE、鞅或停时；
- 目标是路径事件、首达、长期行为、条件期望、二次变差或随机动态预测。

不要误激活：

- 单个随机变量或随机向量的静态概率、分布、矩和极限定理，转概率论；
- 由样本估计参数或检验假设，转统计推断；
- 仅因题面出现参数 `t` 或“随机”二字，但本质是确定性方程或优化。

## 固定流程

1. 写明指标集、状态空间、初始条件、参数、目标和自然滤过；区分离散/连续时间与状态。
2. 识别过程家族：计数/更新、DTMC、分支、CTMC、生灭、平稳、Gaussian/Brown、Itô/SDE、鞅/停时。
3. 把目标翻译成有限维分布、转移概率/生成矩阵、协方差/谱、首达、条件期望或随机积分。
4. 首次使用定理前核对齐次性、独立性、Markov性、不可约/非周期/常返、可预测性、矩和停时条件。
5. 选择最短主线：增量分解、首步分析、生成函数、平稳方程、Gaussian条件分布、Itô公式或构造鞅。
6. 精确推导后至少做两项检查：概率归一、矩阵行和、边界/初值、量纲、协方差半正定、期望守恒或极限。
7. 先给最终结论，再给模型、条件、主推导与实际执行的验证；条件不足时给条件化结论。

## 专题路由与按需读取

| 专题 | 识别信号 | 主方法 | 详细位置 |
|---|---|---|---|
| Poisson与更新 | 计数、到达率、等待时间、更新 | 独立增量、Gamma等待、条件次序统计量、更新方程 | `full-handbook.md` 第5节 |
| 离散Markov链 | 转移矩阵、状态分类、平稳、首达 | 矩阵幂、沟通类、首步分析、πP=π | 第6节 |
| 分支过程 | 后代数、灭绝 | 概率生成函数迭代与最小不动点 | 第7节 |
| 连续Markov链 | 生成矩阵、跳率、生灭 | Q矩阵、矩阵指数、嵌入链 | 第8节 |
| 平稳过程 | 自相关、协方差、谱、预测 | 二阶平稳、Wiener-Khinchin、Toeplitz方程 | 第9节 |
| Brown运动 | Gaussian增量、越界、Brown桥 | 协方差、反射原理、条件Gaussian、二次变差 | 第10节 |
| Itô与SDE | `dB_t`、随机积分、漂移/扩散 | Itô等距/公式、积分因子、显式解回代 | 第11节 |
| 鞅与停时 | 公平博弈、条件期望、破产 | 补偿/指数/Doob鞅、截断、可选停止 | 第12节 |

按题目只读取 [`references/full-handbook.md`](references/full-handbook.md) 的对应章节；覆盖、来源和回归题映射见 [`references/coverage_map.md`](references/coverage_map.md)。

## 强制不变量

- DTMC转移矩阵元素非负且行和为1；CTMC的非对角元非负且行和为0。
- 平稳分布必须同时满足非负、归一化和 `πP=π` 或 `πQ=0`；存在不等于从任意初值收敛。
- Brown运动 `Cov(B_s,B_t)=min(s,t)` 且二次变差 `[B]_t=t`；不能使用普通链式法则。
- Itô积分先证被积过程适应/可预测且平方可积；Itô公式保留二次变差修正项。
- 鞅必须验证适应性、可积性和条件期望；恒定期望本身不够。
- 可选停止不是无条件公式；先验证有界停时、一致可积或其他足够条件，必要时先截断 `τ∧n`。

## 工具与答案合同

- 可用精确Poisson PMF、矩阵幂/指数、线性方程和生成函数根做复算；模拟只作 sanity check。
- 工具失败返回结构化“不适用”，禁止伪造结果。
- 题目使用何种语言就用何种语言作答；中英文混合默认中文。
- 选择/数值题第一行给可判分答案；证明题保留条件、关键方向和停时/极限合法性。
- 最终JSON的 `answer` 只放答案，`reasoning` 放必要推导，`verification` 放实际检查；禁止UNKNOWN和占位文本。

## Intern-S 竞赛运行契约

- 每题只注入最相关的一个专题切片；完整知识仍保存在本 Skill 与 `references/`，不重复塞入上下文。
- 读题、工具选择、验证和答案整理使用短输出并关闭 thinking；只有无确定性工具的证明或综合推理才启用深度 thinking。
- 原生 Tool Call 可用时直接调用注册工具；官方最小 Client 不暴露 tools 时退化为单个紧凑 MathMCP JSON，禁止混入解释文本。
- 发生截断、协议解析失败或工具失败时保留已验证事实，只重做当前最小目标；不得从头复述整条推理链。
- 提交前执行本领域定理条件、边界/反例、独立复算和答案格式四类检查，并保证 `answer_available`、`format_valid` 与真实状态一致。
