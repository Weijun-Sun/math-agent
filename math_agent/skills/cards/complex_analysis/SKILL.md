---
name: solve-complex-analysis
description: Solve complex analysis problems involving holomorphic functions, Cauchy-Riemann equations, contour integrals, series, singularities, residues, analytic principles, and conformal maps. Use when complex differentiability or contour topology is essential to the requested result.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 复分析竞赛解题 Skill

运行时标识：`complex_analysis`  
比赛类别：`复分析`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 出现复可微、全纯、围道积分、Cauchy公式、Laurent级数、极点或留数。
- 需要用最大模、辐角原理、Rouché或共形映射确定结果。

不要误激活：

- 只做复数代数化简且不涉及解析结构时可由基础代数工具完成。
- Fourier/Laplace变换的纯实变量问题不因出现i而自动归入复分析。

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
| `holomorphic-cr` | 复可微、全纯与Cauchy-Riemann | complex differentiable、holomorphic、analytic、Cauchy-Riemann | 写u+iv→检验偏导与CR→必要时用Wirtinger或极坐标形式 |
| `series` | 幂级数、Taylor与Laurent展开 | power series、Taylor、Laurent、annulus of convergence | 定位奇点→按区域选择几何级数展开→确定收敛环域 |
| `contour-cauchy` | 复路径积分与Cauchy定理/公式 | contour integral、closed curve、Cauchy integral formula、primitive | 检查域、路径和奇点→用原函数/Cauchy定理/公式→处理绕数 |
| `singularities` | 零点、孤立奇点与分类 | removable、pole、essential、order of zero | 求Laurent主部或极限→分可去/极点/本性→用零点阶 |
| `residues` | 留数、围道积分与实积分 | residue、pole、evaluate real integral、semicircle | 列出围道内奇点→算留数→估计附加弧→取极限 |
| `analytic-principles` | 最大模、Liouville、开映射与Schwarz | maximum modulus、Liouville、open mapping、Schwarz lemma | 验证非恒定/有界/单位圆盘映射条件→套相应原则→分析等号 |
| `zeros-counting` | 辐角原理与Rouché定理 | number of zeros、argument principle、Rouche | 选比较函数g→在边界证|f-g|<|g|→计零极点含重数 |
| `conformal-maps` | 共形映射与Möbius变换 | conformal、Mobius、map disk/half-plane、cross ratio | 用三点确定Möbius；分解平移旋转缩放反演；检查区域一侧 |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

- 符号工具可做Laurent展开、留数和代数化简，但必须由手工奇点清单约束。
- 数值围道积分只做符号与常数复核。
- 绘图不能证明全纯、单射或共形；须用导数和全局映射论证。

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
