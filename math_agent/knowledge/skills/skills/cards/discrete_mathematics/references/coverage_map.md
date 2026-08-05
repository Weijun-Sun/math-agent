# 离散数学 Skill 覆盖映射

原始 PDF 只用于本地编写和人工核验，运行时依赖为 `false`。下表中的章节信息是溯源记录，不是文件路径。

| 专题 | 主参考 | 补充参考 | 运行工具 | 评测前缀 |
|---|---|---|---|---|
| 逻辑与证明 | 屈婉玲 1-3 | Rosen 1；MIT 1-7 | `truth_table`, `logic_normal_forms` | `DM-LOGIC` |
| 集合关系函数 | 屈婉玲 1,4,5 | Rosen 2,9；MIT 4,7,9 | `relation_properties`, `relation_closures` | `DM-SETS` |
| 组合计数 | 屈婉玲 8,9 | Rosen 6,8；MIT 14；解题法 10.1 | `combination_count`, `inclusion_exclusion_counts` | `DM-COUNT` |
| 递推生成函数 | 屈婉玲 10 | Rosen 5,8；MIT 13,15,21；具体数学 1-3,7,9 | `linear_recurrence_term` | `DM-REC` |
| 图与网络 | 屈婉玲 6 | Rosen 10；MIT 9-12；解题法 10.3-10.5 | `is_bipartite`, `euler_trail`, `topological_sort` | `DM-GRAPH` |
| 树与生成树 | 屈婉玲 7 | Rosen 11；MIT 10,11 | `minimum_spanning_tree`, `cayley_tree_count` | `DM-TREE` |
| 初等数论密码 | 屈婉玲 11,13 | Rosen 4；MIT 2,8；具体数学 3,4 | `chinese_remainder`, `solve_linear_diophantine` | `DM-NT` |
| 格与布尔代数 | 屈婉玲 4,14 | Rosen 9,12 | `logic_normal_forms`, `relation_properties` | `DM-BOOL` |
| 初等代数系统 | 屈婉玲 14 | Rosen 基础代数结构 | `check_operation_table` | `DM-ALG` |
| 自动机计算模型 | Rosen 3,13 | MIT 状态机、归纳、递归数据类型 | `dfa_accepts`, `minimize_dfa` | `DM-AUTO` |
| 离散概率 | 屈婉玲 12,13 | Rosen 7；MIT 16-19；具体数学 8 | `probability_fraction`, `exact_discrete_expectation` | `DM-PROB` |

## 数据分层

- `intern_s1_eval_verified_core.jsonl`：178行，文件保持不变；本轮已用于路由错误审计，因此后续只作为回归集，不再标称盲测。
- `Discrete_Math_Olympiad_Set.jsonl`：开发与压力测试。
- `Discrete_Math_BigProblems_Set.jsonl`、`Discrete_Math_Hell_Set.jsonl`：重复切片与格式回归，不重复计数。
- `discrete_mathematics_course_coverage.jsonl`：11专题各40题；每专题30开发、10标记为 holdout。当前静态路由检查覆盖全体440题，模型答案 A/B 应按固定 split 单独报告。
- `discrete_mathematics_adjacent_negatives.jsonl`：相邻学科负样本。
- `discrete_mathematics_ab_manifest.jsonl`：固定220题 A/B 输入清单，每专题20题，不含答案和解法，避免运行时泄漏金标准。

## 交付检查

1. 卡片引用的每个仓库文件存在。
2. 总卡与专题卡的 subfield 与 taxonomy 完全一致。
3. 每个工具在 dispatcher 注册并有单元测试。
4. 每道生成题有唯一 ID、答案、解法、难度、语言、split 与标签。
5. 评测报告同时给总体、专题、难度、语言、路由和格式指标。
