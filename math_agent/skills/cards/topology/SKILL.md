---
name: solve-topology
description: Solve undergraduate topology problems involving topological spaces, bases and subbases, continuity, product and quotient topologies, separation and countability axioms, compactness, connectedness, metric completeness, homotopy, fundamental groups, covering spaces, and introductory homology. Use when properties invariant under homeomorphism or open-set structure determine the result.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 拓扑学竞赛解题 Skill

运行时标识：`topology`  
比赛类别：`拓扑学`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 出现拓扑空间、开集基、连续映射、同胚、紧致、连通、商/积拓扑或分离公理。
- 出现同伦、基本群、覆盖空间或初等同调等拓扑不变量。

不要误激活：

- 度量空间中的极限/连续仅作为分析工具且目标为微积分，转数学分析。
- 带光滑结构、切空间、曲率和微分形式时转微分几何。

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
| `spaces-bases` | 拓扑空间、基、子空间与闭包 | topology、basis、subbasis、closure、interior、boundary | 按开集公理/基判据→由邻域刻画闭包/内部→处理子空间相交形式 |
| `continuity-homeomorphism` | 连续映射、同胚与嵌入 | continuous map、homeomorphism、embedding、open/closed map | 用开集逆像或基逆像判连续→双射逆连续判同胚→用不变量排除 |
| `product-quotient` | 积拓扑与商拓扑 | product topology、quotient map、identification、projection | 积空间用有限坐标限制基；商空间用q^{-1}(U)开判定；映射用泛性质 |
| `separation-countability` | 分离公理与可数性 | T0/T1/T2、Hausdorff、regular、normal、first/second countable | 逐对点/点闭集构造邻域→区分可数局部基和全局基→用反例链 |
| `compactness` | 紧致、局部紧致与紧化 | compact、open cover、finite subcover、sequential compact、local compact | 按开覆盖定义；度量空间可用序列/全有界+完备；构造有限子覆盖或坏覆盖 |
| `connectedness` | 连通、道路连通与分支 | connected、path connected、components、intermediate value | 排除分离或用连续像→构造路径→求连通/道路分支 |
| `metric-baire` | 度量化、完备性与Baire范畴 | metric topology、complete、Baire、dense G-delta | 构造/比较度量→Cauchy判完备→嵌套稠密开集应用Baire |
| `homotopy-pi1` | 同伦、基本群与Van Kampen | homotopy、fundamental group、loop、deformation retract、Van Kampen | 选基点→用变形收缩/积/粘合→Van Kampen生成元关系→用不变量排同胚 |
| `covering` | 覆盖空间与提升 | covering map、lift、deck transformation、universal cover | 验证均匀覆盖邻域→路径/同伦提升→用子群对应和deck群 |
| `homology` | 单纯/奇异同调基础 | chain complex、boundary map、homology、Euler characteristic | 写链群和边界矩阵→验证∂²=0→求ker/im商→用长正合/Mayer-Vietoris |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

- 有限拓扑或单纯复形可枚举开集、边界矩阵和同调，但必须验证输入公理。
- 图形直觉只用于构造候选路径/覆盖，不能替代开覆盖和同伦证明。
- 代数化拓扑计算需输出生成元、关系、核像或边界矩阵作为证书。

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
