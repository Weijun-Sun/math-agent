---
name: solve-partial-differential-equations
description: Solve partial differential equation problems involving first-order characteristics, elliptic, parabolic, and hyperbolic equations, boundary and initial conditions, separation of variables, Fourier expansions, Green functions, maximum principles, energy methods, and introductory weak solutions. Use when an unknown function depends on multiple independent variables and partial derivatives determine the model.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 偏微分方程竞赛解题 Skill

运行时标识：`partial_differential_equations`  
比赛类别：`偏微分方程`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 未知函数依赖两个或更多自变量且方程含偏导数。
- 出现椭圆/抛物/双曲分类、初边值问题、分离变量、Green函数或能量估计。

不要误激活：

- 只有一个独立变量的微分方程转常微分方程。
- 主要要求离散网格格式、稳定域和数值误差时转数值分析。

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
| `first-order` | 一阶PDE与特征线 | first-order PDE、characteristic curves、transport、Hamilton-Jacobi | 写特征ODE系统→沿特征求u→由初始流形反解参数→检查交叉/冲击 |
| `classification` | 二阶PDE分类与标准形 | elliptic、parabolic、hyperbolic、discriminant、canonical form | 提取主部矩阵→用判别式/特征值分类→线性变换消混合项 |
| `elliptic` | Laplace/Poisson方程与椭圆边值 | Laplace equation、Poisson equation、Dirichlet、Neumann、harmonic | 选择平均值/最大原理、分离变量、Green函数或能量法；处理兼容性 |
| `heat` | 热方程与抛物型初边值问题 | heat equation、diffusion、initial-boundary、maximum principle | 空间特征函数展开→时间指数衰减→按初值求系数；或用热核卷积 |
| `wave` | 波动方程与双曲型问题 | wave equation、d'Alembert、finite propagation、energy | 一维用d'Alembert/反射；有界域用特征展开；能量法证唯一性 |
| `separation` | 分离变量、Fourier与特征函数 | separation of variables、Fourier series、eigenfunction expansion | 假设乘积→分离常数→解Sturm-Liouville→按正交性展开数据 |
| `green-fundamental` | Green函数与基本解 | Green function、fundamental solution、delta source | 先满足算子作用给δ→加入齐次修正满足边界→积分表示 |
| `principles-weak` | 最大原理、能量法与弱解 | maximum principle、energy estimate、weak solution、Sobolev | 用乘测试函数并分部积分得到弱式/能量估计；由符号控制唯一性 |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

- 符号工具用于代回、分离ODE和Fourier系数，不能替代PDE适定性证明。
- 数值绘图用于检验边界与定性行为，不证明唯一性或最大原理。
- 级数答案报告收敛意义，并对前若干模态做边界/初值复核。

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
