---
name: solve-measure-integration
description: Solve measure theory and Lebesgue integration problems involving sigma-algebras, measure construction, measurable functions, convergence theorems, product measures, Lp spaces, signed measures, and differentiation. Use when proofs depend on almost-everywhere statements, null sets, integral-limit exchange, or measure-theoretic structure.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 测度积分竞赛解题 Skill

运行时标识：`measure_integration`  
比赛类别：`测度积分`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 出现σ代数、可测性、几乎处处、Lebesgue积分、测度收敛或Lp空间。
- 要求构造/延拓测度、交换积分与极限、处理乘积测度或有符号测度。

不要误激活：

- 只需Riemann积分技巧且不涉及可测性或零测集。
- 仅讨论一般拓扑开闭集而不涉及Borel结构或测度。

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
| `sigma-measures` | σ代数、外测度与测度构造 | sigma algebra、Borel、outer measure、Carathéodory、extension | 先证集合族闭性或外测度性质，再用可测性判据和延拓定理 |
| `measurable-functions` | 可测函数与简单函数 | measurable、indicator、simple function、Borel measurable | 用逆像生成族判可测；以单调简单函数逼近非负函数 |
| `lebesgue-integral` | Lebesgue积分与可积性 | Lebesgue integral、positive/negative parts、integrable | 先分正负部；非负函数用简单逼近；一般函数检验∫|f|<∞ |
| `convergence` | 函数列收敛与积分换限 | MCT、Fatou、DCT、a.e. convergence、convergence in measure | 辨认收敛模式；选择单调、下极限或控制函数定理 |
| `product-measures` | 乘积测度、Tonelli与Fubini | product measure、iterated integral、Tonelli、Fubini | 先判非负或绝对可积，再交换积分次序并处理截面可测性 |
| `lp-spaces` | Lp空间与积分不等式 | Lp、Holder、Minkowski、essential supremum、duality | 选共轭指数；先标准化再用Young/Hölder/Minkowski |
| `signed-rn` | 有符号测度与Radon-Nikodym | signed measure、Jordan decomposition、absolute continuity、density | Hahn分解→Jordan分解→绝对连续→求密度 |
| `differentiation` | Lebesgue微分与最大函数 | differentiation theorem、Hardy-Littlewood maximal、density point | 用最大不等式控制坏集，再由稠密类逼近推广 |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

- 符号积分只做候选计算，先完成可测性与换序/换限条件证明。
- 反例搜索优先测试移动尖峰、集中质量和无限测度空间。
- 数值采样不能证明零测集、a.e.收敛或测度可加性。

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
