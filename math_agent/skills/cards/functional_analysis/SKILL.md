---
name: solve-functional-analysis
description: Solve functional analysis problems on normed and Banach spaces, bounded operators, duality, Hahn-Banach, uniform boundedness, open and closed graph theorems, Hilbert spaces, compact operators, Fredholm theory, and spectra. Use when infinite-dimensional topology, completeness, bounded linear maps, or operator structure is essential.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 泛函分析竞赛解题 Skill

运行时标识：`functional_analysis`  
比赛类别：`泛函分析`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 出现赋范/Banach/Hilbert空间、有界线性算子、对偶、弱收敛、紧算子或谱。
- 论证依赖完备性、Baire范畴、投影、泛函表示或算子范数。

不要误激活：

- 有限维矩阵、基和特征值的常规计算转高等代数。
- 只涉及Lp可积性而没有空间/算子结构时转测度积分。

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
| `normed-banach` | 赋范空间、Banach空间与完备性 | normed space、Banach、Cauchy sequence、equivalent norms | 验证范数→识别Cauchy序列→构造极限并证仍在空间；有限维用范数等价 |
| `bounded-operators` | 有界线性算子与算子范数 | bounded linear operator、continuous linear map、operator norm | 先证线性→找统一范数界→由单位球上确界求范数→核像分析 |
| `dual-hahn-banach` | 对偶空间与Hahn-Banach | dual space、linear functional、extension、separation | 在子空间定义泛函→验证支配次线性函数/范数界→延拓→用分离构造 |
| `fundamental-theorems` | 一致有界、开映射与闭图 | uniform boundedness、open mapping、closed graph、inverse theorem | 先验证Banach条件→将点态有界/满射/闭图转成统一范数结论 |
| `hilbert` | Hilbert空间、正交投影与Riesz表示 | inner product、orthogonal projection、Riesz representation、adjoint | 用投影定理分解x=m+m⊥→构造代表向量→处理伴随 |
| `weak-convergence` | 弱/弱星收敛与对偶性 | weak convergence、weak-star、reflexive、Banach-Alaoglu | 按所有连续线性泛函测试弱收敛；用有界性和紧致性抽取子列 |
| `compact-fredholm` | 紧算子与Fredholm理论 | compact operator、Fredholm alternative、finite rank、integral operator | 把有界序列映为有收敛子列→用有限秩逼近/Arzelà-Ascoli→分析I-K |
| `spectrum` | 谱、预解式与谱半径 | spectrum、resolvent、spectral radius、self-adjoint、normal operator | 判断λI-T可逆且逆有界→分点/连续/剩余谱→用谱半径公式 |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

- 有限截断矩阵只能提供候选或反例线索，不能证明无限维结论。
- 符号工具可验证具体积分算子或正交系统，但必须独立证明有界/紧性。
- 范数上界与可达下界分别给出，不能只报数值优化结果。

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
