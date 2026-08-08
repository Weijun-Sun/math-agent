---
name: solve-differential-geometry
description: Solve differential geometry problems on curves, surfaces, manifolds, differential forms, metrics, connections, curvature, geodesics, and Stokes-type theorems. Use when a question requires coordinate-free definitions, chart calculations, invariant quantities, or local-to-global geometric reasoning.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 微分几何竞赛解题 Skill

运行时标识：`differential_geometry`  
比赛类别：`微分几何`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 出现曲线曲面曲率、第一/第二基本形式、测地线、流形、切空间、联络或微分形式。
- 结果应在坐标或参数变换下保持几何不变。

不要误激活：

- 纯欧氏初等几何且无需微分结构。
- 只问一般拓扑性质而没有光滑结构、度量或微分形式。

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
| `curves` | 正则曲线与Frenet标架 | arc length、curvature、torsion、Frenet、曲率挠率 | 检查正则性→弧长参数化→计算T,N,B,κ,τ→处理零曲率点 |
| `surfaces` | 正则曲面与基本形式 | surface patch、first/second fundamental form、shape operator | 验证参数片秩2；算g_ij、法向和h_ij；由形算子读曲率 |
| `curvature` | Gauss与平均曲率 | Gaussian curvature、principal curvature、minimal surface | 由det(g^{-1}h)、trace(g^{-1}h)计算；必要时用Gauss方程 |
| `manifolds` | 流形、坐标与切空间 | chart、atlas、tangent map、submanifold、regular value | 确认维数和图册兼容；用曲线/导子或核像描述切空间；算微分秩 |
| `forms` | 微分形式与外微分 | wedge、differential form、exterior derivative、pullback | 按次数和反对称性计算楔积；用d²=0和拉回与d交换 |
| `stokes` | 流形上的Stokes定理 | boundary orientation、Stokes、Green、divergence theorem | 确定边界诱导定向；把积分写为∫_M dω=∫_∂M ω |
| `geodesics` | 联络与测地线 | Christoffel、covariant derivative、parallel transport、geodesic | 由度量求Christoffel；写协变导数/测地线方程；利用守恒量降阶 |
| `riemann-curvature` | Riemann曲率与整体几何 | Riemann tensor、sectional curvature、Ricci、Gauss-Bonnet | 明确符号约定；由联络交换子算曲率；收缩得Ricci/标量曲率 |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

- 符号工具可算导数、度量、Christoffel和曲率分量，但先固定坐标与符号约定。
- 每个坐标计算都用不变量或标准模型复核。
- 图形只帮助直觉，不能证明正则性、完备性或整体拓扑结论。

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
