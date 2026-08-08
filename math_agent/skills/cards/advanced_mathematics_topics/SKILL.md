---
name: solve-advanced-mathematics-topics
description: Solve advanced or cross-disciplinary mathematics problems that do not fit the other 17 competition categories, including convex analysis, variational calculus, nonsmooth optimization, distributions, Sobolev methods, dynamical systems, olympiad Euclidean geometry, adversarial game strategies, and advanced structural proofs. Use only after ruling out a more specific competition Skill and explicitly state definitions, theorem assumptions, and proof dependencies.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 非基础及进阶课程竞赛解题 Skill

运行时标识：`advanced_mathematics_topics`  
比赛类别：`非基础及进阶课程`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 题目被官方标为“非基础及进阶课程”，或核心对象确实超出其他17门的本科常规范围。
- 以高级凸分析、变分、非光滑、分布/Sobolev、动力系统等结构为主且没有更精确板块。
- 题目属于欧氏奥赛几何或两人策略博弈，而官方18类中没有独立对应板块。

不要误激活：

- 只因题目困难就使用本卡；若属于明确学科必须回到对应Skill。
- 不能确定术语定义时不得猜测，应先给定义分支或请求题设补充。

## 固定解题流程

1. 忠实抄录对象、定义域、参数范围、初始或边界条件、目标和答案类型，不补造题设。
2. 用定义而不是孤立关键词判断主板块；若问题跨域，按决定最终结论的数学结构选主 Skill。
3. 把目标改写为标准对象或标准方程，并先列出候选方法所需的全部假设。
4. 非平凡证明建立2至7个单一职责引理，分离战略规划和逐引理核验；只用已验证依赖构造 `final`。
5. 选择信息损失最少、验证路径最短的方法；解析推导优先，数值与工具计算作为可复算证据。
6. 分步推导并记录分支条件、等号条件、唯一性条件以及任何除法、换序、极限交换的合法性。
7. 至少使用两种独立检查：定义回代、边界/初值、小规模特例、量纲/符号、结构不变量或第二种算法。
8. 先给可判分的最终结论，再给必要推导；证明题保留关键方向，构造题验证全部约束。

## 专题路由

| 专题 | 范围 | 识别信号 | 最短主线 |
|---|---|---|---|
| `domain-triage` | 进阶题域识别与定义冻结 | unfamiliar structure、advanced topic、multiple conventions | 列出对象/公理/目标→匹配最近标准理论→声明采用的定义与符号→再推理 |
| `convex-analysis` | 凸集、凸函数与次梯度 | proper convex、lower semicontinuous、subgradient、conjugate、epigraph | 检查真凸/下半连续→用上图与次梯度→Fenchel共轭/双共轭 |
| `duality-kkt` | 对偶、KKT与灵敏度 | Lagrangian、dual problem、KKT、Slater、strong duality | 写原问题与Lagrangian→求对偶函数→核对约束资格→KKT→验证全局性 |
| `variational` | 变分法与Euler-Lagrange | functional、first variation、Euler-Lagrange、natural boundary | 取允许扰动→算一阶变分→积分分部→基本引理→边界/横截条件 |
| `nonsmooth` | 非光滑分析与近端方法 | subdifferential、proximal、normal cone、Clarke、L1 | 识别凸/非凸次微分→写0∈∂f+N_C最优条件→用prox/对偶 |
| `distributions-sobolev` | 分布、弱导数与Sobolev方法 | distribution、test function、weak derivative、Sobolev embedding | 对测试函数定义作用→分部积分移导数→识别弱导数→用嵌入/紧性 |
| `dynamical-systems` | 动力系统、分岔与不变集 | flow、invariant manifold、bifurcation、chaos、Lyapunov exponent | 求不动点/周期轨→线性化→中心/稳定流形或正规形→参数分岔 |
| `research-proof` | 非常规定理与研究型证明 | prove a novel-looking statement、nonstandard notation、cross-field | 先做定义展开和极端反例搜索→拆成引理→每步标注来源或自证→独立验证 |
| `olympiad-euclidean-geometry` | 欧氏奥赛几何 | circumcircle、orthocentre、tangent、power of a point、radical axis | 冻结点序→有向角/圆幂/根轴→建立引理图→坐标或复数独立核验 |
| `olympiad-game-strategy` | 两人博弈与阈值策略 | two-player game、winning strategy、take turns、临界参数 | 定义状态与胜负→找势函数/配对回应→分别给双方策略→检查临界点与无限进行 |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。
欧氏几何、策略博弈和引理依赖协议见
[`references/olympiad_proof_methods.md`](references/olympiad_proof_methods.md)。
公开数据分层评分、多语言/图像输入和检索防污染见
[`references/olympiad_evaluation_policy.md`](references/olympiad_evaluation_policy.md)。

## 工具策略

- 工具只处理已标准化的局部计算；非常规概念先由定义固定。
- 凸优化数值解必须返回KKT残差、可行性和原对偶间隙。
- 研究型证明先做反例与低维特例搜索，再接受抽象结论。
- 题面依赖但缺少图像、表格或附件时标记证据不足，不从常见构型补造关系。
- 没有经过验证的本地索引时保持零检索；检索到的类似题只能提出方法候选，不能充当证明。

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
- 验证器使用 `complete/almost/partial/incorrect` 四级完整度；只有含已验证 `final` 的 `complete` 证明可提交。
- JSON 最终字段只放可判分答案，解释与校验放在独立字段，禁止输出 UNKNOWN 或占位语。

## Intern-S 竞赛运行契约

- 每题只注入最相关的一个专题切片；完整知识仍保存在本 Skill 与 `references/`，不重复塞入上下文。
- 读题、工具选择、验证和答案整理使用短输出并关闭 thinking；只有无确定性工具的证明或综合推理才启用深度 thinking。
- 原生 Tool Call 可用时直接调用注册工具；官方最小 Client 不暴露 tools 时退化为单个紧凑 MathMCP JSON，禁止混入解释文本。
- 发生截断、协议解析失败或工具失败时保留已验证事实，只重做当前最小目标；不得从头复述整条推理链。
- 提交前执行本领域定理条件、边界/反例、独立复算和答案格式四类检查，并保证 `answer_available`、`format_valid` 与真实状态一致。
