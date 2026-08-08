---
name: solve-abstract-algebra
description: Solve undergraduate abstract algebra problems about groups, actions, quotients, rings, ideals, polynomial rings, fields, extensions, finite fields, and elementary Galois structure. Use when the proof depends on algebraic axioms, homomorphisms, universal properties, structure theorems, or finite-order arguments.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 抽象代数竞赛解题 Skill

运行时标识：`abstract_algebra`  
比赛类别：`抽象代数`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 出现群、正规子群、陪集、商群、环、理想、商环、域扩张或有限域。
- 目标是证明结构性质、分类有限对象、计算同态核像或判定不可约性。

不要误激活：

- 仅需矩阵行列式、特征值、Jordan形等线性代数计算。
- 离散数学中的有限运算表基础检查可留在离散数学；本卡处理结构定理级问题。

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
| `groups-subgroups` | 群、子群与循环群 | group、subgroup、cyclic、order of element、generator | 从封闭/单位/逆元或子群判据入手；循环群转化为整数模加法 |
| `cosets-quotients` | 陪集、正规子群与商群 | coset、normal subgroup、quotient group、index | 证明陪集分割；用gNg^{-1}=N或左右陪集判正规；再定义商运算 |
| `homomorphisms` | 同态、同构与结构定理 | homomorphism、kernel、image、isomorphism theorem | 先证保持运算→求核像→用第一同构定理；再处理对应关系 |
| `actions-sylow` | 群作用、轨道与Sylow理论 | group action、orbit、stabilizer、class equation、Sylow | 构造作用→轨道稳定子→类方程/计数；按Sylow同余与整除约束 |
| `rings-ideals` | 环、理想与商环 | ring、ideal、principal、prime/maximal ideal、quotient ring | 逐项验证理想吸收性；用商映射和核；以商环是否整环/域判素/极大 |
| `polynomials` | 多项式、整除与不可约性 | polynomial ring、irreducible、Eisenstein、Gauss lemma、factor | 先看次数/根/模素数约化；再用Eisenstein或Gauss引理 |
| `fields-extensions` | 域扩张与最小多项式 | field extension、minimal polynomial、degree、algebraic、basis | 求最小多项式→扩张次数→幂基/塔式法则→计算共轭 |
| `finite-fields` | 有限域与初等Galois结构 | GF(q)、finite field、Frobenius、splitting field、Galois | 写q=p^n→用不可约多项式构造→Frobenius与循环乘法群 |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

- 有限结构可穷举验证公理、阶、同态和运算表，但证明须抽取结构理由。
- 多项式工具用于因式分解、模p约化和乘回校验，不替代不可约性条件。
- 群/域数据库式结论必须由题设允许的结构定理支持。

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
