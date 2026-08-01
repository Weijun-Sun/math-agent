# 离散数学求解 Skill 设计与实现说明

## 1. 文档目的

本文档记录项目中新增和完善的 `solve-discrete-mathematics` Skill，包括：

- Skill 的设计目标和总体原则；
- 离散数学问题分类和任务类型识别；
- 参考资料的渐进式加载方式；
- Skill 与 OpenAI-Math 路由、上下文和工具系统的接入；
- 关键代码文件和数据结构变化；
- 测试与验证结果；
- 当前限制和后续优化方向。

该 Skill 位于项目内部，服务于当前主算法 `OpenAI-Math`，不改变用户侧比赛接口。

## 2. 设计目标

离散数学包含图论、组合计数、数理逻辑、关系与函数、数论、递推、代数结构等多个方向。若把每个方向拆成独立 Skill，容易产生以下问题：

- 多个 Skill 同时触发；
- 参考资料重复加载；
- 路由优先级难以维护；
- 不同算法之间的知识边界不清晰。

因此，本项目采用一个总 Skill：

```text
solve-discrete-mathematics
```

Skill 内部通过以下信息区分问题：

```text
主领域 + 子领域 + 任务类型 + 目标 + 次级领域
```

核心原则是：

1. 只保留一个离散数学总入口；
2. 先分类，再选择方法和参考资料；
3. 只加载当前题目需要的知识；
4. 确定性工具只在明确匹配时激活；
5. 证明、构造和反例不能被工具计算结果替代；
6. 所有结果都需要进行独立验证。

## 3. 目录结构

```text
math_agent/
├── knowledge/
│   ├── skills/
│   │   ├── discrete_math.py
│   │   └── solve-discrete-mathematics/
│   │       ├── SKILL.md
│   │       ├── agents/
│   │       │   └── openai.yaml
│   │       ├── references/
│   │       │   ├── logic.md
│   │       │   ├── sets-relations-functions.md
│   │       │   ├── number-theory.md
│   │       │   ├── combinatorics.md
│   │       │   ├── recurrence-generating-functions.md
│   │       │   ├── graph-basic.md
│   │       │   ├── trees.md
│   │       │   ├── matching-flow.md
│   │       │   ├── coloring-planarity.md
│   │       │   ├── algebraic-structures.md
│   │       │   ├── boolean-lattice.md
│   │       │   ├── discrete-probability.md
│   │       │   ├── proof-methods.md
│   │       │   └── verification.md
│   │       └── scripts/
│   │           └── check_skill.py
│   └── taxonomy/
│       └── router_taxonomy.py
├── agent_algorithms/
│   └── openai_math/
│       ├── nodes/
│       │   ├── route.py
│       │   └── context.py
│       ├── reasoning/
│       │   └── progress_context.py
│       └── state.py
├── schemas/
│   └── route.py
└── tests/
    └── test_discrete_math_skill.py
```

## 4. Skill 文件职责

### 4.1 `SKILL.md`

`SKILL.md` 是面向模型的总流程说明，主要负责：

- 说明 Skill 的适用范围；
- 指导模型先分类、后求解；
- 定义任务类型；
- 定义标准解题流程；
- 说明参考文件如何选择；
- 规定验证和答案输出结构。

`SKILL.md` 不放入所有定理和详细知识，只保留通用流程，避免每道题都加载大量无关上下文。

### 4.2 `references/`

`references/` 保存各个离散数学方向的详细知识。每个参考文件按照以下思路组织：

```text
识别信号
核心对象
子题型
方法选择
标准求解流程
常见错误
工具映射
验证方式
```

当前已覆盖：

| 参考文件 | 覆盖内容 |
| --- | --- |
| `logic.md` | 命题逻辑、谓词逻辑、真值表、范式和归结 |
| `sets-relations-functions.md` | 集合、关系、等价关系、偏序和函数 |
| `number-theory.md` | 整除、最大公约数、同余、模逆和中国剩余定理 |
| `combinatorics.md` | 排列、组合、容斥、鸽巢和双重计数 |
| `recurrence-generating-functions.md` | 递推、特征方程、生成函数和渐近 |
| `graph-basic.md` | 图、路径、连通性、欧拉图、哈密顿图和最短路 |
| `trees.md` | 树、森林、生成树、根树和 Prüfer 序列 |
| `matching-flow.md` | 匹配、Hall 定理、增广路、最大流和最小割 |
| `coloring-planarity.md` | 图着色、平面图、Euler 公式和禁子图 |
| `algebraic-structures.md` | 群、环、域、同态、核、像和商结构 |
| `boolean-lattice.md` | 布尔代数、格、偏序和 Hasse 图 |
| `discrete-probability.md` | 离散概率、条件概率、期望、方差和随机过程 |
| `proof-methods.md` | 直接证明、反证、逆否、构造和反例 |
| `verification.md` | 定理条件、边界值、小规模验证和算法复杂度检查 |

