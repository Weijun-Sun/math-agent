---
name: discrete-mathematics
description: Solve undergraduate and competition discrete mathematics problems involving logic and proof, sets and relations, combinatorics, recurrences, graphs and trees, elementary number theory, Boolean algebra and lattices, elementary algebraic structures, automata, algorithms, or finite discrete probability. Use for Chinese or English questions requiring exact computation, construction, counterexamples, or rigorous proofs.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# Discrete Mathematics Full Coverage Skill

运行时标识：`discrete_mathematics`  
版本：1.1.0

## 目标

把题面转换为明确的离散对象，选择最短且满足前提的求解路径，优先使用确定性工具，并在输出前完成结构校验。不得把教材内容机械复述成答案。

## 通用工作流

1. 识别题目语言、量词、对象、宇宙、表示、约束和目标。
2. 只选一个决定最终结论的主专题；需要详细知识时读取对应 reference。
3. 写出定义与定理条件，选择最短方法。
4. 非平凡证明先建立最小引理依赖图；策略规划与逐引理核验分离，最终结论只依赖已验证引理。
5. 精确计算优先调用匹配工具；工具不适用时改用证明或界。
6. 构造候选答案，并执行至少两项独立校验。
7. 先给结论，再给足以复核的推导；输出语言跟随题目，混合题默认中文。

## 专题选择

- 逻辑、量词、范式、归纳、反证：读取 [logic_proof.md](references/logic_proof.md)。
- 集合、关系、函数、等价类、偏序、可数性：读取 [sets_relations_functions.md](references/sets_relations_functions.md)。
- 排列组合、鸽巢、容斥、错排、双计数：读取 [combinatorial_counting.md](references/combinatorial_counting.md)。
- 递推、求和、生成函数、渐近复杂度：读取 [recurrence_generating_asymptotics.md](references/recurrence_generating_asymptotics.md)。
- 图、路径、连通、匹配、着色、平面性：读取 [graphs_networks.md](references/graphs_networks.md)。
- 树、生成树、Prüfer、Cayley、Huffman：读取 [trees_spanning_structures.md](references/trees_spanning_structures.md)。
- 整除、同余、CRT、丢番图、RSA：读取 [number_theory_crypto.md](references/number_theory_crypto.md)。
- 格、补元、分配律、布尔代数：读取 [boolean_lattices.md](references/boolean_lattices.md)。
- 运算表、半群、幺半群、有限群：读取 [algebraic_structures.md](references/algebraic_structures.md)。
- DFA/NFA、正则语言、文法、计算模型：读取 [automata_computation.md](references/automata_computation.md)。
- 有限样本空间、条件概率、离散期望：读取 [discrete_probability.md](references/discrete_probability.md)。
- “确定所有”、最优覆盖、数论函数方程、因数递推等奥赛证明：同时读取 [olympiad_proof_methods.md](references/olympiad_proof_methods.md)。
- 公开奥赛数据、分层评分、多语言/图像题或检索增强：同时读取 [olympiad_evaluation_policy.md](references/olympiad_evaluation_policy.md)。

## 表示优先

- 逻辑：先统一联结词和量词辖域。
- 关系：小规模用集合或 0-1 矩阵，传递性问题用有向图或闭包。
- 计数：先写对象编码，明确顺序、重复和对称。
- 图树：先列顶点、边、方向、权重以及是否允许重边或环。
- 数论：先约化 gcd 和模数，再判断逆元与 CRT 相容性。
- 自动机：先固定状态、字母表、初态、终态与完整转移函数。
- 概率：先写样本空间和概率质量，再条件化或使用指示变量。

## 证明协议

- 非平凡证明：使用唯一 `conclusion_id` 按拓扑顺序组织引理；`depends_on` 只能引用先前引理，最后用 `final` 闭合原题。
- 验证器逐引理给出 `correct/wrong`，并给整题 `complete/almost/partial/incorrect`；只有 `complete` 且 `final` 已验证才能提交。
- 后续步骤失败时保留此前独立验证的引理，只修复失败节点及其后代；没有 `final` 的引理集合不得编译成答案。
- 全称命题：直接证明、逆否、反证、归纳或极小反例。
- 存在命题：显式构造或计数非零；验证构造满足所有约束。
- 等价命题：分别证明两个方向，不用同一段文字含混替代。
- 唯一性：先证存在，再假设两个对象并证明相等。
- 否定命题：给出满足题设但否定结论的具体反例。
- 算法正确性：写初始化、保持、终止三个不变量环节。

## 确定性工具原则

只把工具用于可解析的有限或符号任务。调用后检查输入解释、返回类型和数学前提。工具返回 `applicable=false`、`None` 或规模超限时，不把空结果解释为数学结论。

常用工具族：

- `truth_table`、`logic_normal_forms`
- `relation_properties`、`relation_closures`、`equivalence_classes`
- `combination_count`、`inclusion_exclusion_counts`
- `linear_recurrence_term`
- `is_connected`、`is_bipartite`、`euler_trail`、`topological_sort`
- `minimum_spanning_tree`、`cayley_tree_count`
- `chinese_remainder`、`solve_linear_diophantine`
- `check_operation_table`
- `dfa_accepts`、`minimize_dfa`
- `probability_fraction`、`exact_discrete_expectation`

## 通用校验

至少选两项：

1. 空对象或最小规模边界；
2. 定义回代；
3. 第二种表示或第二种算法复算；
4. 奇偶、度数、基数、模数或概率范围；
5. 初值和两个后继项；
6. 反例搜索；
7. 构造逐项验证；
8. 极端参数与等号条件。

## 路由边界

- 出现按时间演化的随机变量族、Markov 链、Brownian 运动或鞅时，转随机过程。
- 研究群、环、域、理想、商结构或域扩张的进阶定理时，转抽象代数。
- 只含有限样本空间、组合概率、条件概率和离散期望时，保留在离散概率。
- 只要求实现程序或调试代码而不涉及离散结构证明时，不强制触发本 Skill。

## 输出契约

- 选择题：`答案：选项（值）`，随后给判定依据。
- 判断题：先写“是/否”，再给定义、证明或反例。
- 数值题：给精确值；必要时附近似值但不得替代精确值。
- 集合/矩阵/路径：使用明确括号、顺序与顶点标签。
- 构造题：给对象和验证。
- 证明题：按“结论—条件—证明—校验”组织。
- 条件不足：列出缺失条件并给条件化结论。

## 覆盖追踪

需要核对来源、专题、工具和评测题的对应关系时读取 [coverage_map.md](references/coverage_map.md)。
奥赛方法卡只保存由公开数据蒸馏出的通用结构，不把FIMO、IMO-Steps、IMO-Lemmas、MathNet、IMO Bench或官方题库原文作为运行依赖。

## Intern-S 竞赛运行契约

- 每题只注入最相关的一个专题切片；完整知识仍保存在本 Skill 与 `references/`，不重复塞入上下文。
- 读题、工具选择、验证和答案整理使用短输出并关闭 thinking；只有无确定性工具的证明或综合推理才启用深度 thinking。
- 原生 Tool Call 可用时直接调用注册工具；官方最小 Client 不暴露 tools 时退化为单个紧凑 MathMCP JSON，禁止混入解释文本。
- 发生截断、协议解析失败或工具失败时保留已验证事实，只重做当前最小目标；不得从头复述整条推理链。
- 提交前执行本领域定理条件、边界/反例、独立复算和答案格式四类检查，并保证 `answer_available`、`format_valid` 与真实状态一致。
