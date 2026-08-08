---
name: solve-mathematical-analysis
description: Solve rigorous mathematical analysis problems on real numbers, sequences, limits, continuity, differentiation, Taylor expansions, Riemann and improper integrals, numerical and function series, uniform convergence, multivariable calculus, implicit functions, and multiple or line integrals. Use when epsilon-delta reasoning, convergence, differentiability, integration, or compactness controls the result.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 数学分析竞赛解题 Skill

运行时标识：`mathematical_analysis`  
比赛类别：`数学分析`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 出现极限、连续、一致连续、导数、中值定理、Taylor、Riemann积分、级数或多元微积分。
- 要求严谨证明收敛、换极限/求导/积分、极值、隐函数或多重积分。

不要误激活：

- 以σ代数、a.e.和Lebesgue积分为核心时转测度积分。
- 复可微和围道积分转复分析；数值近似误差转数值分析。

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
| `real-sequences` | 实数完备性、数列与上下极限 | supremum、Cauchy sequence、limsup、Bolzano-Weierstrass | 按ε-N或单调有界/子列/上确界证明→处理limsup/liminf |
| `limits-continuity` | 函数极限、连续与一致连续 | epsilon-delta、continuity、uniform continuity、Heine | 先定定义域与聚点→ε-δ/序列判据→紧致上用Heine-Cantor |
| `differentiation` | 导数、中值定理与Taylor | derivative、mean value theorem、Taylor、monotonicity、extremum | 验证连续/可微区间→选Rolle/Lagrange/Cauchy→Taylor余项→符号或界 |
| `riemann-integration` | Riemann与Riemann-Stieltjes积分 | Riemann integrable、Darboux、bounded variation、Stieltjes | 用上下和/振幅判可积→分割逼近→分部积分或变量代换 |
| `improper-parameter` | 反常积分与含参积分 | improper integral、uniform convergence in parameter、differentiate under integral | 拆奇点/无穷端→比较/Dirichlet/Abel→建立参数上一致控制→换序 |
| `numeric-series` | 数项级数与收敛判别 | series、ratio/root test、comparison、alternating、absolute | 先检验通项→正项用比较/比根/积分→一般项判绝对或Dirichlet/Abel |
| `function-series` | 函数列/级数与一致收敛 | uniform convergence、Weierstrass M-test、termwise derivative/integral | 用sup范数/Cauchy准则/M-test→再验证换极限、积分、求导条件 |
| `multivariable` | 多元微分、隐函数与极值 | Jacobian、differentiable、implicit function、Lagrange multiplier、Hessian | 先证全微分→链式/Jacobian→秩条件用隐/逆函数→Hessian或约束二阶判别 |
| `multiple-integrals` | 多重、曲线与曲面积分 | double integral、change of variables、Green/Gauss/Stokes、surface integral | 画区域→选坐标与Jacobian→定向→必要时用Green/Gauss/Stokes降维 |
| `metric-compactness` | 度量空间、紧致与连通基础 | metric space、compact、complete、connected、equicontinuous | 按开覆盖/序列紧致/全有界+完备选择；连续像和分离论证 |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

- CAS求极限、导数、积分或级数只作候选，必须保留定义域、参数边界和收敛条件。
- 高精度数值用于排错，不替代ε-δ、比较或一致收敛证明。
- 参数题自动枚举临界值并分别检查，禁止只给一般参数公式。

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