### 4.3 `agents/openai.yaml`

该文件提供 Skill 的界面元数据：

- 显示名称：`Discrete Mathematics Solver`；
- 简短描述：`Classify and solve discrete math problems`；
- 默认调用提示；
- 支持通过 `$solve-discrete-mathematics` 显式调用。

## 5. 分类器设计

### 5.1 分类结果

分类器位于：

```text
math_agent/knowledge/skills/discrete_math.py
```

分类结果由 `DiscreteClassification` 表示，主要字段如下：

| 字段 | 含义 |
| --- | --- |
| `subtype` | 离散数学子领域 |
| `task_type` | 计算、证明、构造、计数等任务类型 |
| `reference_files` | 当前题目需要加载的参考文件 |
| `methods` | 推荐方法 |
| `fallback_methods` | 备用方法 |
| `tools` | Skill 明确映射的确定性工具 |
| `verifier_profile` | 验证策略 |
| `answer_format` | 预期答案形式 |
| `confidence` | 分类置信度 |
| `secondary_domains` | 可能影响解题的次级领域 |
| `ambiguous` | 是否需要进一步人工检查题意 |

示例：

```json
{
  "subtype": "matching_flow",
  "task_type": "prove",
  "reference_files": [
    "proof-methods.md",
    "matching-flow.md"
  ],
  "methods": [
    "hall_theorem",
    "augmenting_path",
    "max_flow_min_cut",
    "double_counting"
  ],
  "verifier_profile": "graph_check",
  "confidence": 0.71,
  "secondary_domains": [
    "graph_basic"
  ],
  "ambiguous": false
}
```

### 5.2 支持的子领域

当前分类器支持：

```text
discrete_logic
discrete_sets_relations
discrete_number_theory
combinatorial_counting
recurrence_generating_functions
graph_basic
trees
matching_flow
coloring_planarity
boolean_lattice
discrete_probability
algebraic_structures
```

### 5.3 任务类型

分类器支持以下任务类型：

| 任务类型 | 处理目标 |
| --- | --- |
| `compute` | 求精确数值、表达式或结构 |
| `prove` | 给出完整证明 |
| `disprove` | 给出满足条件的反例 |
| `construct` | 构造对象并验证性质 |
| `count` | 建模并完成计数 |
| `optimize` | 求最优值并证明最优性 |
| `decide` | 判断真假、存在性或可行性 |
| `design_algorithm` | 给出算法、正确性和复杂度 |

任务识别时，优先级为：

```text
反例 > 构造 > 证明 > 计数 > 优化 > 算法设计 > 判定 > 计算
```

同时支持从题意抽取结果中的 `answer_type` 进行辅助判断。

### 5.4 冲突处理

分类器对候选子领域进行打分，并使用子领域优先级处理交叉关键词。例如：

- “图论 + 二分图 + 完美匹配”优先识别为 `matching_flow`；
- “Hasse 图 + 分配格”优先识别为 `boolean_lattice`；
- “生成树 + Cayley”优先识别为 `trees`；
- “最短路径 + 无权图”识别为 `graph_basic`。

如果多个候选得分相同且没有明显优先级优势，则：

```text
ambiguous = true
```

上层流程会要求进一步检查题意和定理使用条件。

## 6. 参考资料加载策略

参考资料采用渐进式加载：

1. 分类器选择主参考文件；
2. 证明、反例和构造题优先加载 `proof-methods.md`；
3. 算法设计题可加载 `verification.md`；
4. 最终参考文件数量限制为最多两个；
5. 上下文节点限制参考文本总长度，当前上限为 7000 字符。

参考文本不会写入初始路由结果，而是在上下文阶段加载：

```text
题意抽取
  -> 路由分类
  -> 记录 reference_files
  -> 上下文节点按需读取 Markdown
  -> 生成规则上下文
  -> 进入推理工作流
```

这样可以避免：

- 每道题加载全部离散数学知识；
- 路由数据过大；
- 无关领域知识干扰当前推理。

## 7. OpenAI-Math 接入

### 7.1 路由节点

文件：

```text
math_agent/agent_algorithms/openai_math/nodes/route.py
```

路由节点会：

