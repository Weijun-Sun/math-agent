---
name: solve-ordinary-differential-equations
description: Solve ordinary differential equations including first-order equations, higher-order linear equations, systems, existence and uniqueness, phase-plane analysis, stability, series solutions, Laplace transforms, Green functions, and boundary-value problems. Use when derivatives are with respect to one independent variable and initial or boundary data govern the solution.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 常微分方程竞赛解题 Skill

运行时标识：`ordinary_differential_equations`  
比赛类别：`常微分方程`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 未知函数只对一个独立变量求导，目标是通解、特解、存在唯一性或稳定性。
- 出现初值、边值、相平面、Laplace变换或Sturm-Liouville结构。

不要误激活：

- 含多个自变量的偏导数方程转偏微分方程。
- 只要求离散时间差分迭代或数值格式误差时转数值分析。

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
| `existence-uniqueness` | 初值问题存在唯一性 | existence、uniqueness、Picard、Lipschitz、maximal interval | 化为一阶系统→检查连续/Lipschitz→给局部解与最大延拓区间 |
| `first-order` | 一阶可分离、线性与Bernoulli | separable、linear first order、Bernoulli、homogeneous substitution | 辨结构→分离或积分因子→处理被除掉的平衡解→代初值 |
| `exact-special` | 恰当方程与特殊代换 | exact equation、integrating factor、Riccati、Clairaut | 检验M_y=N_x→构造势函数；不恰当时找只依赖单变量积分因子或已知特解代换 |
| `linear-higher` | 高阶线性方程 | characteristic equation、variation of parameters、undetermined coefficients | 先齐次基本解→按非齐次结构选待定系数/参数变易→叠加并代数据 |
| `systems` | 线性系统与矩阵指数 | x'=Ax、fundamental matrix、matrix exponential、Jordan | 求基本矩阵e^{At}；用谱/Jordan或Cayley-Hamilton；参数变易处理外力 |
| `qualitative-stability` | 相平面、自治系统与稳定性 | equilibrium、phase portrait、Lyapunov、linearization、limit cycle | 求平衡点→线性化谱分类→临界情形用Lyapunov/非线性项→画不变量 |
| `series-solutions` | 幂级数与Frobenius方法 | power series solution、regular singular、indicial equation | 分类普通/正则奇点→代级数→对齐幂次→指标方程与递推 |
| `laplace-green` | Laplace变换、卷积与Green函数 | Laplace transform、impulse、convolution、Green function | 变换导数并代初值→代数求Y(s)→部分分式/卷积逆变换 |
| `boundary-sturm` | 边值问题与Sturm-Liouville | boundary value、eigenvalue ODE、Sturm-Liouville、orthogonality | 写自伴形式→求特征值条件→正交展开→处理非齐次兼容性 |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

- CAS可验证积分、特征根和回代，但必须保留定义域与分支。
- 相图数值轨线只做定性复核，不证明全局稳定或不存在周期轨。
- 边值特征值问题先保留精确特征方程，再给数值根。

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
