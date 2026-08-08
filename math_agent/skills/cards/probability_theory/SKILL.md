---
name: solve-probability-theory
description: Solve static probability theory problems on events, conditional probability, random variables, distributions, transformations, moments, inequalities, and limit theorems. Use when the primary object is a probability law without time-evolving process structure; route stochastic processes and statistical inference to their dedicated competition Skills.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 概率论竞赛解题 Skill

运行时标识：`probability_theory`  
比赛类别：`概率论`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 目标是事件概率、分布、密度、期望方差、随机变量变换或极限定理。
- 随机对象是静态样本或随机向量，没有按时间演化的状态结构。

不要误激活：

- 出现Markov链、Poisson过程、Brown运动、鞅或停时等时间演化结构，转随机过程。
- 目标是由样本估计参数、检验假设或构造置信区间，转统计推断。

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
| `events-conditioning` | 事件、条件概率与Bayes | conditional、Bayes、total probability、independence、event | 定义事件→划分样本空间→条件化/全概率→Bayes反演 |
| `discrete-laws` | 离散分布与计数模型 | Bernoulli、binomial、geometric、Poisson、hypergeometric | 明确试验机制、支持集和参数化→写pmf→求目标 |
| `continuous-laws` | 连续分布、密度与分位数 | density、CDF、uniform、exponential、normal、gamma、beta | 先求CDF或归一化常数→积分目标区间→反解分位数 |
| `joint-conditioning` | 联合、边缘、条件分布与独立性 | joint density、marginal、conditional density、covariance | 画支持域→积分/求和得边缘→除以边缘得条件→因子分解判独立 |
| `transformations` | 随机变量变换、和与次序统计量 | Jacobian、convolution、min/max、order statistic、sum of variables | 单调一维用CDF/密度换元；多维分区并用Jacobian；和用卷积 |
| `moments-transforms` | 期望、方差、协方差与变换 | expectation、variance、MGF、characteristic function、PGF | 优先线性期望/LOTUS；独立时分解变换；由导数取矩 |
| `inequalities` | 概率不等式与集中界 | Markov、Chebyshev、Jensen、Chernoff、Hoeffding | 识别非负/矩/独立有界条件→选界→优化自由参数 |
| `limit-theorems` | 随机变量收敛、LLN与CLT | in probability、a.s.、in distribution、law of large numbers、central limit | 先写标准化→识别收敛模式→核对独立同分布/矩条件→应用定理 |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

- 精确组合概率优先使用整数/有理数运算，最后才转小数。
- 积分与变换工具必须显式输入支持域并复核归一化。
- 模拟只用于sanity check，不证明小概率事件、独立性或极限定理。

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