1. 获取原始题目和题意抽取结果；
2. 调用离散数学分类器；
3. 将子领域映射到项目统一的 `subject`；
4. 选择方法、备用方法、规则和工具；
5. 生成 `RouteDecision`；
6. 将路由快照写入 `route_history`。

离散数学路由会写入：

```json
{
  "subject": "discrete_math",
  "subfield": "matching_flow",
  "task_type": "prove",
  "skill_name": "solve-discrete-mathematics",
  "reference_files": [
    "proof-methods.md",
    "matching-flow.md"
  ],
  "verifier_profile": "graph_check",
  "skill_confidence": 0.71,
  "secondary_domains": [
    "graph_basic"
  ],
  "skill_review_required": false
}
```

### 7.2 上下文节点

文件：

```text
math_agent/agent_algorithms/openai_math/nodes/context.py
```

上下文节点根据路由结果：

- 检索适用规则；
- 加载 Skill 参考资料；
- 生成禁止步骤；
- 将参考文件和参考文本写入 `RuleContext`；
- 将当前 Skill 信息传递给后续推理。

禁止步骤包括：

- 未证明分母非零前进行除法；
- 未检查符号前平方；
- 未检查定理假设就直接套用定理；
- 整数题中无依据地使用连续性论证。

### 7.3 推理上下文

文件：

```text
math_agent/agent_algorithms/openai_math/reasoning/progress_context.py
```

推理上下文会保留：

- 当前 Skill 名称；
- 当前子领域；
- 当前任务类型；
- 推荐方法和备用方法；
- 验证配置；
- 当前参考资料；
- 当前活动工具；
- 分类置信度；
- 次级领域和歧义标记。

这些字段会随每轮推理传递，确保模型不会在后续轮次丢失分类信息。

## 8. 工具隔离策略

项目中的工具由 MathMCP 统一注册和执行。离散数学 Skill 不直接执行工具，而是提供明确的工具提示。

当前已接入的典型工具包括：

| 子领域 | 工具示例 |
| --- | --- |
| 集合、关系与函数 | `relation_properties`、`function_properties` |
| 数理逻辑 | `truth_table` |
| 组合计数 | `combination_count`、`permutation_count` |
| 数论 | `gcd_lcm`、`modular_inverse`、`solve_linear_congruence` |
| 图论 | `graph_adjacency`、`is_connected`、`shortest_path_unweighted` |
| 平面图 | `euler_planar_edge_bound` |
| 树 | `cayley_tree_count` |
| 离散概率 | `conditional_probability`、`expectation_discrete`、`variance_discrete` |
| 递推 | `fibonacci_number` |

工具激活采用显式白名单：

- Skill 明确声明的工具才允许进入活动工具集；
- 工具不存在或不属于当前 Skill 时不会被调用；
- 对于匹配定理、反证法等主要依靠数学证明的题目，不强行暴露无关计算工具；
- 工具结果只作为计算证据或小规模验证，不能替代完整证明。

该策略解决了通用关键词匹配导致的误激活问题。例如，匹配证明题不会因为出现“counting”或“path”等方法词而暴露排列、微积分等无关工具。

## 9. 共享 Taxonomy 接入

文件：

```text
math_agent/knowledge/taxonomy/router_taxonomy.py
```

共享 Taxonomy 继续作为全局数学路由入口，离散数学 Skill 作为适配层接入：

- `subfield_ids()` 注册离散数学子领域；
- `get_subfield_spec()` 支持读取 Skill 子领域配置；
- `classify_subject()` 优先使用离散数学分类器；
- `classify_subfield()` 返回 Skill 的子领域；
- `methods_for_subfield()`、`tools_for_subfield()` 和 `fallback_methods_for_subfield()` 复用 Skill 配置；
- 其他数学领域仍使用原有 Taxonomy 逻辑。

这样既保持全项目统一路由接口，又避免把离散数学分类逻辑重复散落在多个模块中。

## 10. 公共数据结构变化

文件：

```text
math_agent/schemas/route.py
```

`RouteDecision` 新增字段：

```python
task_type: str
skill_name: str
reference_files: list[str]
verifier_profile: str
skill_confidence: float
secondary_domains: list[str]
skill_review_required: bool
```

所有新增字段都有默认值，因此不会破坏原有路由调用方的兼容性。

## 11. 测试和验证

### 11.1 Skill 自带检查

运行：

```powershell
py math_agent\knowledge\skills\solve-discrete-mathematics\scripts\check_skill.py
```

结果：

```text
OK: 7 discrete-math routing cases
```

该检查覆盖：

- 匹配与 Hall 定理；
- 组合计数；
- 集合与关系；
- 递推；
- 命题逻辑；
- 同余方程；
- 抽象代数；
- Taxonomy 子领域映射；
- 参考文件加载；
- 路由 Skill 名称；
- 参考资料数量上限；
- 工具注册合法性。

### 11.2 官方 Skill 格式检查

运行：

```powershell
py C:\Users\chj\.codex\skills\.system\skill-creator\scripts\quick_validate.py `
  math_agent\knowledge\skills\solve-discrete-mathematics
```

结果：

```text
Skill is valid!
```

### 11.3 Python 编译检查

运行：

```powershell
py -m compileall -q math_agent tests\test_discrete_math_skill.py
```

结果：通过。

### 11.4 回归测试

测试文件：

```text
tests/test_discrete_math_skill.py
```

当前覆盖：

- 核心领域和任务分类；
- 项目 Taxonomy 接入；
- 参考资料长度限制；
- 交叉关键词优先级；
- 中英文混合题面；
- 任务类型优先级；
- 低信号输入回退到 `general`；
- 参考文件数量不超过两个。

当前 Python 3.9 环境未安装 `pytest`，因此完整 `pytest` 命令未执行；测试函数已通过直接调用方式回归验证。

## 12. 示例路由

### 12.1 匹配证明题

输入：

```text
Prove every k-regular bipartite graph has a perfect matching
```

路由：

```text
subject: discrete_math
subfield: matching_flow
task_type: prove
reference_files:
  - proof-methods.md
  - matching-flow.md
active_tools: []
```

该题主要依靠 Hall 定理和边数双重计数，不强行暴露无关计算工具。

### 12.2 线性同余方程

输入：

```text
Solve 3x congruent to 5 modulo 7
```

路由：

```text
subject: number_theory
subfield: discrete_number_theory
task_type: compute
reference_files:
  - number-theory.md
active_tools:
  - gcd_lcm
  - modular_inverse
  - solve_linear_congruence
  - rule_number_theory_arithmetic
```

### 12.3 无权图最短路径算法

输入：

```text
Design an algorithm to find shortest path in an unweighted graph and give complexity
```

路由：

```text
subject: discrete_math
subfield: graph_basic
task_type: design_algorithm
reference_files:
  - graph-basic.md
  - verification.md
active_tools:
  - graph_adjacency
  - is_connected
  - shortest_path_unweighted
```

## 13. 当前限制

当前版本已经可以作为项目可用版本，但仍有以下限制：

1. 分类器主要使用规则和关键词，尚不是语义模型分类器；
2. Hall 定理、最大流、图着色等部分方法目前主要体现为参考知识和提示；
3. 部分高级离散数学问题没有对应的确定性工具；
4. `router_taxonomy.py` 与 Skill 适配层仍存在少量兼容性桥接代码；
5. 完整 `pytest` 回归需要先安装项目测试依赖；
6. 复杂题目可能同时属于多个离散子领域，需要依赖次级领域和人工检查标记。

## 14. 后续优化建议

建议按以下顺序继续优化：

### 第一阶段：测试增强

- 安装 pytest 并运行完整测试集；
- 增加中文真实题面；
- 增加竞赛题中的公式、LaTeX 和 OCR 变体；
- 增加错误分类样例和边界样例。

### 第二阶段：工具增强

- 增加小规模二分图匹配检查；
- 增加 Hall 条件枚举验证；
- 增加 BFS/DFS、树和图着色的确定性脚本；
- 增加递推关系的小规模展开和验证；
- 增加小规模反例搜索。

### 第三阶段：路由统一

- 逐步减少 `router_taxonomy.py` 中重复的离散分类配置；
- 让 Skill 适配层成为离散子领域的唯一配置来源；
- 保持对旧 Taxonomy API 的兼容。

### 第四阶段：质量评估

- 建立离散数学分类准确率数据集；
- 统计各子领域的误分类率；
- 统计工具误激活率；
- 统计参考文件加载长度和推理轮数；
- 对证明题和计算题分别评估答案正确率。

## 15. 结论

本次修改建立了一个项目内统一的离散数学求解 Skill，并完成了从知识组织到 Agent 路由的完整接入：

```text
原始题目
  -> 题意抽取
  -> 离散数学分类
  -> 子领域和任务识别
  -> 选择参考文件
  -> 选择方法和确定性工具
  -> OpenAI-Math 推理
  -> 独立验证
  -> 结构化答案
```

当前方案满足“单 Skill、内部分类、按需加载、工具隔离、可验证”的设计目标，适合作为项目后续离散数学能力扩展的基础。
